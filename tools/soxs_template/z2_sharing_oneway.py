"""One-way V7 to crypto allocation with joint stress and continuous sizing."""
from pathlib import Path
import numpy as np
from tools.market import jm8_v11
from tools.data_center.storage import atomic_write
from . import z2_sharing as prior
from .backtest_catalog import catalog_lock, read_json

x,gate,engine,BASE=prior.x,prior.gate,prior.engine,prior.BASE
SOURCE,old,tail=prior.SOURCE,prior.old,prior.tail
prepare,evaluate,path,measure=prior.prepare,prior.evaluate,prior.path,prior.measure
RUN=SOURCE.with_name('z2-sharing-oneway_20261219')
CASES={f'Z2-S{mode:02d}-cap{cap}@0.1.0':(mode,cap) for mode in (7,8,9,10) for cap in (2.5,5,10)}
CONTROLS={f'Z2-S{mode:02d}-cap5@0.1.0':(mode,5) for mode in (1,4)}


def requests(data,mode,cap):
    dates,_,shares,ret,_,_,joint,*_=data
    out=prior.requests(data,1,cap)
    out[:252]=0.
    out[joint]=0.
    for i in np.flatnonzero(out[:,0]>0):
        recent=np.log1p(ret[i-20:i,0])
        trend=np.clip(recent.sum()/max(np.linalg.norm(recent),1e-8),0.,1.)
        cov=np.cov(ret[i-60:i].T)
        w=shares[i]
        fraction=w[0]*(cov@w)[0]/max(w@cov@w,1e-12)
        room=np.clip(2*(1-fraction),0.,1.)
        if mode in (8,10):
            out[i,0]*=trend
        if mode in (9,10):
            out[i,0]*=room
    return out


def run():
    hashes=old.verified(SOURCE)
    past=old.verified(prior.RUN)
    archive=read_json(prior.RUN/'ledger.json')['paths']
    books=read_json(SOURCE/'ledger.json')
    protocol=dict(strategy_id='z2-sharing-oneway',strategy_version='0.1.0',baseline=BASE,variants=CASES,controls=CONTROLS,
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=['2021-10-06','2026-07-29','2026-12-10'],
        parameters=dict(primary_cap=.05,receiver=1.,donor=.5,buffer=.20,max_sleeve_boost=.25,step=.05,
            support='原单向信号主压84/85天，联合过滤挡下8/9天，剩余各25段。新方案预热252次后启用。'),
        execution='纽约共同日收盘确认，次共同收盘按锁定额及当时可用的原策略单位放大上限执行。保留原两仓分账，增强收益按追加的子仓净值份额计算，含原内部成本及资金费，增量换手另扣费。加仓每日最多5点，归还直接完成。无外部融资费用，未验证保证金和逐合约执行。',
        scoring='S07单向叠加同跌80分位过滤，S08再乘20日加密净值对数涨幅除以日收益平方和开根，S09再乘两倍的1减60日加密方差贡献份额，系数分别限0到1，S10两者相乘。按双成本较低Calmar排序，2.5/5/10为同类邻档。逐连续段撤销，按腿平均名义匹配，延迟复核，504训练每126重选。',
        robustness=dict(standard=gate.ID,forward=False,complete_search=False,blocks=[6,8]),
        data_visibility=dict(source=hashes,prior=past,implementation=x.Z1.digest(Path(prior.__file__)),code=x.Z1.digest(Path(__file__)),dependencies={p.name:x.Z1.digest(p) for p in (Path(tail.__file__),Path(gate.__file__),Path(engine.__file__))}))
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
            for k,(mode,cap) in CONTROLS.items():
                control=evaluate(data,prior.requests(data,mode,cap))
                np.testing.assert_allclose(path(data,control)[0],archive[c][k]['nav'],rtol=1e-11)
                tables[c][k]=read_json(prior.RUN/'results.json')['results'][c][k]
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
            daily[c]=np.column_stack(panel)[252:]
            for k in CASES:
                v=np.array(history[c][k]['nav'])
                tables[c][k]['windows']={f'{n}-{side}':gate.windows(dates[252:],v[252:],nav[252:],n,side=='tail')
                    for n in (126,252) for side in ('head','tail')}
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        picks={}
        for i in range(756,len(dates)-1,126):
            def score(k):
                return min(engine.nav_stats(h[k]['nav'][252:i+1],dates[252:i+1])['calmar'] for h in history.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for c,data in inputs.items():
            plan=signals[c]['Z2-S07-cap5@0.1.0'].copy()
            for i,k in picks.items():
                plan[i:i+126]=signals[c][k][i:i+126]
            test=path(data,evaluate(data,plan))[0]
            walk[c]={k:engine.nav_stats(v[756:],dates[756:]) for k,v in [('selected',test),('base',data[1]['nav'])]}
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
        lines=['# Z2 单向共享加密增强 v0.1.0','','2021-10-06 至 2026-12-10。主、压双成本。额外名义为相对组合净值的时间均值。','',
            '|版本|成本|年化|回撤|≥10%次数|Calmar|等名义Calmar|晚一日Calmar|平均额外名义|生效日|生效且总名义超100%日|相对终值|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in (BASE,*CONTROLS,*CASES):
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
