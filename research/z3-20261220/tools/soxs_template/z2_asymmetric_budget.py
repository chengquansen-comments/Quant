"""Joint diagnostic of asymmetric capital weights and separate daily risk caps."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z2_allocation_review as previous
from .backtest_catalog import catalog_lock, read_json

source, x, engine = previous.source, previous.x, previous.engine
RUN = previous.RUN.parent / 'z2-asymmetric-budget_20261219'
BASE = x.BASE
ALLOCATION = ['vol252', 'fixed50'] + [f'rms{n}-{weight}' for n in (60,252) for weight in (0,25,50,75,100)]
CASES = {BASE if name == 'vol252' else f'z2-budget-{name}@0.1.0': (name, None, None) for name in ALLOCATION}
for method in ('fixed50','vol252','rms252-50'):
    for alpha in (0,50,100):
        for days in (20,60):
            CASES[f'z2-budget-{method}-risk{days}-{alpha}@0.1.0'] = method, days, alpha


def mass(ret, alpha, axis=None):
    return np.sqrt(np.mean(np.minimum(ret,0)**2 + alpha/100*np.maximum(ret,0)**2, axis=axis))


def capital(prices):
    result = previous.targets(prices)
    ret = prices[1:]/prices[:-1]-1
    for n in (60,252):
        w = np.lib.stride_tricks.sliding_window_view(ret,n,axis=0)
        for alpha in (0,25,50,75,100):
            a,b = np.maximum(mass(w,alpha,2),1e-6).T
            result[f'rms{n}-{alpha}'] = np.r_[np.full(n,np.nan),np.clip(b/(a+b),.35,.65)]
    return result


def risk_ratios(prices, gross, start, shares, n, alpha):
    ret = prices[1:]/prices[:-1]-1
    ratios = []
    for i, share in enumerate(shares, start):
        weights = np.array([share,1-share])
        reference = mass(ret[i-252:i] @ weights,alpha)
        typical = np.sqrt(np.mean(gross[i-n:i]**2,axis=0))
        # Shrink the current/typical exposure ratio towards one to avoid tiny denominators.
        adjustment = (gross[i]+typical)/np.maximum(2*typical,1e-6)
        risk = mass(ret[i-n:i] @ (weights*adjustment),alpha)
        ratios.append(risk/max(reference,1e-6))
    return np.array(ratios)


def scale_path(ratio, lag):
    scale = np.ones(len(ratio))
    for i in range(lag,len(scale)):
        signal = i-lag
        goal = max(.5, 1/max(1.,ratio[signal]))
        last = scale[i-1]
        if goal < last and last < 1 and (signal == 0 or ratio[signal-1] <= 1):
            goal = last
        scale[i] = last + np.clip(goal-last,-.10,.10)
    return scale


def overlay(sim, scale, fee):
    returns = sim['nav'][1:]/sim['nav'][:-1]-1
    charges = np.abs(np.diff(scale))*sim['gross'][1:]*fee
    factors = (1+scale[:-1]*returns)*(1-charges)
    assert min(factors)>0
    return np.r_[1.,np.cumprod(factors)]*sim['nav'][0]


def metrics(nav, dates, benchmark):
    m = engine.nav_stats(nav, dates)
    dd = 1-nav/np.maximum.accumulate(nav)
    episodes = np.cumsum(dd==0)
    ret = np.diff(np.log(nav))
    base = np.diff(np.log(benchmark))
    positive = base>0
    return m | dict(dd10=len(np.unique(episodes[dd>=.10])), capture=float(ret[positive].sum()/base[positive].sum()))


def compare(days, prices, gross, first, cost, original):
    start = days.index(first)
    dates = days[start:]
    weights = capital(prices)
    fee = x.Z1.FEES[cost]
    simulations = {method:engine.outer(days,prices,gross,x.Z1.RULE,start=start,vol=weights[method],
        fee_rate=fee,seed=x.Z1.SEED,detail=True) for method in ALLOCATION}
    baseline = simulations['vol252']['nav']
    assert dates == [r['date'] for r in original]
    np.testing.assert_allclose(baseline,[r['equity'] for r in original],rtol=1e-11)
    np.testing.assert_allclose(simulations['vol252']['gross'],[r['gross'] for r in original],rtol=1e-11)
    results, ledger = {}, {}
    split = dates.index('2023-12-29')
    native = dates.index('2026-07-29')
    for key,(method,n,alpha) in CASES.items():
        sim = simulations[method]
        share = sim['leg'][:,0]/sim['nav']
        ratio = risk_ratios(prices,gross,start,share,n,alpha) if n else np.ones(len(dates))
        scale = scale_path(ratio,1)
        nav = overlay(sim,scale,fee) if n else sim['nav']
        exposure = float(np.mean(sim['gross']*scale))
        match = exposure/np.mean(sim['gross'])
        flat = overlay(sim,np.full(len(dates),match),fee)
        risk_match = np.std(nav[1:]/nav[:-1]-1)/np.std(sim['nav'][1:]/sim['nav'][:-1]-1)
        scaled = overlay(sim,np.full(len(dates),risk_match),fee)
        delta = np.diff(np.log(nav/flat))
        annual = {str(year):float(np.expm1(sum(v for d,v in zip(dates[1:],delta) if d.startswith(str(year)))))
                  for year in range(2021,2027)}
        results[key] = dict(full=metrics(nav,dates,baseline), matched=metrics(flat,dates,baseline),
            risk_matched=metrics(scaled,dates,baseline), delay2=metrics(overlay(sim,scale_path(ratio,2),fee),dates,baseline),
            early=metrics(nav[:split+1],dates[:split+1],baseline[:split+1]),
            late=metrics(nav[split:],dates[split:],baseline[split:]),
            native=metrics(nav[native:],dates[native:],baseline[native:]),
            average_gross=exposure, years_vs_flat=annual, omit_best_day_vs_flat=float(np.expm1(delta.sum()-delta.max())),
            trades=sim['trades'], cuts=int(np.sum(np.diff(scale)<-1e-10)),
            episodes=int(np.sum((scale[:-1]==1)&(scale[1:]<1))), reduced_closes=int(np.sum(scale<1)),
            turnover=float(np.sum(np.abs(np.diff(scale))*sim['gross'][1:])))
        ledger[key] = dict(nav=nav.tolist(),scale=scale.tolist(),capital_share=share.tolist())
    return results,dict(dates=dates,paths=ledger)


def run():
    src = read_json(source.RUN/'results.json')
    evidence = {'protocol.json':src['protocol_sha256'], **src['artifacts_sha256']}
    x.Z1.verify_hashes({source.RUN/k:v for k,v in evidence.items()})
    snapshot = read_json(x.b.RUN/'ledger.json')
    anchors = read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
    archive = read_json(source.RUN/'ledger.json')
    ext = read_json(source.RUN/'v7_extension.json')['books']
    days = x.r.days_between(x.r.FIRST,source.LAST)
    clocks = x.PH.F.schedule(min(snapshot['clocks']),source.LAST)
    sessions = sorted(clocks)
    first = snapshot['portfolio_start']
    protocol = dict(strategy_id='z2-asymmetric-budget',strategy_version='0.1.0',baseline=BASE,variants=CASES,
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=[first,'2023-12-29','2026-07-29',source.LAST],
        parameters=dict(bounds=[.35,.65],clock='2month',band=.25,delay=[1,2],step=.10,floor=.50,
            upside_weight_percent=[0,25,50,75,100],risk='20/60日两仓收益按当前资本权重合成，各腿乘以当前名义与历史均方根名义之比和1的均值，除以252日同权重风险'),
        execution='已完成纽约共同日收盘计算，下一共同收盘起缩放虚拟母组合并留现金，每步最多10个百分点，进一步减仓要求连续超预算。按当日总名义扣增量换手费。子仓和本金调拨继续按未缩放母组合运行。',
        scoring='双成本，固定平均敞口及等波动事后诊断，前后段、原生段、延迟和去最佳日。已见历史，子仓代理。',
        data_visibility=dict(source=source.RUN.name,hashes=evidence,code=x.Z1.digest(Path(__file__)),
            inputs={str(p.relative_to(x.Z1.REPO)):x.Z1.digest(p) for p in (x.b.RUN/'ledger.json',x.b.D.RESEARCH.P.RUN/'anchor_marks.json',Path(engine.__file__),Path(previous.__file__))}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        ctx,plans,prices,_ = source.targets_and_prices(read_json(source.RUN/'hype_extension.json'))
        basket,checks,levels = source.setup_week(prices,days)
        results,history = {},{}
        for cost in x.Z1.FEES:
            native = source.replay(ctx[cost],plans[cost][x.PARENT],BASE)
            raw = anchors[cost] | {'crypto_hour':native['hourly']}
            pair = source.rebind(x.r.fixed_pair,LAST=source.LAST)(cost,raw,sessions,clocks,ext[cost],prices,raw['v7_existing'])
            week = x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
            daily = {x.r.closes(d):v for d,v in pair['daily'].items()}
            common = {clocks[d][1]:v for d,v in pair['common'].items()}
            tape,_ = x.r.nightly(daily,common,week,x.Z1.FEES[cost])
            marks = np.array([[tape[clocks[d][1]],pair['semi'][d]] for d in sessions])
            results[cost],history[cost] = compare(sessions,marks[:,:,0],marks[:,:,1],first,cost,archive[cost][BASE]['portfolio'])
            print(cost,'基准逐日验证通过',flush=True)
        lines = ['# Z2 非对称波动配额和独立风险预算 v0.1.0','',f'{first} 至 {source.LAST}，纽约共同收盘。早期含代理，短窗继承本金路径。','',
            '|版本|成本|年化|最大回撤|10%回撤次数|Calmar|同敞口Calmar|同风险Calmar|平均敞口|上行捕获|原生段收益|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for key in CASES:
            for cost,table in results.items():
                row = table[key]
                m = row['full']
                lines.append(f"|{key}|{cost}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['dd10']}|{m['calmar']:.3f}|{row['matched']['calmar']:.3f}|{row['risk_matched']['calmar']:.3f}|{row['average_gross']:.2%}|{m['capture']:.2%}|{row['native']['total']:.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',history)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},results=results))


if __name__ == '__main__':
    run()
