"""Post-selection check of the four hurdle crossers, with unchanged daily schedule."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from . import z3_joint as joint,z3_urgency as q,z3_capital as cap
from .z3_urgency import inp,p,g,z,x,s,read_json,catalog_lock,prev,SEED,TABLE,c,SH,long,BASE,OLD,SCENARIOS,tape
RUN=inp.ROOT/'z3-joint-execution_20261219'
KEYS=[OLD,'Z3.47-b60@0.1.0','Z3.48-b60@0.1.0','Z3.49-b40@0.1.0','Z3.50-b40@0.1.0']
NAMES={k:(0,0) for k in KEYS}


def native(inputs,w,key,cost,scenario,skip=None,switch=None):
    a,funding,terms,tick,lot,minimum=inputs
    w,semi=w
    hybrid=semi is not None
    reversals=0
    overlay=[]; log_flags=[]
    lag,cap,lock=SCENARIOS[scenario]
    mode,strength=NAMES[key]
    fee=x.Z1.FEES[cost]
    participation=.01 if cost=='main' else .005
    price=a[0,:,0]
    qty=np.trunc(w[0]*SEED/price/lot)*lot
    if hybrid:qty[4:]=0
    cash=SEED-qty@price
    nav=[SEED];gross=[float(abs(qty*price).sum()/SEED)]
    cursor=0
    age=np.zeros(7,int)
    pending=np.zeros(7)
    orders=[];journal=[];peaks=[];stale=[];left=[];pressures=[];blocks=0
    # Record holdings after each fill and funding settlement, before the next minute.
    snapshots=[(0,qty.copy(),cash)]
    def fund(start,end):
        nonlocal cash
        prior_cash=cash
        for index in np.flatnonzero(fund_mask[start:end])+start:
            cash-=qty@funding[index]
            snapshots.append((int(index),qty.copy(),cash))
        cash=prior_cash-qty@funding[start:end].sum(axis=0)
    fund_mask=np.any(funding!=0,axis=1)
    for i,(t,m,o,e,offset) in enumerate(terms):
        if switch and i in switch:mode,strength=switch[i]
        anchor=a[t-1,:,3] if t else a[0,:,0]
        fund(cursor,m)
        px=a[m,:,0]
        eq=cash+qty@px
        goal=w[max(0,i-lag+1)]*nav[-1]/anchor
        held=qty*px/eq
        target=goal*px/eq
        if hybrid:
            v7=w[i,4:]*nav[-1]
            overlay.append(v7)
            held[4:]=target[4:]=v7/eq
        flip=(target*held<0)&(abs(qty)>=lot*.5)
        target[flip]=0.
        reversals+=int(flip.any())
        keep=p.overlap(held,target)
        f=prev.fraction(held,target-keep,keep-held,(0,1.) if key==BASE else (20,.85),eq)
        blocks+=int(f<1)
        request=(keep+f*(target-keep)-held)*eq/px
        request=np.trunc(request/lot)*lot
        request[(abs(request*px)<minimum)&(request*qty>=0)]=0.
        reducing=(request*qty<0)&(abs(qty)>=lot*.5)
        assert np.all(abs(request[reducing])<=abs(qty[reducing])+1e-8)
        rotating=reducing.any() and np.any((~reducing)&(request!=0))
        age=np.where(reducing&(pending*request>0),age,0)
        risk=g.stress((held+target-keep)[None],g.SEVERE,eq,TABLE)[0]
        pressures.append(float(risk))
        adj=np.zeros(7)
        if mode==26:adj[:]=1
        if mode==27:adj[:]=np.clip(risk/.85,0,1)
        if mode==28:adj=np.minimum(age/2,1)
        if mode==29:
            contrib=g.stress(np.diag(held),g.SEVERE,eq,TABLE)
            adj=contrib/max(1e-12,contrib.max())
        urgent=f<1-1e-9 or risk>=.85
        log_flags.append([bool(urgent),int(reducing.sum()),int((reducing&(age>0)).sum())])
        if mode==30:adj[:]=float(urgent)
        if mode==31:
            # Observable proxies only: insurance, flat exit, rotation, ordinary trim.
            adj[:]=1. if urgent else .25
            if not urgent:
                adj[reducing & (abs(target)<1e-10)]=.5 if rotating else .75
        if mode==32:
            pressure=np.clip(risk/.85,0,1)
            adj=1-(1-pressure)*(1-np.minimum(age/2,1))
        if mode==33:
            adj=(1-np.maximum(.125,(1-strength)**age))/strength
        mult=1-np.clip(adj,0,1)*strength*reducing if mode!=33 else np.where(reducing,1-adj*strength,1.)
        if skip and skip[0]<=i<skip[1]:mult[:]=1
        changes={}
        pending=np.zeros(7)
        for j,r in enumerate(request):
            if not r:continue
            buy=r>0
            deadline=min(len(a),m+1440) if j<4 else e
            stages=[(m,deadline,offset[j])]
            if j<4 and m<o<deadline:stages=[(m,o,offset[j]),(o,deadline,.005)]
            remaining=abs(r)
            allowed=abs(r)
            if reducing[j]:
                if lock and i%10<lock:allowed=0.
                elif cap<1 and (cap>0 or rotating):allowed=np.floor(allowed*cap/lot[j])*lot[j]
            value=0.;count=0
            quotes=[]
            for begin,stop,dep in stages:
                if remaining<lot[j]*.5:break
                limit=long.j.passive_price(anchor[j],a[begin,j,0],buy,dep*mult[j],tick[j])
                quotes.append([begin,stop,limit])
                data=a[begin+1:stop-1,j]
                available=np.where(data[:,1]<limit,data[:,4]-data[:,5],0.) if buy else np.where(data[:,2]>limit,data[:,5],0.)
                for h in np.flatnonzero(available*participation>=lot[j]):
                    if allowed<lot[j]*.5:break
                    amount=min(remaining,allowed,np.floor(available[h]*participation/lot[j])*lot[j])
                    at=begin+2+int(h)
                    journal.append([i,j,at,limit,amount if buy else -amount])
                    changes.setdefault(at,[]).append((j,amount if buy else -amount,limit))
                    remaining-=amount;allowed-=amount
                    count+=1
                    value+=amount*limit
                    if remaining<lot[j]*.5:break
            if reducing[j] and remaining>lot[j]*.5:
                pending[j]=np.sign(r)*remaining
                age[j]+=1
            else:age[j]=0
            orders.append([i,j,bool(reducing[j]),float(r),float(abs(r)*anchor[j]),float(remaining*anchor[j]),float(value),count,float(mult[j]),quotes])
        stale.append(int(age.max()))
        left.append(float(abs(pending*anchor).sum()))
        last=m
        changes.setdefault(e,[])
        for at,fills in sorted(changes.items()):
            fund(last,at)
            mark=a[at-1,:,3]
            if at==e:
                if hybrid:cash+=semi[i]*nav[-1]
                nav.append(float(cash+qty@mark))
                gross.append(float((abs(qty*mark).sum()+(abs(v7).sum() if hybrid else 0))/nav[-1]))
            for j,q,price in fills:
                qty[j]+=q
                cash-=q*price+abs(q*price)*fee
            last=at
            snapshots.append((at,qty.copy(),cash))
        cursor=last
        assert nav[-1]>0
    # All minute closes, no use of these diagnostics for quote timing.
    index,inventory,balance=map(np.asarray,zip(*snapshots))
    assert np.all(np.diff(index)>=0)
    # The frozen daily V7 mark is booked at the close, with no intraday knowledge.
    stress={}
    labels=[('100',1.),('110',1.10),('115',1.15)]
    usage={k:np.empty(len(a)) for k,_ in labels}
    for start in range(0,len(a),65536):
        stop=min(len(a),start+65536)
        at=np.arange(start+1,stop+1)
        idx=np.searchsorted(index,at,side='right')-1
        pos=inventory[idx]*a[start:stop,:,3]
        equity=balance[idx]+pos.sum(axis=1)
        assert equity.min()>0,(key,scenario,start,equity.min())
        if hybrid:pos[:,4:]=np.array(overlay)[np.searchsorted([q[3] for q in terms],at,side='left')]
        weights=pos/equity[:,None]
        for label,factor in labels:
            usage[label][start:stop]=g.stress(weights,g.SEVERE*factor,equity,TABLE)
    for label,path in usage.items():
        worst=np.maximum.reduceat(path,[v[0] for v in terms])
        hit=worst>=1
        stress[label]=dict(buffer=float(1-path.max()),hits=int(hit.sum()),indices=np.flatnonzero(hit).tolist(),
            episodes=int(hit[0])+int(sum(hit[1:]&~hit[:-1])),worst_minute=int(path.argmax()+1))
    def summary(rows):
        total=sum(v[4] for v in rows)
        residual=sum(v[5] for v in rows)
        return dict(orders=len(rows),requested=total,residual=residual,coverage=1-residual/total if total else None,
            unfilled=sum(v[7]==0 for v in rows),partial=sum(v[7]>0 and v[5]>1e-6 for v in rows),
            full=sum(v[5]<1e-6 for v in rows),filled=sum(v[6] for v in rows))
    n=np.array(nav)
    aout=dict(total=float(n[-1]/n[0]-1),dd=float(max(1-n/np.maximum.accumulate(n))),
              gross=float(np.mean(gross)),risk=stress,exit=summary([v for v in orders if v[2]]),
              add=summary([v for v in orders if not v[2]]),blocked=blocks,peak_signal=max(pressures),
              max_age=max(stale),repeat=sum(v>=2 for v in stale),peak_pending=max(left),
              crypto=summary([v for v in orders if v[2] and v[1]<4]),v7=summary([v for v in orders if v[2] and v[1]>=4]))
    aout['reversals']=reversals
    aout['urgent']=summary([v for v in orders if v[2] and log_flags[v[0]][0]])
    aout['urgent_days']=sum(a[0] for a in log_flags)
    aout['changed']=sum(v[8]<1 for v in orders)
    return aout,dict(flags=log_flags,nav=nav,gross=gross,age=stale,pending=left,signal=pressures,orders=orders,fills=journal)



def run():
    source={w:inp.ROOT/f'z3-urgency-{w}_20261219' for w in q.WINDOWS}
    hashes={d.name:z.pool.shared.old.verified(d) for d in (joint.RUN,*source.values())}
    protocol=dict(strategy_id='z3-joint-execution',strategy_version='0.1.0',baseline=OLD,variants=KEYS[1:],
        capital=SEED,costs=x.Z1.FEES,windows=q.WINDOWS,scenarios=SCENARIOS,
        parameters='按前轮双成本相对20门槛入选全部四组，沿用原20与原报价。BTC方向反转只平旧仓，下一轮再核新开。',
        execution='纽约共同收盘决策，北京08被动限价。原生七合约模拟成交，历史扩展只模拟加密，V7冻结日收益乘风险系数。20按08持仓检查，不预释放旧仓额度。分钟仅判定模拟成交与压力，延期按原窗口执行。',
        scoring='事后独立执行模型检查，不重新选参。正常、延迟、半退、锁五轮、延迟锁五轮、同时换仓禁退，收益均累计。非独立前瞻。',
        robustness=joint.gate.ID,data_visibility=dict(hashes=hashes,script=x.Z1.digest(Path(__file__))))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        raw=read_json(s.shared.SOURCE/'ledger.json')
        dates=read_json(inp.PANEL)['dates']
        clocks=x.PH.F.schedule(dates[0],dates[-1])
        old=read_json(s.OLD);ext=read_json(s.TAIL)['scenario']
        tail=[long.j.v7.weather.REPORTS/('v7_'+d.replace('-','')+'_close_inputs')/'binance_completed_session.json' for d in dates if d>'2026-11-25']
        refs=read_json(joint.RUN/'ledger.json')['paths']
        targets={}
        for cost,b in read_json(s.RUN/'ledger.json').items():
            ctx=g.reconstruct(b,cost,old[cost],ext[cost],1)
            inputs=(b,{1:ctx},cap.features(b,raw[cost]),np.array(read_json(inp.PANEL)['ratio']))
            targets[cost]={}
            for k in KEYS:
                key=None if k==OLD else joint.split(k)[0]
                ref,sim,now=cap.replay(inputs,key)
                w=ref[1].copy()
                if k!=OLD:w[:,:3]+=np.array(refs[cost][k]['overlay'])
                semi=np.array(b['returns'])[:,1]*np.asarray(b['shares'])[:-1,1]*1.05*now[:-1,1]
                targets[cost][k]=w,semi
        results={};ledger={}
        lines=['# Z3.47 至 Z3.50 成交复核 v0.1.0','','|窗口|成本|策略|情景|累计收益|最大回撤|减仓覆盖|反转先平轮数|','|---|---|---|---|---:|---:|---:|---:|']
        for window,(first,last) in q.WINDOWS.items():
            sl=slice(dates.index(first),dates.index(last)+1)
            wide=window!='native'
            mins=tape.history(dates[sl]) if wide else prev.native_inputs(read_json(inp.PANEL),read_json(prev.MAN),clocks,tail)
            origin=read_json(source[window]/'ledger.json')['paths']
            results[window]={};ledger[window]={}
            for cost,t in targets.items():
                results[window][cost]={};ledger[window][cost]={}
                for k,(w,semi) in t.items():
                    path=ledger[window][cost][k]={}
                    rows=results[window][cost][k]={}
                    for tag in SCENARIOS:
                        sim,book=native(mins,(w[sl],semi[sl][:-1] if wide else None),k,cost,tag)
                        if k==OLD:np.testing.assert_allclose(book['nav'],origin[cost][OLD][tag]['nav'],rtol=1e-10)
                        path[tag]=book if tag=='normal' else book['nav']
                        rows[tag]=sim
                        lines.append(f"|{window}|{cost}|{k}|{tag}|{sim['total']:.2%}|{sim['dd']:.2%}|{sim['exit']['coverage']:.2%}|{sim['reversals']}|")
                    print(window,cost,k,round(rows['normal']['total'],4),flush=True)
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        p.jm8_v11.write_frozen(RUN/'ledger.json',ledger)
        p.jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
           artifacts_sha256={v:x.Z1.digest(RUN/v) for v in ('report.md','ledger.json')},results=results))


if __name__=='__main__':
    run()

