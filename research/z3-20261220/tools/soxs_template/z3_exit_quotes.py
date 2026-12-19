"""Daily precommitted passive exit quotes on the native seven-contract panel."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from . import z2_three_comparison as comp
from .z2_three_comparison import c,s,x,p,g,gate,z,inp,prev,expiry,read_json,catalog_lock
from .z3_orders import SEED,TABLE,SH,long
RUN=inp.ROOT/'z3-exit-quotes-final_20261219'
BASE=comp.BASE
OLD=c.OLD
CASES={f'Z3.{m}-r{a}@0.1.0':(m,a/100) for m in range(26,30) for a in (25,50,75)}
NAMES={BASE:(0,0),OLD:(0,0),**CASES}
SCENARIOS={'normal':(1,1,0),'delay':(2,1,0),'half':(1,.5,0),'late_half':(2,.5,0),
           'lock3':(1,1,3),'lock5':(1,1,5),'late_lock5':(2,1,5),'stuck':(1,0,0),'late_stuck':(2,0,0)}


def native(inputs,w,key,cost,scenario,skip=None,switch=None):
    a,funding,terms,tick,lot,minimum=inputs
    lag,cap,lock=SCENARIOS[scenario]
    mode,strength=NAMES[key]
    fee=x.Z1.FEES[cost]
    participation=.01 if cost=='main' else .005
    price=a[0,:,0]
    qty=np.trunc(w[0]*SEED/price/lot)*lot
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
        mult=1-np.clip(adj,0,1)*strength*reducing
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
                nav.append(float(cash+qty@mark))
                gross.append(float(abs(qty*mark).sum()/nav[-1]))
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
    idx=np.searchsorted(index,np.arange(1,len(a)+1),side='right')-1
    pos=inventory[idx]*a[:,:,3]
    equity=balance[idx]+pos.sum(axis=1)
    assert equity.min()>0
    weights=pos/equity[:,None]
    stress={}
    for label,factor in [('110',1.10),('115',1.15),('200',2.)]:
        usage=g.stress(weights,g.SEVERE*factor,equity,TABLE)
        worst=np.maximum.reduceat(usage,[v[0] for v in terms])
        stress[label]=dict(buffer=float(1-usage.max()),hits=int((worst>=1.).sum()),worst_minute=int(usage.argmax()+1))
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
    return aout,dict(nav=nav,gross=gross,age=stale,pending=left,signal=pressures,orders=orders,fills=journal)


def run():
    hashes={f.name:z.pool.shared.old.verified(f) for f in (comp.RUN,expiry.RUN,s.RUN,c.RUN)}
    parent=read_json(prev.RUN/'protocol.json')
    x.Z1.verify_hashes({x.Z1.REPO/k:h for k,h in parent['data_visibility']['files'].items()})
    protocol=dict(strategy_id='z3-exit-quotes',strategy_version='0.1.0',baseline=OLD,controls=[BASE],variants=CASES,
        windows=['2026-07-29','2026-12-10'],capital=SEED,costs=x.Z1.FEES,scenarios=SCENARIOS,
        parameters=dict(primary=['Z3.26-r50@0.1.0','Z3.27-r50@0.1.0'],pressure=.85,
        support='94个日级间隔，最大压力约54%，85%无事件。连续缩减偏离25/50/75%，同族相邻。加仓及20闸门不变。',
        rules='26减仓偏离缩减r；27缩减r乘新旧重叠压力/85%上限1；28缩减r乘同向未完轮数/2上限1；29按各腿存量压力相对最大腿缩减r，保留减仓数量。两次报价同一比例。'),
        execution='纽约共同收盘锁定目标，08北京首挂时按既定函数算报价，开盘仅加密按原锚0.5%乘系数改余量。加密至次日08，V7至下次收盘。分钟严格穿价和对手量1%/0.5%仅模拟成交。延迟整套目标一天。退半限制每单最多成交50%，冻结为每十个间隔前3或5次禁止减仓，持续未退为同时增减时禁退。每分钟收盘价代标记价，冲击110/115%，200%仅诊断。',
        scoring='双成本较低Calmar排序，6/8块，42训练21滚动。按每5间隔一事件剔除最好重跑。双成本正常和延迟相对20要求减仓名义覆盖严格上升、收益不降、110%缓冲不降，冻结和持续未退缓冲不降。配平平均名义。无126/252完整窗口或独立前瞻。',
        robustness=gate.ID,data_visibility=dict(hashes=hashes,files=parent['data_visibility']['files'],script=x.Z1.digest(Path(__file__))))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        dates=read_json(inp.PANEL)['dates']
        clocks=x.PH.F.schedule(dates[0],dates[-1])
        tail=[long.j.v7.weather.REPORTS/('v7_'+d.replace('-','')+'_close_inputs') for d in dates if d>'2026-11-25']
        mins=prev.native_inputs(read_json(inp.PANEL),read_json(prev.MAN),clocks,[f/'binance_completed_session.json' for f in tail])
        old=read_json(s.OLD);ext=read_json(s.TAIL)['scenario']
        frozen=read_json(comp.RUN/'results.json')['results']
        results,ledger,daily,refs={},{},{},{}
        dates=dates[-95:]
        for cost,b in read_json(s.RUN/'ledger.json').items():
            ctx=g.reconstruct(b,cost,old[cost],ext[cost],1)
            refs[cost]=p.replay(b,ctx,TABLE,SEED,c.STD)[1][-95:]
            positions=np.einsum('ijk,ij->ik',np.array(b['signed']),np.repeat(b['shares'],4,axis=1))[-95:]
            results[cost],ledger[cost],panel={},{},[]
            for k in NAMES:
                a=results[cost][k]={}
                l=ledger[cost][k]={}
                w=positions if k==BASE else refs[cost]
                for tag in SCENARIOS:
                    info,book=native(mins,w,k,cost,tag)
                    a[tag]=info
                    l[tag]=book if tag in ('normal','delay') else {v:book[v] for v in ('nav','age','pending','signal')}
                    if k in (BASE,OLD) and tag in ('normal','delay'):
                        np.testing.assert_allclose(book['nav'],frozen[cost][k]['native'][str(SCENARIOS[tag][0])]['nav'],rtol=1e-10)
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
        for i in range(42,len(dates)-1,21):
            def score(k):
                return min(p.engine.nav_stats(t[k]['normal']['nav'][:i+1],dates[:i+1])['calmar'] for t in ledger.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for cost,t in ledger.items():
            selected=native(mins,refs[cost],OLD,cost,'normal',switch={i:CASES[k] for i,k in picks.items()})[1]['nav']
            walk[cost]={k:p.engine.nav_stats(v[42:],dates[42:]) for k,v in [('selected',selected),(BASE,t[BASE]['normal']['nav']),(OLD,t[OLD]['normal']['nav'])]}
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
                return all(t[k][n]['exit']['coverage']>t[OLD][n]['exit']['coverage'] and t[k][n]['total']>=t[OLD][n]['total'] for n in ('normal','delay')) and all(t[k][n]['risk']['110']['buffer']>=t[OLD][n]['risk']['110']['buffer']-1e-10 for n in SCENARIOS if n not in ('half','late_half'))
            audit[k].update(dsr=dsr,neighbors=neighbors,insurance=all(passes(t) for t in results.values()))
        lines=['# Z3.26 至 Z3.29 减仓报价 v0.1.0','','北京08首挂。收益为短窗累计，减仓覆盖按锚价名义。','',
               '|版本|成本|情景|减仓覆盖|减仓到期余量累计U|累计收益|回撤|最长积压轮数|110%最差缓冲|110%触线日|','|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
        for tag in SCENARIOS:
            for k in NAMES:
                for cost,t in results.items():
                    v=t[k][tag];h=v['risk']['110']
                    lines.append(f"|{k}|{cost}|{tag}|{v['exit']['coverage']:.2%}|{v['exit']['residual']:.0f}|{v['total']:.2%}|{v['dd']:.2%}|{v['max_age']}|{h['buffer']:.2%}|{h['hits']}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        p.jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=ledger,start=long.feed.START,symbols=g.SYMS))
        p.jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={v:x.Z1.digest(RUN/v) for v in ('report.md','ledger.json')},results=results,pbo=pbo,audit=audit,walk=walk,picks=picks))


if __name__=='__main__':
    run()

