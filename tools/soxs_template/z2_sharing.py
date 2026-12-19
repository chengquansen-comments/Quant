"""Z2 S01-S06: daily capital headroom overlays, frozen sleeve return proxy."""
from pathlib import Path
import numpy as np
from tools.market import jm8_v11
from tools.data_center.storage import atomic_write
from . import z2_capital_restarts as old, z2_tail_attribution as tail
from .backtest_catalog import catalog_lock, read_json

x,gate,engine,BASE=old.x,old.gate,old.engine,old.BASE
SOURCE=old.ramp.parent.RUN
RUN=SOURCE.with_name('z2-sharing_20261219')
CASES={f'Z2-S{mode:02d}-cap{cap}@0.1.0':(mode,cap) for mode in range(1,7) for cap in (5,10,15)}


def prepare(book,cost):
    dates=book['dates']
    days=book['sessions']
    start=days.index(dates[0])
    marks=np.asarray(book['marks'])
    prices,gross=marks[:,:,0],marks[:,:,1]
    fee=x.Z1.FEES[cost]
    base=engine.outer(days,prices,gross,x.Z1.RULE,start=start,fee_rate=fee,seed=x.Z1.SEED,
        vol=old.ramp.parent.prev.targets(prices)['vol252'],detail=True)
    np.testing.assert_allclose(base['nav'],book['base'],rtol=1e-11)
    shares=base['leg']/base['nav'][:,None]
    returns=prices[1:]/prices[:-1]-1
    flags,scores=tail.signals(gross[start-252:],returns[start-252:],shares)
    joint=flags['z2-tail-joint-p80@0.1.0']
    risk=np.array([np.std(returns[i-252:i]@w,ddof=1) for i,w in enumerate(shares,start)])
    exposure=shares*gross[start:]
    assert np.allclose(exposure.sum(axis=1),base['gross'])
    return dates,base,shares,returns[start:],exposure,gross[start:],joint,scores[:,1],risk,fee


def requests(data,mode,cap):
    dates,base,shares,ret,exposure,gross,joint,risk,long_risk,fee=data
    room=np.maximum(0,.8-base['gross'])
    donor=(np.maximum(0,.5-gross)*shares)[:,::-1]
    request=np.minimum(donor,room[:,None])*(gross>1)
    if mode in (1,2):
        request[:,mode%2]=0
    if mode==4:
        request[joint]=0
    if mode==5:
        ratio=np.maximum(0,long_risk/np.maximum(risk,1e-8)-1)
        amount=np.minimum(room,ratio*base['gross'])
        request=amount[:,None]*exposure/np.maximum(base['gross'][:,None],1e-10)
    if mode==6:
        # Only a positive 20-session return qualifies for the shared bonus.
        cum=np.vstack([np.zeros(2),np.cumsum(np.log1p(ret),axis=0)])
        momentum=np.zeros_like(cum)
        momentum[20:]=cum[20:]-cum[:-20]
        request*=momentum>0
        request[joint]=0
    request*=np.minimum(1,cap/100/np.maximum(request.sum(axis=1),1e-10))[:,None]
    return np.minimum(request,.25*exposure)


def staged(request,lag):
    result=np.zeros_like(request)
    for i in range(lag,len(result)):
        goal=request[i-lag]
        prior=result[i-1]
        increase=np.maximum(0,goal-prior)
        result[i]=np.minimum(goal,prior)+increase*min(1,.05/max(1e-12,increase.sum()))
    return result


def path(data,bonus):
    dates,base,shares,ret,exposure,gross,joint,risk,long_risk,fee=data
    nav=base['nav']
    changes=(ret*bonus[:-1]).sum(axis=1)
    turnover=(abs(np.diff(bonus,axis=0))*gross[1:]).sum(axis=1)
    growth=(nav[1:]/nav[:-1]+changes)*(1-fee*turnover)
    assert growth.min()>0
    return np.r_[1.,np.cumprod(growth)]*nav[0],turnover


def evaluate(data,request,lag=1):
    dates,base,shares,ret,exposure,gross,joint,risk,long_risk,fee=data
    add=staged(request,lag)
    bonus=np.minimum(.25*shares,add/np.maximum(gross,1e-10))
    bonus[gross<=1e-10]=0
    return bonus


def measure(data,bonus):
    dates,base,shares,ret,exposure,gross,joint,risk,long_risk,fee=data
    nav,turnover=path(data,bonus)
    m=tail.risk.metrics(nav,dates,base['nav'])
    extra=bonus*gross
    m.update(relative=float(nav[-1]/base['nav'][-1]-1),extra=float(extra.sum(axis=1).mean()),
        active=int(sum(extra.sum(axis=1)>1e-10)),overrun=int(sum((extra.sum(axis=1)>1e-10)&(base['gross']+extra.sum(axis=1)>1))),
        turnover=float(turnover.sum()),cost=float(turnover.sum()*fee),
        duration=int(np.diff(np.r_[np.flatnonzero(nav==np.maximum.accumulate(nav)),len(nav)]).max()-1))
    return m


def run():
    hashes=old.verified(SOURCE)
    books=read_json(SOURCE/'ledger.json')
    protocol=dict(strategy_id='z2-sharing',strategy_version='0.1.0',baseline=BASE,variants=CASES,
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=['2021-10-06','2026-07-29','2026-12-10'],
        parameters=dict(primary_cap=.10,receiver=1.,donor=.5,buffer=.20,max_sleeve_boost=.25,step=.05,
            support='加密低于50%而V7高于100%共43段，反向37段。历史信号代理。'),
        execution='纽约共同日收盘确认，次共同收盘按锁定额及当时可用的原策略单位放大上限执行。保留原两仓分账，增强收益按追加的子仓净值份额计算，含原内部成本及资金费，增量换手另扣费。加仓每日最多5点，归还直接完成。无外部融资费用，未验证保证金和逐合约执行。',
        scoring='S01加密接收，S02 V7接收，S03双向，S04同跌80分位禁增，S05两仓统一名义与波动上限，S06同跌过滤及接收仓20日收益为正。按双成本较低Calmar排序，5/10/15为同类邻档。逐连续段撤销，按腿平均名义匹配，延迟复核，504训练每126重选。',
        robustness=dict(standard=gate.ID,forward=False,complete_search=False,blocks=[6,8]),
        data_visibility=dict(source=hashes,code=x.Z1.digest(Path(__file__)),dependencies={p.name:x.Z1.digest(p) for p in (Path(tail.__file__),Path(gate.__file__),Path(engine.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        tables,history,daily,inputs,signals={},{},{},{},{}
        for c,book in books.items():
            data=inputs[c]=prepare(book,c)
            dates,base,shares,ret,exposure,gross,*_=data
            nav=base['nav']
            tables[c]={BASE:dict(full=measure(data,np.zeros_like(shares)))}
            history[c],signals[c],panel={},{},[]
            for k,(mode,cap) in CASES.items():
                request=signals[c][k]=requests(data,mode,cap)
                bonus=evaluate(data,request)
                curve,_=path(data,bonus)
                extra=bonus*gross
                assert np.max(extra.sum(axis=1))<=cap/100+1e-10
                flat=shares*(extra.sum(axis=0)/exposure.sum(axis=0))
                np.testing.assert_allclose((flat*gross).mean(axis=0),extra.mean(axis=0),atol=1e-12)
                events=gate.event_groups(curve,nav,bonus,dates)
                active=np.any(bonus>0,axis=1)
                removed={}
                for i,j in np.flatnonzero(np.diff(np.r_[False,active,False].astype(int))).reshape(-1,2):
                    copy=bonus.copy()
                    copy[i:j]=0.
                    removed[dates[i]]=engine.nav_stats(path(data,copy)[0],dates)['calmar']
                tables[c][k]=dict(full=measure(data,bonus),matched=measure(data,flat),delay=measure(data,evaluate(data,request,2)),
                    events=events,omitted=removed,native=engine.nav_stats(curve[-95:],dates[-95:]),
                    windows={f'{n}-{side}':gate.windows(dates,curve,nav,n,side=='tail') for n in (126,252) for side in ('head','tail')})
                panel.append(np.diff(curve)/curve[:-1])
                history[c][k]=dict(nav=curve.tolist(),extra=extra.tolist())
            daily[c]=np.column_stack(panel)
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        picks={}
        for i in range(504,len(dates)-1,126):
            def score(k):
                return min(engine.nav_stats(h[k]['nav'][:i+1],dates[:i+1])['calmar'] for h in history.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for c,data in inputs.items():
            plan=signals[c]['Z2-S03-cap10@0.1.0'].copy()
            for i,k in picks.items():
                plan[i:i+126]=signals[c][k][i:i+126]
            test=path(data,evaluate(data,plan))[0]
            walk[c]={k:engine.nav_stats(v[504:],dates[504:]) for k,v in [('selected',test),('base',data[1]['nav'])]}
        def improves(k):
            return all(t[k]['full']['calmar']>t[BASE]['full']['calmar'] for t in tables.values())
        audit={}
        for i,(k,(mode,cap)) in enumerate(CASES.items()):
            neighbors=[improves(o) for o,(m,h) in CASES.items() if m==mode and h!=cap]
            dsr={c:gate.dsr(panel,i,len(CASES)) for c,panel in daily.items()}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in tables.items()},dsr,pbo['8']['pbo'],neighbors,
                all(t[k]['full']['calmar']>t[k]['matched']['calmar'] for t in tables.values()),
                all(t[k]['delay']['calmar']>t[BASE]['full']['calmar'] for t in tables.values()),improves(k),
                original_limits=all(t[k]['full']['relative']>=0 for t in tables.values()))
            audit[k].update(dsr=dsr,neighbors=neighbors)
        lines=['# Z2 两仓共享额度 v0.1.0','','2021-10-06 至 2026-12-10。主、压双成本。额外名义为相对组合净值的时间均值。','',
            '|版本|成本|年化|回撤|≥10%次数|Calmar|等名义Calmar|晚一日Calmar|平均额外名义|生效日|生效且总名义超100%日|相对终值|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in (BASE,*CASES):
            for c,t in tables.items():
                a=t[k]
                m=a['full']
                lines.append(f"|{k}|{c}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['dd10']}|{m['calmar']:.3f}|{a.get('matched',m)['calmar']:.3f}|{a.get('delay',m)['calmar']:.3f}|{m['extra']:.2%}|{m['active']}|{m['overrun']}|{m['relative']:+.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=history))
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},results=tables,pbo=pbo,audit=audit,walk=walk,picks=picks))


if __name__=='__main__':
    run()
