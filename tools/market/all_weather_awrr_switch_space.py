"""AW-RR-LOOP-003. Hindsight choice among three frozen, risk-eligible monthly books."""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_awrr_skip_support as source
from tools.market.all_weather_awdr import ASSETS, EQ, GROUPS, ROUTE_CAPS, x1
from tools.market.all_weather_dest1_analysis import PERIODS, STRESS, slices
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_stage1r import js, sha, years
from tools.market.all_weather_v21 import engine, metrics


OUT = source.OUT.parent / '003'
PLAN = '8058537b993b1562838e44bda50a97918c59b650'
SOURCES = {'B': 'S95-RB40', 'M': 'S95-J-MV', 'T': 'S90-J-TREND'}
VERSIONS = {'B': 'S95-RB40@1.0.0', 'M': 'RR003-M@1.0.0', 'T': 'RR003-T@1.0.0',
            'O': 'RR003-ORACLE@1.0.0'}
COSTS = (10, 20)
TOL = 2e-9


@dataclass
class Account:
    shares: np.ndarray
    cash: float
    nav: float


def read_anchors(m, guard, parent, cov, limits):
    """Rebuild and verify the original three accounts before looking at next-month outcomes."""
    hashes = {}

    def load(name):
        path = source.verified(name)
        hashes[name] = sha(path)
        return pd.read_csv(path, float_precision='round_trip')

    audit = load('fixed-scale/scale_audit.csv').set_index(['route', 'date'])
    load('paths/RB40-targets.csv')
    anchor = load('comparison.csv').query('mode == "regular" and window == "全期"').set_index(['route', 'bps'])
    dates = [m.dates[t] for t in parent]
    marks = [t for t in parent if t+1 < len(m.dates)]
    assert len(marks) == 222 and marks[0] == m.start-1 and len(m.dates)-m.start == 4654
    records, checks, books = [], [], {}
    for code, key in SOURCES.items():
        prefix = 'fixed-scale/paths/'+key
        frozen = load(prefix+'-targets.csv').set_index('date')
        original = load(prefix+'.csv.gz')
        trades = load(prefix+'-orders.csv.gz')
        assert list(frozen.index) == dates
        books[code] = {}
        for t in marks:
            day = m.dates[t]
            r = frozen.loc[day]
            log = audit.loc[(key, day)]
            pre = np.array([r.Equity/2, r.TLT, r.IEF, r.GLD, r.DBC, r.Equity/2])
            w = source.full(pre)
            pre[4] *= 2. if guard[t] else 1.
            assert pre.min() >= -TOL and pre.sum() <= 1.+TOL
            assert (np.bincount(GROUPS, weights=pre) <= ROUTE_CAPS+TOL).all()
            assert abs(pre.sum()-log.actual_pre_guard_capital) < TOL
            component = w * (cov[t] @ w)
            share = component[EQ].sum()/component[:-1].sum()
            risk = np.sqrt(component.sum())
            np.testing.assert_allclose([share, share, risk, limits[t], w[-1]],
                [log.actual_euler, r.computed_equity_share, r.risk, log.equity_limit, r.BIL], atol=TOL, rtol=0)
            assert share <= limits[t]+TOL
            b = parent[t].copy()
            if guard[t]:
                b[4] *= .5
            b = source.full(b)
            ceiling = np.sqrt(b @ cov[t] @ b)
            books[code][t] = pre
            records.append(dict(t=t, date=day, next_open=m.dates[t+1], path=code, source=key,
                                eligible=risk<=ceiling+TOL, forecast_vol=risk, vol_limit=ceiling,
                                stock_rc=share, stock_limit=limits[t], fallback=log.disposition,
                                dbc_protected=guard[t], **dict(zip(ASSETS, w, strict=True))))
        for bps in COSTS:
            f, o, _, residual = x1.replay(m, key, books[code], guard, bps)
            old = original.query('mode=="regular" and bps==@bps')
            fills = trades.query('mode=="regular" and bps==@bps')
            assert list(old.date) == list(f.date) and list(fills.execution_date) == list(o.execution_date)
            for frame, prior, cols, tol in [
                (f,old,['nav','cost','cash'],2e-7), (f,old,['w_'+a for a in ASSETS],1e-11),
                (o,fills,['fee','notional'],1e-6)]:
                np.testing.assert_allclose(frame[cols], prior[cols], rtol=0, atol=tol)
            checks.append(dict(path=key, bps=bps, sessions=len(f), fills=len(o), max_account_error=residual,
                               max_nav_error=float(np.max(abs(f.nav.to_numpy()-old.nav.to_numpy())))))
    table = pd.DataFrame(records).sort_values(['t','path'])
    pool = table[table.eligible].groupby('t').path.agg(''.join).to_dict()
    counts = dict(Counter(pool.values()))
    assert counts == {'BMT':159,'BT':41,'BM':9,'B':13}, counts
    for key in ('SPY','A0'):
        baseline = load('paths/'+key+'.csv.gz')
        for bps in COSTS:
            f = baseline.query('mode=="regular" and bps==@bps')
            assert list(f.date)==list(m.dates[m.start:])
            stats = metrics.risk_metrics(metrics.returns(f),m.cash_returns[m.start:],years(f.date))
            for field in ('cagr','max_drawdown','daily_es95'):
                assert abs(stats[field]-anchor.loc[(key,bps),field]) < 1e-10
    save(OUT/'eligibility.csv',table.drop(columns='t'))
    js(OUT/'input_checks.json',dict(plan=PLAN,source=source.FROZEN,manifest_sha256=source.MANIFEST_SHA,
        files=hashes,market='AW-X load_frozen, original seven-asset total-return panel',
        account_checks=checks,eligible_sets=counts,versions=VERSIONS))
    return books, pool, anchor


def branch(m, guard, start, stop, pre, state):
    """One monthly branch runs from a shared close through the next signal close, inclusive."""
    shares, cash, nav = state.shares.copy(), state.cash, state.nav
    fees = notional = 0.
    path = []
    for day in range(start+1,stop+1):
        signal = day-1
        target = None
        if signal == start:
            target = pre.copy()
            if guard[signal]:
                target[4] *= .5
        elif guard[signal] != guard[signal-1] and pre[4] > 0.:
            held = shares*m.closes[signal]/nav
            target = source.forced_weights(held,pre[4],guard[signal],guard[signal-1])
        cash *= m.bill_open[day]/m.bill_close[signal]
        if target is not None:
            order = nav*target/m.closes[signal]
            shares,cash,traded,fee = engine.fill(shares,cash,order,m.opens[day],.001,.001,False)
            fees += fee
            notional += traded
        cash *= m.bill_close[day]/m.bill_open[day]
        nav = float(cash+shares@m.closes[day])
        assert cash>=0 and nav>0 and shares.min()>=0
        path.append(nav)
    return Account(shares,cash,nav),path,fees,notional


def choose(m, guard, books, pool):
    state = Account(np.zeros(6), engine.CAPITAL, engine.CAPITAL)
    marks = list(pool)
    trajectory, logs, choices = [], [], {}
    for t,end in zip(marks,marks[1:]+[len(m.dates)-1],strict=True):
        trials = {k:branch(m,guard,t,end,books[k][t],state) for k in pool[t]}
        winner = max(trials,key=lambda k:trials[k][0].nav)
        choices[t] = winner
        for key,(after,_,fees,traded) in trials.items():
            logs.append(dict(signal=m.dates[t], open=m.dates[t+1], end=m.dates[end], eligible=pool[t],
                             path=key, chosen=key==winner, start_nav=state.nav, start_BIL=state.cash,
                             end_nav=after.nav, end_BIL=after.cash, branch_fees=fees, branch_notional=traded,
                             net_return=after.nav/state.nav-1,
                             **{'initial_'+a:shares for a,shares in zip(ASSETS[:-1],state.shares,strict=True)}))
        state,path,_,_ = trials[winner]
        trajectory.extend(path)
    save(OUT/'monthly_branches.csv',pd.DataFrame(logs))
    return choices,np.array(trajectory)


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    m,guard,parent,cov,limits=source.load_inputs()
    books,pool,anchor=read_anchors(m,guard,parent,cov,limits)
    winners,trace=choose(m,guard,books,pool)
    clock,windows=slices(m)
    duration=years(clock)
    summary,ledgers,orders,choices=[],[],[],[]
    paths={}
    for code,version in VERSIONS.items():
        selection=winners if code=='O' else {t:code if code in group else 'B' for t,group in pool.items()}
        targets={t:books[k][t] for t,k in selection.items()}
        previous = None
        changed = 0
        for t,k in selection.items():
            switch = previous is not None and previous!=k
            changed += int(switch)
            choices.append(dict(route=code,signal=m.dates[t],execution_date=m.dates[t+1],
                                set=pool[t],selected=k,switch=switch))
            previous=k
        for bps in COSTS:
            f,o,_,error=x1.replay(m,code,targets,guard,bps)
            if code=='O' and bps==10:
                np.testing.assert_allclose(f.nav,trace,rtol=0,atol=2e-7)
                trace_error=float(np.max(abs(f.nav-trace)))
            paths[code,bps]=f
            ledgers.append(f.assign(route=code,bps=bps))
            orders.append(o.assign(route=code,bps=bps))
            stats=metrics.risk_metrics(metrics.returns(f),m.cash_returns[m.start:],duration)
            cap=1.05*anchor.loc[('A0',bps),'daily_es95']
            summary.append(dict(route=code,version=version,bps=bps,hindsight_only=code=='O',
                                switches=changed,es95_limit=cap,fees_usd=f.cost.sum(),
                                annual_turnover=f.turnover.iloc[1:].sum()/duration,max_account_error=error,**stats))
    save(OUT/'daily.csv.gz',pd.concat(ledgers,ignore_index=True))
    save(OUT/'orders.csv.gz',pd.concat(orders,ignore_index=True))
    save(OUT/'decisions.csv',pd.DataFrame(choices))
    results=pd.DataFrame(summary)
    save(OUT/'comparison.csv',results)
    pairs,periods=[],[]
    for bps in COSTS:
        table=results[results.bps==bps].set_index('route')
        best=table.loc[['B','M','T'],'cagr'].idxmax()
        oracle=table.loc['O']
        base=table.loc['B','cagr']
        benchmark=anchor.loc[('SPY',bps),'cagr']
        pair={}
        for code in ('O',best):
            f=paths[code,bps]
            nav=f.nav.to_numpy()
            prior=np.r_[engine.CAPITAL,nav[:-1]]
            gross=np.log((nav+f.cost.to_numpy())/prior)
            fee=np.log(nav/(nav+f.cost.to_numpy()))
            pair[code]=np.stack([gross,fee,gross+fee])
        difference=pair['O']-pair[best]
        rates=difference.sum(axis=1)
        assert abs(rates[2]-duration*(np.log1p(oracle.cagr)-np.log1p(table.loc[best,'cagr'])))<1e-10
        pairs.append(dict(bps=bps,strongest=best,spy_cagr=benchmark,base_cagr=base,
            strong_cagr=table.loc[best,'cagr'],oracle_cagr=oracle.cagr,half_threshold=(benchmark+base)/2,
            gap_closed=(oracle.cagr-base)/(benchmark-base),gap_to_SPY=benchmark-oracle.cagr,
            net_cagr_edge=oracle.cagr-table.loc[best,'cagr'],gross_log_edge=rates[0],
            fee_log_edge=rates[1],net_log_edge=rates[2],fee_delta_usd=oracle.fees_usd-table.loc[best,'fees_usd'],
            drawdown_ok=oracle.max_drawdown<=.157748,es_ok=oracle.daily_es95<=oracle.es95_limit))
        for name,(mask,kind) in windows.items():
            if name=='全期':continue
            periods.append(dict(bps=bps,reference=best,window=name,
                kind='segment' if name in PERIODS else 'stress' if name in STRESS else kind,
                log_edge=difference[2,mask].sum(),surviving_log_edge=difference[2,~mask].sum()))
    contrasts=pd.DataFrame(pairs)
    influence=pd.DataFrame(periods)
    save(OUT/'contrasts.csv',contrasts)
    save(OUT/'periods.csv',influence)
    main=influence[influence.bps==10]
    largest=main.loc[main.groupby('kind').log_edge.idxmax()]
    excluded=largest[largest.kind.isin(['calendar_year','stress'])]
    assert len(excluded)==2
    gates=dict(half_gap=bool(pairs[0]['gap_closed']>=.5),beats_controls=bool((contrasts.net_cagr_edge>0).all()),
               drawdown=bool(contrasts.drawdown_ok.all()),es95=bool(contrasts.es_ok.all()),
               segments=int((main[main.kind=='segment'].log_edge>0).sum())>=2,
               concentration=bool((excluded.surviving_log_edge>0).all()))
    result=dict(experiment=VERSIONS['O'],hindsight_only=True,checks=gates,
                opportunity='SUPPORTED_FOR_FURTHER_STUDY' if all(gates.values()) else 'STOP',
                selection_counts=dict(Counter(winners.values())),selected_sequence_max_nav_error=trace_error,
                biggest_contributors=excluded.to_dict(orient='records'),eligible_for_promotion=False)
    js(OUT/'result.json',result)
    print(result)


if __name__=='__main__':
    run()
