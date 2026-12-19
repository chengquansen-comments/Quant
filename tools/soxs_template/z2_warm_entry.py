"""Paired capital entry diagnostics, with explicit native warm-up eligibility."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z2_capital_restarts as prev
from .backtest_catalog import read_json,catalog_lock

r,gate,x = prev.ramp,prev.gate,prev.x
RUN = r.RUN.with_name('z2-warm-entry-verified_20261219')
IDS = dict(A=x.BASE,B='z2-prior-book@0.1.0',C='z2-prior-median@0.1.0')
NATIVE = '2026-07-29'


def analyze(book,cost,old):
    days = book['sessions']
    dates = book['dates']
    start = days.index(dates[0])
    assert start>=253 and days[start:]==dates
    marks = np.array(book['marks'])
    prices = marks[:,:,0]
    changes = prices[1:]/prices[:-1]-1
    targets = r.parent.prev.targets(prices)['vol252']
    starts = [0]+[i for i in range(1,len(dates)) if dates[i][:7]!=dates[i-1][:7]]
    def simulate(i,w):
        j = start+i
        data = dates[i:],prices[j:],marks[j:,:,1],targets[j:],x.Z1.FEES[cost],w
        return r.simulate(data,x.BASE)
    histories = {}
    for i in starts:
        j = start+i
        sample = changes[j-253:j-1]
        assert len(sample)==252
        a,b = np.maximum(sample.std(axis=0,ddof=1),1e-6)
        w = np.clip(b/(a+b),.35,.65)
        assert abs(w-targets[j-1])<1e-12
        histories[i] = simulate(i,w)
    np.testing.assert_allclose(histories[0]['nav'],book['base'],rtol=1e-11)
    rows = {}
    for i in sorted(set(starts[1:]+[dates.index(NATIVE)])):
        if len(dates)-i<2:
            continue
        weights = [v['weights'][i-j-1] for j,v in histories.items() if j<i]
        initial = dict(A=targets[start+i-1],B=weights[0],C=float(np.median(weights)))
        row = dict(previous=dates[i-1],first_mark=days[start+i-253],models=len(weights),initial=initial,paths={})
        for label,w in initial.items():
            sim = simulate(i,w)
            nav = sim['nav']
            if label=='A' and dates[i] in old:
                assert np.isclose(nav[-1],old[dates[i]]['target'][x.BASE]['terminal'])
            horizons = {}
            for h in (252,504,len(nav)-1):
                if h>=len(nav):
                    continue
                section = dates[i:i+h+1]
                m = r.engine.nav_stats(nav[:h+1],section)
                m.update(end=section[-1],last_weight=float(sim['weights'][h]),
                         mean_gross=float(sim['gross'][:h+1].mean()))
                horizons[str(h)] = m
            row['paths'][label] = dict(horizons=horizons,trades=sim['trades'])
        rows[dates[i]] = row
    summary = {}
    for h in ('252','504'):
        valid = [v for d,v in rows.items() if d!=NATIVE and h in v['paths']['A']['horizons']]
        baseline = [v['paths']['A']['horizons'][h] for v in valid]
        summary[h] = {}
        for label in IDS:
            data = [v['paths'][label]['horizons'][h] for v in valid]
            ratios = np.array([m['ending']/b['ending']-1 for m,b in zip(data,baseline)])
            spread = [abs(v['initial'][label]-v['initial']['A']) for v in valid]
            summary[h][label] = dict(count=len(data),initial=float(np.median([v['initial'][label] for v in valid])),
                gap=float(np.median(spread)),max_gap=float(max(spread)),relative=float(np.median(ratios)),
                low=float(ratios.min()),high=float(ratios.max()),wins=int(sum(ratios>1e-10)),
                ddwins=sum(m['drawdown']<b['drawdown']-1e-10 for m,b in zip(data,baseline)),
                joint=sum(m['drawdown']<b['drawdown']-1e-10 and float(z)>=-1e-10 for m,b,z in zip(data,baseline,ratios)),
                calmarwins=sum(m['calmar']>b['calmar']+1e-10 for m,b in zip(data,baseline)),
                total=float(np.median([m['total'] for m in data])),dd=float(np.median([m['drawdown'] for m in data])))
    return summary,rows


def run():
    hashes={p.name:prev.verified(p) for p in (r.parent.RUN,prev.RUN)}
    source=read_json(r.parent.RUN/'ledger.json')
    old=read_json(prev.RUN/'ledger.json')
    native=sum(d>=NATIVE for d in source['main']['dates'])-1
    protocol=dict(strategy_id='z2-warm-entry',strategy_version='0.1.0',baseline=x.BASE,variants=IDS,
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=['2021-10-06',NATIVE,'2026-12-10'],
        parameters=dict(warmup=252,bounds=[.35,.65],horizons=[252,504],clock='first monthly common close'),
        execution='A 前收倒波动，B 最早合格历史账前收资金占比，C 全部较早按A建立的月初账和首账前收占比中位数。开账无旧待办，此后统一按奇数月首个纽约共同收盘检查，超25点次收盘归位。两仓保护后净值连续，初始建账无额外成本。',
        scoring='同日起止逐对比较，累计收益和最大回撤，按开账月汇总。共享历史，禁止把重叠起点当独立样本。单列原生行情后段及2026年11月开账。',
        robustness=dict(standard=gate.ID,selection='固定三种入口描述性比较，不选优',native_returns=native,
            native_eligible=native>=252,forward=False,complete_family=False,neighbors='固定入口无调参',events='重叠开账仅诊断'),
        data_visibility=dict(source=hashes,code=x.Z1.digest(Path(__file__)),dependencies={p.name:x.Z1.digest(p) for p in (Path(r.__file__),Path(prev.__file__),Path(gate.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        results,ledger={},{}
        lines=['# Z2 252 日预热与同日起算 v0.1.0','','正式全原生预热不足，以下为已见历史含代理诊断。资金比例指加密，V7 为余数。各列分别取中位数，胜数按同一开账月配对。','',
            '|版本|成本|持有收益数|开账月数|加密初始|距A绝对差|累计收益|最大回撤|相对A终值|收益胜|回撤胜|双赢|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for cost,book in source.items():
            results[cost],ledger[cost]=analyze(book,cost,old[cost])
            for h,group in results[cost].items():
                for k,a in group.items():
                    lines.append(f"|{IDS[k]}|{cost}|{h}|{a['count']}|{a['initial']:.2%}|{a['gap']:.2%}|{a['total']:.2%}|{a['dd']:.2%}|{a['relative']:+.2%}|{a['wins']}|{a['ddwins']}|{a['joint']}|")
        for d in (NATIVE,'2026-11-02'):
            lines+=['',f'## {d} 至 2026-12-10','','|版本|成本|初始加密|期末加密|累计收益|最大回撤|','|---|---|---:|---:|---:|---:|']
            for c,rows in ledger.items():
                for k,v in rows[d]['paths'].items():
                    m=list(v['horizons'].values())[-1]
                    lines.append(f"|{IDS[k]}|{c}|{rows[d]['initial'][k]:.2%}|{m['last_weight']:.2%}|{m['total']:.2%}|{m['drawdown']:.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',ledger)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},results=results))


if __name__=='__main__':
    run()
