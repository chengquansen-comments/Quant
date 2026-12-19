"""Daily precommitted passive exit quotes on the native seven-contract panel."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from . import z2_three_comparison as comp
from .z2_three_comparison import c,s,x,p,g,gate,z,inp,prev,expiry,read_json,catalog_lock
from .z3_orders import SEED,TABLE,SH,long
from . import z3_exit_quotes as oldq,z3_exit_tape as tape
import sys

WINDOWS={'early':('2021-10-06','2021-12-31'),'expanded':('2024-02-06','2025-09-30'),'native':('2026-07-29','2026-12-10')}
OLD=c.OLD
BASE=comp.BASE
CONTROLS={OLD:(0,0),'Z3.26-r50@0.1.0':(26,.50),'Z3.28-r25@0.1.0':(28,.25)}
CASES={f'Z3.{m}-r{a}@0.1.0':(m,a/100) for m in range(30,34) for a in (25,50,75)}
NAMES={**CONTROLS,**CASES}
SCENARIOS={k:oldq.SCENARIOS[k] for k in ('normal','delay','half','lock5','late_lock5','stuck')}


def native(inputs,w,key,cost,scenario,skip=None,switch=None):
    a,funding,terms,tick,lot,minimum=inputs
    w,semi=w
    hybrid=semi is not None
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
    aout['urgent']=summary([v for v in orders if v[2] and log_flags[v[0]][0]])
    aout['urgent_days']=sum(a[0] for a in log_flags)
    aout['changed']=sum(v[8]<1 for v in orders)
    return aout,dict(flags=log_flags,nav=nav,gross=gross,age=stale,pending=left,signal=pressures,orders=orders,fills=journal)


def run(window):
    RUN=inp.ROOT/f'z3-urgency-{window}_20261219'
    hashes={f.name:z.pool.shared.old.verified(f) for f in (oldq.RUN,comp.RUN,expiry.RUN,s.RUN,c.RUN)}
    parent=read_json(prev.RUN/'protocol.json')
    x.Z1.verify_hashes({x.Z1.REPO/k:h for k,h in parent['data_visibility']['files'].items()})
    wide=window!='native'
    train,step=(126,63) if window=='expanded' else (42,21)
    source=tape.feed.ROOT
    protocol=dict(strategy_id='z3-urgency-'+window,strategy_version='0.1.0',baseline=OLD,controls=CONTROLS,variants=CASES,
        windows=WINDOWS[window],capital=SEED,costs=x.Z1.FEES,scenarios=SCENARIOS,
        parameters=dict(primary=['Z3.30-r50@0.1.0','Z3.33-r50@0.1.0'],pressure=.85,train=train,step=step,
        support='原生94个间隔85%以上0天，长窗原参考重叠80/85/90点以上主成本21/10/5天分5/5/3段，压成本24/11/6天。沿用25/50/75%，同族相邻。',
        rules='30仅当20闸门限制或新旧重叠压力达到85%时减仓缩减r；31按保险、无轮换退出、轮换退出、普通调减代理分别缩减r乘1/.75/.5/.25；32按压力和未完轮数联合加快；33首次不变，连续同向未完每次偏离再乘(1-r)，至少保留原偏离12.5%。'),
        execution='原纽约共同收盘决策，北京08首挂和开盘加密改单同系数。原生七合约按原规。扩展仅模拟加密历史分钟，V7按冻结日收益与当日权重，1.05倍，不模拟V7委托，延迟只作用加密，成交后价格代标记。按当期名义分档压力，主压参与率1%/0.5%。退半每笔限半，锁5为十轮前五轮，卡单仅同轮增减时禁退。',
        scoring='各窗独立，扩展主窗。双成本较低正常Calmar排序，6/8块，按train和step扩展训练。五区间贡献并撤销最好段，平均敞口匹配。双成本正常延迟减仓名义覆盖严格提高，终值不降，110%正常、延迟、冻结、积压最差缓冲和触线天数不恶化。无独立前瞻。',
        robustness=gate.ID,data_visibility=dict(hashes=hashes,files=parent['data_visibility']['files'],scripts={v.name:x.Z1.digest(v) for v in (Path(__file__),Path(tape.__file__),source/'funds.json',source/'receipts.json')}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        all_dates=read_json(inp.PANEL)['dates']
        first,last=WINDOWS[window]
        sl=slice(all_dates.index(first),all_dates.index(last)+1)
        dates=all_dates[sl]
        clocks=x.PH.F.schedule(all_dates[0],all_dates[-1])
        tail=[long.j.v7.weather.REPORTS/('v7_'+d.replace('-','')+'_close_inputs') for d in all_dates if d>'2026-11-25']
        mins=tape.history(dates) if wide else prev.native_inputs(read_json(inp.PANEL),read_json(prev.MAN),clocks,[f/'binance_completed_session.json' for f in tail])
        old=read_json(s.OLD);ext=read_json(s.TAIL)['scenario']
        frozen=read_json(oldq.RUN/'ledger.json')['paths']
        results,ledger,daily,refs={},{},{},{}

        for cost,b in read_json(s.RUN/'ledger.json').items():
            ctx=g.reconstruct(b,cost,old[cost],ext[cost],1)
            refs[cost]=(p.replay(b,ctx,TABLE,SEED,c.STD)[1][sl],(np.array(b['returns'])[:,1]*np.asarray(b['shares'])[:-1,1]*1.05)[sl][:-1] if wide else None)
            positions=np.einsum('ijk,ij->ik',np.array(b['signed']),np.repeat(b['shares'],4,axis=1))[-95:]
            results[cost],ledger[cost],panel={},{},[]
            for k in NAMES:
                a=results[cost][k]={}
                l=ledger[cost][k]={}
                w=refs[cost]
                for tag in SCENARIOS:
                    info,book=native(mins,w,k,cost,tag)
                    a[tag]=info
                    l[tag]=book if tag in ('normal','delay') else {v:book[v] for v in ('nav','age','pending','signal')}
                    if not wide and k in CONTROLS and tag in ('normal','delay'):
                        np.testing.assert_allclose(book['nav'],frozen[cost][k][tag]['nav'],rtol=1e-10)
                nav=np.array(l['normal']['nav'])
                a['calmar']=p.engine.nav_stats(nav,dates)['calmar']
                if k in CASES:
                    panel.append(np.diff(nav)/nav[:-1])
                    ctrl=ledger[cost][OLD]['normal']
                    ref=np.array(ctrl['nav'])
                    gross=np.array(ctrl['gross'])
                    matched=g.p.dyn.prior.scale(ref,gross,x.Z1.FEES[cost],a['normal']['gross']/gross.mean())[0]
                    a['matched']=p.engine.nav_stats(matched,dates)
                    a['windows']={f'{n}-{side}':gate.windows(dates,nav,ref,n,side=='tail') for n in (126,252) for side in ('head','tail')}
                    delta=np.diff(np.log(nav/ref))
                    events={dates[i]:float(delta[i:i+5].sum()) for i in range(0,len(delta),5)}
                    a['events']=events
                    a['concentration']=gate.concentration(events)
                    best=a['concentration']['best']
                    if best:
                        i=dates.index(best)
                        a['omit']=native(mins,w,k,cost,'normal',skip=(i,i+5))[0]['total']
                print(cost,k,round(a['normal']['total'],4),flush=True)
            daily[cost]=np.column_stack(panel)
        picks={}
        for i in range(train,len(dates)-1,step):
            def score(k):
                return min(p.engine.nav_stats(t[k]['normal']['nav'][:i+1],dates[:i+1])['calmar'] for t in ledger.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for cost,t in ledger.items():
            selected=native(mins,refs[cost],OLD,cost,'normal',switch={i:CASES[k] for i,k in picks.items()})[1]['nav']
            walk[cost]={k:p.engine.nav_stats(v[train:],dates[train:]) for k,v in [('selected',selected),*((k,t[k]['normal']['nav']) for k in CONTROLS)]}
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        def improves(k):return all(t[k]['calmar']>t[OLD]['calmar'] for t in results.values())
        audit={}
        for i,(k,(m,r)) in enumerate(CASES.items()):
            neighbors=[o for o,(a,b) in CASES.items() if a==m and abs(r-b)==.25]
            dsr={cost:gate.dsr(v,i,len(CASES)) for cost,v in daily.items()}
            audit[k]=gate.decide({cost:t[k]['windows'] for cost,t in results.items()},dsr,pbo['8']['pbo'],[improves(o) for o in neighbors],
                all(t[k]['calmar']>t[k]['matched']['calmar'] for t in results.values()),
                all(t[k]['delay']['total']>t[OLD]['delay']['total'] for t in results.values()),improves(k),
                walk_forward=all(v['selected']['calmar']>v[OLD]['calmar'] for v in walk.values()),
                original_limits=all(t[k]['normal']['total']>=t[OLD]['normal']['total'] for t in results.values()))
            def passes(t):
                return all(t[k][n]['exit']['coverage']>t[OLD][n]['exit']['coverage'] and t[k][n]['total']>=t[OLD][n]['total'] for n in ('normal','delay')) and all(t[k][n]['risk']['110']['buffer']>=t[OLD][n]['risk']['110']['buffer']-1e-10 and t[k][n]['risk']['110']['hits']<=t[OLD][n]['risk']['110']['hits'] for n in SCENARIOS if n not in ('half','late_half'))
            audit[k].update(dsr=dsr,neighbors=neighbors,insurance=all(passes(t) for t in results.values()))
        lines=['# Z3.30 至 Z3.33 减仓报价 v0.1.0','','北京08首挂。收益为短窗累计，减仓覆盖按锚价名义。','',
               '|版本|成本|情景|减仓覆盖|减仓到期余量累计U|累计收益|回撤|最长积压轮数|110%最差缓冲|110%触线日|','|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
        for tag in SCENARIOS:
            for k in NAMES:
                for cost,t in results.items():
                    v=t[k][tag];h=v['risk']['110']
                    lines.append(f"|{k}|{cost}|{tag}|{v['exit']['coverage']:.2%}|{v['exit']['residual']:.0f}|{v['total']:.2%}|{v['dd']:.2%}|{v['max_age']}|{h['buffer']:.2%}|{h['hits']}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        p.jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=ledger,start=clocks[first][1],symbols=g.SYMS))
        p.jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={v:x.Z1.digest(RUN/v) for v in ('report.md','ledger.json')},results=results,pbo=pbo,audit=audit,walk=walk,picks=picks))


if __name__=='__main__':
    run(sys.argv[1])

