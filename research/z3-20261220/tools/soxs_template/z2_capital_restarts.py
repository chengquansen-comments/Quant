"""Paired Z2 capital restarts and transfer sizing by execution speed."""
from pathlib import Path
from types import FunctionType
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z2_transfer_ramp as ramp
from .backtest_catalog import catalog_lock,read_json

x,gate,engine,BASE = ramp.x,ramp.gate,ramp.engine,ramp.BASE
RUN = ramp.RUN.with_name('z2-capital-restarts_20261219')
CONFIG = ramp.CONFIG | {f'z2-ramp-w{w}-n1@0.1.0':(w,1) for w in (5,10,15)}
NAMES = [k for k in CONFIG if k!=BASE]
# Reuse the frozen simulator with a wider configuration table only.
simulate = FunctionType(ramp.simulate.__code__,dict(vars(ramp),CONFIG=CONFIG),'simulate',ramp.simulate.__defaults__)
INITIAL = {'target':None,'35':.35,'50':.50,'65':.65}


def verified(folder):
    record=read_json(folder/'results.json')
    hashes={'protocol.json':record['protocol_sha256'],**record['artifacts_sha256']}
    x.Z1.verify_hashes({folder/k:v for k,v in hashes.items()})
    return hashes|{'results.json':x.Z1.digest(folder/'results.json')}


def evaluate(book,cost,old):
    dates=book['dates']
    start=book['sessions'].index(dates[0])
    marks=np.array(book['marks'])
    targets=ramp.parent.prev.targets(marks[:,:,0])['vol252']
    def inputs(i,initial=None):
        return (dates[i:],marks[start+i:,:,0],marks[start+i:,:,1],targets[start+i:],x.Z1.FEES[cost],
                targets[start+i-1] if initial is None else initial)
    data=inputs(0)
    full={name:simulate(data,name) for name in CONFIG}
    base=full[BASE]['nav']
    np.testing.assert_allclose(base,book['base'],rtol=1e-11)
    for name in ramp.CONFIG:
        np.testing.assert_allclose(full[name]['nav'],old[name]['nav'],rtol=1e-11)
    starts=[i for i in range(1,len(dates)-252) if dates[i][:7]!=dates[i-1][:7]]
    cohorts={}
    for i in starts:
        row={}
        for label,initial in INITIAL.items():
            sample=inputs(i,initial)
            row[label]={}
            for name in CONFIG:
                sim=simulate(sample,name)
                curve=sim['nav']
                measures={}
                for n in (252,504):
                    if len(curve)>n:
                        m=engine.nav_stats(curve[:n+1],dates[i:i+n+1])
                        measures[str(n)]={k:m[k] for k in ('total','calmar','drawdown')}
                row[label][name]=dict(horizons=measures,terminal=float(curve[-1]),initial=float(sample[-1]),
                    september=any(a[1]=='2025-09-02' for a in sim['trades']),signals=[a[1] for a in sim['trades']])
        cohorts[dates[i]]=row
    results={}
    for name,sim in full.items():
        curve=sim['nav']
        fraction=sim['gross'].mean()/full[BASE]['gross'].mean()
        flat=base[0]*np.r_[1.,np.cumprod(1+fraction*(base[1:]/base[:-1]-1))]
        shifts={d:float(simulate(data,name,single=d)['nav'][-1]/curve[-1]-1) for d in sorted({a[1] for a in sim['trades']})}
        omitted={d:float(simulate(data,name,omit=d)['nav'][-1]/curve[-1]-1) for d in shifts}
        delta=np.diff(np.log(curve/base))
        groups={dates[i]:float(delta[i:i+126].sum()) for i in range(0,len(delta),126)}
        restarts={}
        for n in ('252','504'):
            available=[r for r in cohorts.values() if n in r['target'][name]['horizons']]
            def stat(path):
                return path['horizons'][n]
            a=[stat(r['target'][name]) for r in available]
            b=[stat(r['target'][BASE]) for r in available]
            ratios=[(u['total']+1)/(v['total']+1)-1 for u,v in zip(a,b)]
            dispersion=[]
            for r in available:
                wealth=[1+stat(r[k][name])['total'] for k in ('35','50','65')]
                dispersion.append(max(wealth)/min(wealth)-1)
            restarts[n]=dict(count=len(a),wins=sum(u['calmar']>v['calmar']+1e-10 for u,v in zip(a,b)),
                wealth_wins=sum(z>1e-10 for z in ratios),median_relative=float(np.median(ratios)),
                median_spread=float(np.median(dispersion)),max_spread=float(max(dispersion)),
                max_spread_day=list(cohorts)[int(np.argmax(dispersion))],
                return_quantiles=np.percentile([u['total'] for u in a],[10,50,90]).tolist())
        results[name]=dict(full=ramp.summarize(sim,dates,base),matched=engine.nav_stats(flat,dates),
            periods={f'{n}-{side}':gate.windows(dates,curve,base,n,side=='tail') for n in (126,252) for side in ('head','tail')},
            delay=ramp.summarize(simulate(data,name,lag=2),dates,base),shifts=shifts,omitted=omitted,
            native=engine.nav_stats(curve[-95:],dates[-95:]),restarts=restarts,concentration=gate.concentration(groups))
    return results,cohorts,full,data


def run():
    hashes={folder.name:verified(folder) for folder in (ramp.parent.RUN,ramp.RUN)}
    books=read_json(ramp.parent.RUN/'ledger.json')
    old=read_json(ramp.RUN/'ledger.json')['paths']
    protocol=dict(strategy_id='z2-capital-restarts',strategy_version='0.1.0',baseline=BASE,variants=CONFIG,
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=['2021-10-06','2026-12-10'],parameters=dict(initial=INITIAL,
            horizons=[252,504],precheck='31次双月复核，主压超过25点各5次，超过40点2/1次，稀疏邻域。一次执行仅作归因。'),
        execution='原两仓策略净值持续，外层每月首个共同收盘重开，按前收目标或指定比例初始分账，无旧待办，下一奇数月首个共同收盘确认后次收盘执行。原开账全窗另列。',
        scoring='双成本较低Calmar。全窗相邻步数或相邻宽度，固定126日分段贡献及逐笔撤销，首尾对齐门槛。先504收益训练，每126收益再选。按月重开样本相互重叠只作诊断。',
        robustness=dict(standard=gate.ID,complete_search=False,forward=False,blocks=[6,8]),
        data_visibility=dict(hashes=hashes,code=x.Z1.digest(Path(__file__)),dependencies={p.name:x.Z1.digest(p)
            for p in (Path(ramp.__file__),Path(engine.__file__),Path(gate.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        results,cohorts,paths,data,daily={},{},{},{},{}
        for c,book in books.items():
            results[c],cohorts[c],paths[c],data[c]=evaluate(book,c,old[c])
            daily[c]=np.column_stack([np.diff(paths[c][k]['nav'])/paths[c][k]['nav'][:-1] for k in NAMES])
            print(c,len(cohorts[c]),flush=True)
        pbo={str(n):gate.audit.pbo(daily,n,NAMES) for n in (6,8)}
        dates=data['main'][0]
        selection={}
        for i in range(504,len(dates)-1,126):
            def score(k):
                return min(engine.nav_stats(path[k]['nav'][:i+1],dates[:i+1])['calmar'] for path in paths.values())
            selection[i]=max(NAMES,key=score)
        walk={}
        for c in data:
            selected=simulate(data[c],BASE,selection=selection)['nav']
            walk[c]={k:engine.nav_stats(v[504:],dates[504:]) for k,v in [('chosen',selected),('base',paths[c][BASE]['nav'])]}
        def improves(k):
            return all(t[k]['full']['calmar']>t[BASE]['full']['calmar'] for t in results.values())
        checks={}
        for i,k in enumerate(NAMES):
            w,n=CONFIG[k]
            neighbors=[other for other in NAMES if abs(CONFIG[other][0]-w)/5+abs(CONFIG[other][1]-n)==1]
            dsr={c:gate.dsr(panel,i,len(NAMES)) for c,panel in daily.items()}
            checks[k]=gate.decide({c:t[k]['periods'] for c,t in results.items()},dsr,pbo['8']['pbo'],
                [improves(other) for other in neighbors],all(t[k]['full']['calmar']>t[k]['matched']['calmar'] for t in results.values()),
                all(t[k]['delay']['calmar']>t[BASE]['full']['calmar'] for t in results.values()),improves(k),
                original_limits=all(t[k]['full']['relative']>=0 for t in results.values()))
            checks[k].update(dsr=dsr,neighbors=neighbors)
        lines=['# Z2 分账重启与调拨步数 v0.1.0','','2021-10-06 至 2026-12-10，原始开账全窗与逐月重开分列。重开按前收倒波动目标，初始分账敏感性另用35%、50%、65%。','',
            '|版本|成本|原窗年化|原窗最大回撤|Calmar|最差单笔延迟终值差|重开一年Calmar胜数|重开一年终值差中位数|重开两年终值差中位数|一年初始分账极差中位数|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in CONFIG:
            for c,t in results.items():
                a=t[k]
                m,b,d=a['full'],a['restarts']['252'],a['restarts']['504']
                lines.append(f"|{k}|{c}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['calmar']:.3f}|{min(a['shifts'].values()):+.2%}|{b['wins']}/{b['count']}|{b['median_relative']:+.2%}|{d['median_relative']:+.2%}|{b['median_spread']:.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',cohorts)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},
            results=results,audit=checks,pbo=pbo,walk=walk,selection=selection))


if __name__=='__main__':
    run()
