"""Frozen allocation-only comparison over Z2's post-protection sleeve marks."""
from dataclasses import replace
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z2_bottom_entry_through_latest as source
from .backtest_catalog import catalog_lock, read_json

x = source.x
engine = x.PH.F.engine
RUN = source.RUN.parent / 'z2-allocation-review_20261219'
BASE = x.BASE
METHODS = ['fixed35', 'fixed40', 'fixed50', 'fixed60', 'fixed65',
           'vol20', 'vol60', 'vol120', 'vol252', 'blend', 'maxvol', 'down60', 'down252']
CASES = {(BASE if method == 'vol252' and band == 25 else f'z2-alloc-{method}-b{band}@0.1.0'):
         (method, band) for method in METHODS for band in (25, 15, 10)}


def targets(prices):
    changes = prices[1:] / prices[:-1] - 1
    risk = {}
    for n in (20, 60, 120, 252):
        windows = np.lib.stride_tricks.sliding_window_view(changes, n, axis=0)
        for kind in ('vol', 'down'):
            values = np.full_like(prices, np.nan)
            values[n:] = (windows.std(axis=2, ddof=1) if kind == 'vol' else
                          np.sqrt(np.mean(np.minimum(windows, 0)**2, axis=2)))
            risk[f'{kind}{n}'] = values
    risk['blend'] = (risk['vol20'] + risk['vol60'] + risk['vol252']) / 3
    risk['maxvol'] = np.maximum(risk['vol60'], risk['vol252'])
    result = {}
    for method in METHODS:
        if method.startswith('fixed'):
            result[method] = np.full(len(prices), int(method[5:]) / 100)
        else:
            a, b = np.maximum(risk[method], 1e-6).T
            result[method] = np.clip(b / (a+b), .35, .65)
    return result


def replay(days, prices, gross, first, cost, original):
    start = days.index(first)
    choices = targets(prices)
    calendar = engine.clocks(days)
    dates = days[start:]
    out = {}
    for name, (method, band) in CASES.items():
        rule = replace(x.Z1.RULE, band=band/100)
        def simulate(delay=1, skip=()):
            return engine.outer(days, prices, gross, rule, start=start, vol=choices[method],
                                fee_rate=x.Z1.FEES[cost], reviews=calendar, delay=delay, skip=skip, detail=True)
        sim = simulate()
        nav = sim['nav']
        if name == BASE:
            assert dates == [r['date'] for r in original]
            np.testing.assert_allclose(nav, [r['equity'] for r in original], rtol=1e-11)
            np.testing.assert_allclose(sim['gross'], [r['gross'] for r in original], rtol=1e-11)
        windows = {}
        for label, left, right in [('early', first, '2023-12-29'), ('late', '2023-12-29', source.LAST),
                                   ('native', '2026-07-29', source.LAST)]:
            i, j = dates.index(left), dates.index(right)+1
            windows[label] = engine.nav_stats(nav[i:j], dates[i:j])
        omitted = {signal: float(simulate(skip=(signal,))['nav'][-1]) for _, signal, _, _ in sim['trades']}
        out[name] = dict(full=engine.stats(sim, dates), windows=windows, transfers=sim['trades'],
                         average_gross=float(np.mean(sim['gross'])), delay2=engine.stats(simulate(2), dates),
                         omit_one_ending=omitted, last_target=float(choices[method][-1]),
                         last_share=float(sim['leg'][-1,0]/nav[-1]))
    return out


def run():
    src = read_json(source.RUN/'results.json')
    evidence = {'protocol.json':src['protocol_sha256'], **src['artifacts_sha256']}
    x.Z1.verify_hashes({source.RUN/k:v for k,v in evidence.items()})
    snapshot = read_json(x.b.RUN/'ledger.json')
    frozen = read_json(source.RUN/'protocol.json')
    anchors = read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
    archive = read_json(source.RUN/'ledger.json')
    ext = read_json(source.RUN/'v7_extension.json')['books']
    days = x.r.days_between(x.r.FIRST,source.LAST)
    clocks = x.PH.F.schedule(min(snapshot['clocks']),source.LAST)
    sessions = sorted(clocks)
    first = snapshot['portfolio_start']
    protocol = dict(strategy_id='z2-allocation-review',strategy_version='0.1.0',baseline=BASE,variants=CASES,
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=[first,'2023-12-29','2026-07-29',source.LAST],
        parameters=dict(bounds=[.35,.65],clock='2month',band_unit='percentage points',delay=[1,2],
            blend='mean of 20/60/252 standard deviations',maxvol='max of 60/252',down='zero-target downside RMS'),
        execution='冻结正式两仓保护后净值，奇数月首个纽约共同收盘检查，严格超带后下一共同收盘复利调拨。首笔按前收目标。',
        scoring='全窗、前后段、原生段、额外延迟和逐笔撤销；按平均总敞口近邻对比。已见历史。',
        data_visibility=dict(source=source.RUN.name, hashes=evidence, code=x.Z1.digest(Path(__file__)),
            inputs={str(p.relative_to(x.Z1.REPO)):x.Z1.digest(p) for p in (x.b.RUN/'ledger.json',x.b.D.RESEARCH.P.RUN/'anchor_marks.json',Path(engine.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        ctx,plans,prices,_ = source.targets_and_prices(read_json(source.RUN/'hype_extension.json'))
        basket,checks,levels = source.setup_week(prices,days)
        results = {}
        for cost in x.Z1.FEES:
            native = source.replay(ctx[cost],plans[cost][x.PARENT],BASE)
            raw = anchors[cost] | {'crypto_hour':native['hourly']}
            pair = source.rebind(x.r.fixed_pair,LAST=source.LAST)(cost,raw,sessions,clocks,ext[cost],prices,raw['v7_existing'])
            week = x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
            daily = {x.r.closes(d):v for d,v in pair['daily'].items()}
            common = {clocks[d][1]:v for d,v in pair['common'].items()}
            tape,_ = x.r.nightly(daily,common,week,x.Z1.FEES[cost])
            marks = np.array([[tape[clocks[d][1]],pair['semi'][d]] for d in sessions])
            results[cost] = replay(sessions,marks[:,:,0],marks[:,:,1],first,cost,archive[cost][BASE]['portfolio'])
            print(cost,'正式净值与敞口对账通过',flush=True)
        lines = ['# Z2 外层配额与调拨门槛 v0.1.0','',f'{first} 至 {source.LAST}。双月检查，b 为偏离百分点。历史含代理预热。','',
            '|方案|成本|年化|最大回撤|Calmar|平均总敞口|调拨|前段Calmar|后段Calmar|原生段累计|多延迟一日Calmar|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for key in [BASE,*sorted(set(CASES)-{BASE})]:
            for cost,table in results.items():
                row = table[key]
                m,w = row['full'],row['windows']
                lines.append(f"|{key}|{cost}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['calmar']:.3f}|{row['average_gross']:.2%}|{m['trades']}|{w['early']['calmar']:.3f}|{w['late']['calmar']:.3f}|{w['native']['total']:.2%}|{row['delay2']['calmar']:.3f}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={'report.md':x.Z1.digest(RUN/'report.md')},results=results))


if __name__ == '__main__':
    run()
