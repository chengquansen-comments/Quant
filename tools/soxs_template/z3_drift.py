"""Isolate module tilts while preserving historical Z2 sleeve capital drift."""
from pathlib import Path
import numpy as np
from tools.market import jm8_v11
from tools.data_center.storage import atomic_write
from . import z3_pool as pool
from .backtest_catalog import catalog_lock,read_json

x,gate,engine,BASE=pool.x,pool.gate,pool.engine,pool.BASE
RUN=pool.RUN.with_name('z3-drift_20261219')
CASES={f'z3-drift-{mode}-{depth}@0.1.0':(mode,depth/100) for mode in ('crypto','v7','eight') for depth in (10,20,30)}


def position(data,mode,depth,lag=1):
    coeff=pool.policy(data,mode,depth,lag)
    return coeff[:,2:]/np.repeat(coeff[:,:2],4,axis=1)-1


def replay(book,data,relative,fee,alternative=False):
    dates,_,_,signed,parts,returns,rem=data
    base=np.array(book['base'])
    shares=np.repeat(book['shares'],4,axis=1)
    if alternative:
        exposure=abs(signed[:-1]).sum(axis=2).reshape(-1,2,4)
        fractions=exposure/np.maximum(exposure.sum(axis=2,keepdims=True),1e-12)
        parts=parts+(fractions*rem[:,:,None]).reshape(-1,8)
    change=(shares[:-1]*relative[:-1]*parts).sum(axis=1)
    gain=base[1:]/base[:-1]+change
    drift=relative[:-1]*shares[:-1]*(1+np.repeat(returns,4,axis=1))/gain[:,None]
    trade=np.einsum('ij,ijk->ik',relative[1:]*shares[1:]-drift,signed[1:])
    turnover=abs(trade).sum(axis=1)
    nav=np.r_[1.,np.cumprod(gain*(1-fee*turnover))]*base[0]
    gross=abs(np.einsum('ij,ijk->ik',shares*(1+relative),signed)).sum(axis=1)
    assert min(nav)>0
    return nav,gross,turnover


def run():
    hashes=pool.shared.old.verified(pool.source.RUN)
    protocol=dict(strategy_id='z3-drift',strategy_version='0.1.0',baseline=BASE,variants=CASES,
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=['2021-10-06','2025-09-05','2026-07-29','2026-12-10'],
        parameters=dict(primary=.20,lookback=60),execution='原Z2动态本金和调拨费用保留。每月首个纽约共同收盘按上一轮仓内系数计算，下一共同收盘生效，按合约净额另扣增量换手费用。',
        scoring='同仓内调整隔离外层变化。双成本较低Calmar，邻域同组两档，按126收益窗口归因，按月逐段撤销，等平均名义和晚一日对照，504训练后126收益重选。',
        robustness=dict(standard=gate.ID,complete_search=False,forward=False,blocks=[6,8]),
        data_visibility=dict(panel=hashes,code=x.Z1.digest(Path(__file__)),engine=x.Z1.digest(Path(pool.__file__))))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        books=read_json(pool.source.RUN/'ledger.json')
        records,history,daily,policies,inputs={},{},{},{},{}
        for c,book in books.items():
            data=inputs[c]=pool.features(book)
            dates,updates=data[:2]
            base=np.array(book['base'])
            fee=x.Z1.FEES[c]
            records[c],history[c],policies[c],panel={},{},{},[]
            for name,(mode,depth) in {BASE:('sleeves',0.),**CASES}.items():
                tilt=policies[c][name]=position(data,mode,depth)
                nav,gross,turnover=replay(book,data,tilt,fee)
                if name==BASE:
                    np.testing.assert_allclose(nav,base,rtol=1e-11)
                    reference=gross.mean()
                else:
                    panel.append(np.diff(nav)/nav[:-1])
                alternate=replay(book,data,tilt,fee,True)[0]
                delayed=replay(book,data,position(data,mode,depth,2),fee)[0]
                flat=base[0]*np.r_[1.,np.cumprod(1+gross.mean()/reference*np.diff(base)/base[:-1])]
                diff=np.diff(np.log(nav/base))
                events={dates[i]:float(diff[i:i+126].sum()) for i in range(0,len(diff),126)}
                omitted={}
                for i,j in zip(updates,updates[1:]+[len(dates)-1]):
                    if i+1>=len(nav) or not np.any(tilt[i+1]):
                        continue
                    other=tilt.copy()
                    other[i+1:j+1]=0.
                    path=replay(book,data,other,fee)[0]
                    omitted[dates[i]]=engine.nav_stats(path,dates)['calmar']
                records[c][name]=dict(full=pool.metrics(dates,nav,base),matched=pool.metrics(dates,flat,base),
                    delayed=pool.metrics(dates,delayed,base),alternative=pool.metrics(dates,alternate,base),
                    gross=float(gross.mean()),turnover=float(turnover.sum()),extra_cost_rate_sum=float(fee*turnover.sum()),
                    omitted=omitted,concentration=gate.concentration(events),native=engine.nav_stats(nav[-95:],dates[-95:]),
                    windows={f'{n}-{end}':gate.windows(dates,nav,base,n,end=='tail') for n in (126,252) for end in ('head','tail')})
                history[c][name]=dict(nav=nav.tolist(),changes={dates[i+1]:tilt[i+1].tolist() for i in updates if i+1<len(nav)})
            daily[c]=np.column_stack(panel)
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        picks={}
        for i in range(504,len(dates)-1,126):
            def score(k):
                return min(engine.nav_stats(h[k]['nav'][:i+1],dates[:i+1])['calmar'] for h in history.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for c,data in inputs.items():
            tilt=policies[c][BASE].copy()
            chosen=BASE
            for i in range(len(dates)-1):
                chosen=picks.get(i,chosen)
                tilt[i+1]=policies[c][chosen][i+1] if i in updates else tilt[i]
            nav=replay(books[c],data,tilt,x.Z1.FEES[c])[0]
            walk[c]={k:engine.nav_stats(v[504:],dates[504:]) for k,v in [('selected',nav),('base',books[c]['base'])]}
        def better(k):
            return all(t[k]['full']['calmar']>t[BASE]['full']['calmar'] for t in records.values())
        audit={}
        for i,(name,(mode,depth)) in enumerate(CASES.items()):
            neighbors=[better(o) for o,(m,d) in CASES.items() if m==mode and d!=depth]
            dsr={c:gate.dsr(panel,i,len(CASES)) for c,panel in daily.items()}
            audit[name]=gate.decide({c:t[name]['windows'] for c,t in records.items()},dsr,pbo['8']['pbo'],neighbors,
                all(t[name]['full']['calmar']>t[name]['matched']['calmar'] for t in records.values()),
                all(t[name]['delayed']['calmar']>t[BASE]['full']['calmar'] for t in records.values()),better(name),
                original_limits=all(t[name]['full']['relative']>=0 for t in records.values()))
            audit[name].update(dsr=dsr,neighbors=neighbors)
        lines=['# Z3 保留原资金路径的分腿对照 v0.1.0','','2021-10-06 至 2026-12-10，已见历史。局部风险倾斜按 10%、20%、30% 三档。','',
            '|版本|成本|年化|回撤|≥10%次数|Calmar|晚一日|分摊残差|原生段收益|相对终值|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for name in (BASE,*CASES):
            for c,t in records.items():
                a=t[name]
                m=a['full']
                lines.append(f"|{name}|{c}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['dd10']}|{m['calmar']:.3f}|{a['delayed']['calmar']:.3f}|{a['alternative']['calmar']:.3f}|{a['native']['total']:.2%}|{m['relative']:+.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=history))
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},
            results=records,audit=audit,pbo=pbo,walk=walk,picks=picks))


if __name__=='__main__':
    run()
