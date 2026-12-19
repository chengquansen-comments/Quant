"""Counterfactual timing and dependence of the five frozen Z2 capital transfers."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z2_robustness as gate, z2_allocation_review as prev
from .backtest_catalog import catalog_lock, read_json

src,x,engine = prev.source,prev.x,prev.engine
RUN = src.RUN.parent/'z2-baseline-transfer-audit_20261219'
SIGNALS = ('2023-07-03','2024-01-02','2025-09-02','2026-01-02','2026-07-01')
CASES = {f'z2-audit-{d}-{mode}@0.1.0':(d,mode) for d in SIGNALS for mode in ('skip','late','half')}
HORIZONS = (5,20,60,126)


def audit(days, marks, first, cost, old):
    start = days.index(first)
    dates = days[start:]
    prices,gross = marks[:,:,0],marks[:,:,1]
    targets = prev.targets(prices)['vol252']
    fee = x.Z1.FEES[cost]
    def simulate(weights=targets, **kw):
        return engine.outer(days,prices,gross,x.Z1.RULE,start=start,vol=weights,fee_rate=fee,
                            seed=x.Z1.SEED,detail=True,**kw)
    base = simulate()
    nav = base['nav']
    assert dates==[r['date'] for r in old]
    np.testing.assert_allclose(nav,[r['equity'] for r in old],rtol=1e-11)
    np.testing.assert_allclose(base['gross'],[r['gross'] for r in old],rtol=1e-11)
    assert tuple(t[1] for t in base['trades'])==SIGNALS
    results,ledger = {},dict(dates=dates,base=nav.tolist(),paths={})
    def compare(sim):
        curve = sim['nav']
        ratio = sim['gross'].mean()/base['gross'].mean()
        constant = nav[0]*np.r_[1.,np.cumprod(1+ratio*(nav[1:]/nav[:-1]-1))]
        return dict(full=gate.audit.e.stats(sim,dates),relative=float(curve[-1]/nav[-1]-1),
            matched=engine.nav_stats(constant,dates),gross=float(sim['gross'].mean()),trades=sim['trades'],
            windows={f'{width}-{side}':gate.windows(dates,curve,nav,width,side=='tail')
                     for width in (126,252) for side in ('head','tail')})
    for trade,signal,turnover,charge in base['trades']:
        j = days.index(trade)
        i = j-start
        pre = base['leg'][i-1]*prices[j]/prices[j-1]
        target = targets[j-1]
        assert abs(pre.sum()-charge-nav[i])<1e-5
        skip = simulate(skip=(signal,))
        def resume(at,fraction):
            # Replay a changed settlement only, using the same self-financing fee solver.
            idx = at-start
            amounts = skip['leg'][idx]
            share = amounts[0]/sum(amounts)
            effective = share+fraction*(target-share)
            a,b,fx,volume = engine.settle(amounts,(effective,1-effective),gross[at],fee)
            weights = targets.copy()
            weights[at-1] = effective
            suffix = engine.outer(days,prices,gross,x.Z1.RULE,start=at,vol=weights,fee_rate=fee,
                                  seed=a+b,detail=True)
            merged = {k:np.concatenate((skip[k][:idx],suffix[k])) for k in ('nav','gross','leg')}
            merged['trades'] = [t for t in base['trades'] if t[0]<trade]+[(days[at],signal,volume/sum(amounts),fx)]+suffix['trades']
            return merged
        np.testing.assert_allclose(resume(j,1.)['nav'],nav,rtol=1e-11)
        late = resume(j+1,1.)
        half = resume(j,.5)
        for mode,sim in [('skip',skip),('late',late),('half',half)]:
            key = f'z2-audit-{signal}-{mode}@0.1.0'
            metrics = compare(sim)
            metrics['horizons'] = {str(n):dict(date=dates[i+n],relative=float(sim['nav'][i+n]/nav[i+n]-1),
                crypto=float(prices[j+n,0]/prices[j,0]-1),v7=float(prices[j+n,1]/prices[j,1]-1))
                if i+n<len(nav) else None for n in HORIZONS}
            metrics['event'] = dict(signal=signal,execution=trade,pre=float(pre[0]/pre.sum()),target=float(target),
                crypto_transfer=float(base['leg'][i,0]-pre[0]),fee=charge,turnover=turnover)
            results[key] = metrics
            ledger['paths'][key] = sim['nav'].tolist()
    for key,sim in [('z2-alloc-fixed50-b25@0.1.0',simulate(np.full(len(days),.5))),
                    ('z2-audit-delay-all@0.1.0',simulate(delay=2)),(x.BASE,base)]:
        results[key] = compare(sim)
        ledger['paths'][key] = sim['nav'].tolist()
    return results,ledger


def run():
    src_result = read_json(src.RUN/'results.json')
    evidence = {'protocol.json':src_result['protocol_sha256'],**src_result['artifacts_sha256']}
    x.Z1.verify_hashes({src.RUN/k:v for k,v in evidence.items()})
    snap = read_json(x.b.RUN/'ledger.json')
    anchors = read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
    archive = read_json(src.RUN/'ledger.json')
    ext = read_json(src.RUN/'v7_extension.json')['books']
    days = x.r.days_between(x.r.FIRST,src.LAST)
    clocks = x.PH.F.schedule(min(snap['clocks']),src.LAST)
    sessions = sorted(clocks)
    first = snap['portfolio_start']
    protocol = dict(strategy_id='z2-baseline-transfer-audit',strategy_version='0.1.0',baseline=x.BASE,
        variants=CASES|{'z2-audit-delay-all@0.1.0':'delay2','z2-alloc-fixed50-b25@0.1.0':'fixed50'},
        capital=x.Z1.SEED,costs=x.Z1.FEES,windows=[first,src.LAST],parameters=dict(horizons=HORIZONS,band=.25,lookback=252),
        execution='原纽约共同收盘确认，下一共同收盘归位。单次跳过、额外延迟一收盘、仅做一半，后续按原双月检查逻辑重算。加密和V7保护后路径冻结。',
        scoring='各路径相对正式版期末净值和原执行后分期差额，含调拨费用。正式版依赖性诊断，非候选选优。',
        robustness=dict(standard=gate.ID,complete_family=False,forward=False,independent_events='五次反事实相互重叠，不合计贡献'),
        data_visibility=dict(source=src.RUN.name,hashes=evidence,inputs={str(p.relative_to(x.Z1.REPO)):x.Z1.digest(p)
            for p in (Path(__file__),Path(engine.__file__),Path(gate.__file__),Path(prev.__file__),x.b.RUN/'ledger.json',x.b.D.RESEARCH.P.RUN/'anchor_marks.json')}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        ctx,plans,prices,_ = src.targets_and_prices(read_json(src.RUN/'hype_extension.json'))
        basket,checks,levels = src.setup_week(prices,days)
        results,ledger = {},{}
        for cost in x.Z1.FEES:
            native = src.replay(ctx[cost],plans[cost][x.PARENT],x.BASE)
            raw = anchors[cost] | {'crypto_hour':native['hourly']}
            pair = src.rebind(x.r.fixed_pair,LAST=src.LAST)(cost,raw,sessions,clocks,ext[cost],prices,raw['v7_existing'])
            week = x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
            daily = {x.r.closes(d):v for d,v in pair['daily'].items()}
            common = {clocks[d][1]:v for d,v in pair['common'].items()}
            tape,_ = x.r.nightly(daily,common,week,x.Z1.FEES[cost])
            marks = np.array([[tape[clocks[d][1]],pair['semi'][d]] for d in sessions])
            results[cost],ledger[cost] = audit(sessions,marks,first,cost,archive[cost][x.BASE]['portfolio'])
            ledger[cost]['marks'] = marks.tolist()
            ledger[cost]['sessions'] = sessions
            print(cost,'正式路径及逐笔复原通过',flush=True)
        lines = ['# Z2 v1.3.0 外层调拨依赖审计 v0.1.0','',f'{first} 至 {src.LAST}。所有差额为变体净值除以正式净值减一。','',
            '|版本|成本|加密归位前→目标|5日|20日|60日|126日|期末差|年化|回撤|Calmar|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for key in (x.BASE,'z2-audit-delay-all@0.1.0','z2-alloc-fixed50-b25@0.1.0',*CASES):
            for cost,table in results.items():
                a = table[key]
                m = a['full']
                event = a.get('event')
                change = f"{event['pre']:.2%}→{event['target']:.2%}" if event else '—'
                delta = '|'.join(f"{v['relative']:+.2%}" if v else '—' for v in a.get('horizons',dict.fromkeys(HORIZONS)).values())
                lines.append(f"|{key}|{cost}|{change}|{delta}|{a['relative']:+.2%}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['calmar']:.3f}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        jm8_v11.write_frozen(RUN/'ledger.json',ledger)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in ('report.md','ledger.json')},results=results))


if __name__ == '__main__':
    run()
