"""RR-2B isolated replay. All production paths are imported read-only."""
import argparse
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from tools.market import all_weather_awdr as dr, all_weather_awdr4 as dr4
from tools.market.all_weather_awdr2 import moment
from tools.market.all_weather_stage1r import csv, js, sha
from tools.market.all_weather_v21 import metrics, pipe_a

OUT = dr.ROOT / 'reports/research/all-weather-return-risk-allocation/rr-2b'
MAIN = ('C-COND', 'C-DEF', 'C-PREM', 'C-TREND', 'C-MRC')
NEAR = ('C-COND105', 'C-COND147')
SLEEVES = ('Equity', 'TLT', 'IEF', 'GLD', 'DBC', 'BIL')
COLS = dr4.BOOK_COL
EXPOSURES = ('STOCK', 'BETA', 'CASH', 'VOL')
COLLAPSE = np.eye(7)[[0, 1, 2, 3, 4, 6]].T
COLLAPSE[0, 0] = COLLAPSE[5, 0] = .5


def collapse(w):
    return np.r_[w[0] + w[5], w[1:5], 1. - w.sum()]


def euler(w, covariance):
    component = w * (covariance @ w)
    return component[:5] / component[:5].sum()


def features(m, parent):
    mix = dr.x1.sleeve_market(m, dr.x1.inner_mix(m)[0])
    rv = dr.x1.s.rv.observations(mix, 126)
    rows = np.c_[m.returns, m.cash_returns]
    bill = np.log(m.bill_close)
    recent = []
    data = {}
    for t, goal in parent.items():
        cov = pipe_a.estimate(rows, t) * 252.
        c = COLLAPSE.T @ cov @ COLLAPSE
        w = collapse(goal)
        risk = np.sqrt(w @ c @ w)
        marginal = (c @ w)[:5] / risk
        mrc = np.where(marginal > 0., marginal - np.median(recent[-12:], axis=0), 0.) if len(recent) >= 12 else np.full(5, np.nan)
        recent.append(marginal)
        trend = mix.log_index[t-21] - mix.log_index[t-210]
        premium = mix.log_index[t] - mix.log_index[t-756] - (bill[t] - bill[t-756]) if t >= 756 else np.full(5, np.nan)
        scores = {'TREND': -trend, 'PREM': -premium, 'MRC': mrc}
        counts = {}
        for n in (105, 126, 147):
            cond, count = dr4.conditional(rows, t, n)
            scores[f'COND{n}'] = np.r_[0., cond]
            counts[n] = count
        ordinary = np.corrcoef(mix.returns[t-125:t+1].T)[0]
        data[t] = dict(cov=c, core_cov=pipe_a.estimate(mix.returns, t), target=w, euler=euler(w,c),
                       marginal=marginal, sigma=risk, scores=scores, counts=counts, trend=trend,
                       ordinary=ordinary, vol=np.sqrt(np.diag(c)[:5]), rv=dr.x1.s.rv.candidates(rv[t], 'relative_high_vol'))
    return data


def allocate(score, anchor, scope, cut, cap):
    donors = np.isfinite(score) & (score > 0.)
    receivers = np.isfinite(score) & ~donors
    if scope == 'defense':
        donors[0] = receivers[0] = False
    if not donors.any():
        return anchor, donors, receivers, 'UNKNOWN' if not np.isfinite(score[1:]).all() else 'NO_SIGNAL'
    if not receivers[1:].any():
        return anchor, donors, receivers, 'NO_DEFENSIVE_RECEIVER'
    released = anchor * donors * cut
    proposed = anchor - released + released.sum() * anchor * receivers / anchor[receivers].sum()
    if proposed[0] > cap + 1e-12:
        return anchor, donors, receivers, 'STRATEGIC_EQUITY_CAP'
    assert np.isclose(proposed.sum(), 1.) and proposed.min() > 0.
    return proposed, donors, receivers, 'REQUESTED'


def original_tactics(row, budget, guarded):
    """DR-1 order transforms, with the input budget supplied by RR-2B."""
    grp = np.array([0, 1, 1, 2, 3])
    w = dr.cap(dr.erc(row['core_cov'], budget), grp)
    w = dr.cap(w * (1. + .4375 * np.sign(row['trend'])), grp)
    delta = min(.05, w[1], max(0., .30 - w[3]))
    w[1] -= delta
    w[3] += delta
    selected = row['rv'].copy()
    selected[4] &= not guarded
    funding = w[~selected].sum()
    if selected.any() and funding > 0.:
        add = selected * np.minimum(.10, funding) / selected.sum()
        for group in np.unique(grp[selected]):
            use = grp == group
            add[use] *= min(1., max(0., dr.ROUTE_CAPS[group] - w[use].sum()) / add[use].sum())
        w[~selected] *= 1. - add.sum() / funding
        w += add
    w[4] *= .5 if guarded else 1.
    return np.r_[w, max(0., 1. - w.sum())]


def reconcile(row, proposed, anchor, guarded, cap):
    goal = row['euler'] + proposed - anchor
    c = row['cov'] / row['sigma']**2
    start = original_tactics(row, proposed, guarded)
    if goal[0] > max(cap, row['euler'][0]) + 1e-12:
        return row['target'], start, goal, 'EFFECTIVE_EQUITY_CAP', 0

    def equality(w):
        component = w * (c @ w)
        return np.r_[w.sum() - 1., component.sum() - 1.,
                     (component[:5] - goal * component[:5].sum())[:4]]

    def jacobian(w):
        q = c @ w
        component = np.diag(q) + w[:, None] * c
        return np.vstack((np.ones(6), 2. * q, (component[:5] - goal[:, None] * component[:5].sum(axis=0))[:4]))

    upper = [.65, .65, .65, .30, .15 if guarded else .30, 1.]
    constraints = [{'type': 'eq', 'fun': equality, 'jac': jacobian},
                   {'type': 'ineq', 'fun': lambda w: .65 - w[1] - w[2],
                    'jac': lambda w: np.array([0., -1., -1., 0., 0., 0.])}]
    def feasible(w):
        return (w.min() >= 0. and np.max(w - upper) <= 1e-9 and w[1:3].sum() <= .65 + 1e-9
                and abs(w.sum() - 1.) <= 1e-10 and abs(np.sqrt(w @ c @ w) - 1.) * row['sigma'] <= 1e-5
                and np.max(abs(euler(w,c) - goal)) <= 1e-6 and w[:-1].sum() <= 1. + 1e-10)

    trials = 0
    for initial in (start, row['target']):
        result = minimize(lambda w: .5 * np.sum((w - start)**2), initial, jac=lambda w: w - start,
                          method='SLSQP', bounds=list(zip(np.zeros(6), upper)), constraints=constraints,
                          options={'maxiter': 45, 'ftol': 1e-12})
        trials += result.nit
        if feasible(result.x):
            return result.x, start, goal, 'EXECUTABLE', trials
    return row['target'], start, goal, 'SOLVE_FALLBACK', trials


def construct(spec, m, parent, guard, f, variants, static=None):
    anchor = np.array(spec['strategic_budget'])
    cap = spec['budget_caps']['equity']
    books, audits = {}, []
    for name, variant in variants.items():
        book = {}
        for t, row in f.items():
            if static is None:
                signal = variant['signal']
                signal = f"COND{variant['days']}" if signal == 'COND' else signal
                proposed, donors, receivers, status = allocate(row['scores'][signal], anchor, variant['scope'], variant['cut'], cap)
            else:
                proposed = static[name][t]
                donors, receivers = proposed < anchor - 1e-10, proposed > anchor + 1e-10
                status = 'REQUESTED' if donors.any() else 'NO_SIGNAL'
            w = start = row['target']
            goal = row['euler']
            iterations = 0
            if status == 'REQUESTED':
                w, start, goal, status, iterations = reconcile(row, proposed, anchor, guard[t], cap)
            realized = euler(w, row['cov'])
            actual = np.sqrt(w @ row['cov'] @ w)
            execution = w[:5].copy()
            execution[4] *= 2. if guard[t] else 1.
            book[t] = dr.x1.expand(execution, [.5,.5]) if status == 'EXECUTABLE' else parent[t].copy()
            active = proposed if status == 'EXECUTABLE' else anchor
            audit = dict(route=name, date=m.dates[t], next_open=m.dates[t+1] if t+1<len(m.dates) else '', status=status, iterations=iterations,
                         guarded=bool(guard[t]), sigma_A=row['sigma'], sigma_C=actual, residual_vol_bp=(actual-row['sigma'])*1e4,
                         max_euler_error_bp=np.max(abs(realized-goal))*1e4,
                         next_target_max_delta=np.max(abs(w-row['target'])), turnover_target=np.sum(abs(w-row['target'])))
            for i, asset in enumerate(SLEEVES):
                values = {'w_A':row['target'][i], 'w_before_match':start[i], 'w_C':w[i]}
                if i < 5:
                    values.update(anchor=anchor[i], proposed=proposed[i], applied=active[i],
                                  euler_A=row['euler'][i], euler_goal=goal[i], euler_C=realized[i],
                                  donor=donors[i], receiver=receivers[i])
                audit.update({f'{label}_{asset}':v for label,v in values.items()})
            audits.append(audit)
        books[name] = book
    return books, pd.DataFrame(audits)


def budget_controls(spec, m, audit, times):
    columns = ['applied_'+k for k in SLEEVES[:-1]]
    anchor = np.array(spec['strategic_budget'])
    plans = {}
    for key in MAIN:
        obs = audit.loc[audit.route.eq(key) & audit.next_open.ne(''), ['date', *columns]]
        avg = obs[columns].mean().to_numpy()
        plans[f'S-{key}'] = {t:avg for t in times}
        annual = {}
        for t in times:
            previous = obs.loc[obs.date.str[:4] < m.dates[t][:4], columns]
            annual[t] = previous.mean().to_numpy() if len(previous) >= 12 else anchor
        plans[f'WF-{key}'] = annual
    return plans


def run_route(m, key, book, guard, bps, modes=dr.MODES):
    f, o, packets, residual = dr.x1.replay(m, key, book, guard, bps)
    result = {(key,bps,'regular'): (f,o,residual)}
    for mode in modes[1:]:
        f, o, _, residual = dr.x1.replay(m, key, book, guard, bps, mode, packets)
        result[key,bps,mode] = f,o,residual
    return result


def restore_archived_account(m, table):
    """Recover open/close PnL from DR-4 closing holdings on the same price panel."""
    f=table.reset_index(drop=True).copy()
    c=m.closes[m.start:]
    o=m.opens[m.start:]
    before=m.closes[m.start-1:-1]
    units=f[COLS[:-1]].to_numpy()*f.nav.to_numpy()[:,None]/c
    old=np.vstack((np.zeros((1,6)),units[:-1]))
    pnl=old*(o-before)+units*(c-o)
    cash=f.nav.to_numpy()*f.w_BIL.to_numpy()
    prior_cash=np.r_[100_000.,cash[:-1]]
    carry=prior_cash*(m.bill_open[m.start:]/m.bill_close[m.start-1:-1]-1.)
    inner=cash*(1.-m.bill_open[m.start:]/m.bill_close[m.start:])
    for a,amount in zip(dr.ASSETS[:-1],pnl.T,strict=True):f['pnl_'+a]=amount
    f['cash']=cash
    f['reserve_pnl']=carry+inner
    f['t']=np.arange(m.start,len(m.dates))
    before_nav=np.r_[100_000.,f.nav.to_numpy()[:-1]]
    residual=np.max(abs(f.nav.to_numpy()-before_nav-pnl.sum(axis=1)-carry-inner+f.cost.to_numpy()))
    assert residual<1e-7, residual
    return f,float(residual)


def fit_exposures(m, time, wrap, outcomes):
    parent, candidate, spy = (outcomes[k,10,'regular'][0] for k in ('A','C-COND','SPY'))
    c = candidate[COLS].to_numpy()
    b = parent[COLS].to_numpy()
    search = np.linspace(0.,1.,1001)
    raw = np.c_[m.returns,m.cash_returns][m.start:]
    reference = metrics.returns(spy)
    observed = metrics.returns(candidate)
    fit, books = [], {}
    for method in ('all','past'):
        dates = ['full'] if method == 'all' else sorted({m.dates[t][:4] for t in time})
        values = {label:{} for label in EXPOSURES}
        for year in dates:
            take = np.ones(len(b),dtype=bool) if method == 'all' else parent.date.str[:4].lt(year).to_numpy()
            if take.sum() < 252:
                continue
            gross = b[take,:-1].mean(axis=0)
            composition = gross / gross.sum()
            max_scale = min(1., np.min(dr.ROUTE_CAPS/np.bincount(dr.GROUPS,weights=composition,minlength=4)))
            y = moment(observed[take], c[take], reference[take], raw[take,-1])
            r = raw[take,:-1] @ composition
            rf = raw[take,-1]
            e = r-rf
            sv, sf, cross = np.var(e,ddof=1), np.var(rf,ddof=1), np.cov(e,rf,ddof=1)[0,1]
            s = search * max_scale
            benchmark_excess=reference[take]-rf
            curves = dict(STOCK=s*composition[dr.EQ].sum(), CASH=1.-s,
                BETA=np.cov(e,benchmark_excess,ddof=1)[0,1]*s/np.var(benchmark_excess,ddof=1),
                VOL=np.sqrt(252.*(sv*s*s+2.*cross*s+sf)))
            for label in EXPOSURES:
                pos = np.argmin(abs(curves[label]-y[label]))
                values[label][year] = composition*s[pos]
                fit.append(dict(method=method, year=year, exposure=label, target=y[label], proxy=curves[label][pos],
                                fit_residual=curves[label][pos]-y[label], scale=s[pos], max_scale=max_scale))
        for label in EXPOSURES:
            if method == 'all':
                def actual(x):
                    flat = {t:composition*x for t in time}
                    f = dr.x1.replay(m,label,flat,wrap,10)[0]
                    return moment(metrics.returns(f), f[COLS].to_numpy(), reference, raw[:,-1])[label]
                value = dr4.bisect(actual, y[label], 0., max_scale, label != 'CASH')
                values[label]['full'] = composition*value
                fit.append(dict(method='all_executed',year='full',exposure=label,target=y[label],proxy=actual(value),
                                fit_residual=actual(value)-y[label],scale=value,max_scale=max_scale))
            name = 'WF-'+label if method == 'past' else label+'-MATCH'
            books[name] = {t:values[label].get(m.dates[t][:4] if method == 'past' else 'full',
                                                outcomes['_parent'][t]) for t in time}
    return books, pd.DataFrame(fit)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, default=OUT)
    args = ap.parse_args()
    out = args.out
    spec = json.loads((out/'protocol.json').read_text('utf-8'))
    m, base, guard = dr.x2.load_frozen()
    books, g, _ = dr.make_books(m,base,guard)
    parent = books['RB40']
    f = features(m, {t:w * [1,1,1,1,.5 if guard[t] else 1,1] for t,w in parent.items()})
    assert len(parent) == 223 and len(m.dates)-m.start == 4654
    for t, row in f.items():
        np.testing.assert_allclose(original_tactics(row, np.array(spec['strategic_budget']), guard[t]),
                                   row['target'], atol=2e-12, rtol=0.)
    frozen = json.loads((dr.REPORT/'manifest.sha256.json').read_text('utf8'))
    for item in ('daily_nav_all.csv.gz','strategy_comparison.csv'):
        assert sha(dr.REPORT/item) == frozen['files'][item]
    for file,digest in frozen['sources'].items():
        assert sha(dr.ROOT/file) == digest, file
    prior = pd.read_csv(dr.REPORT/'daily_nav_all.csv.gz').query('route in ["A0","RB40","SPY"]')
    bank = {}
    residual = 0.
    for (key,bps,mode), p in prior.groupby(['route','bps','mode']):
        if mode == 'regular':
            bank.update(run_route(m,key,books[key],g[key],bps))
    for key, p in prior.groupby(['route','bps','mode']):
        actual = bank[key][0]
        assert p.date.tolist() == actual.date.tolist()
        residual = max(residual, np.max(abs(p.nav.to_numpy()-actual.nav.to_numpy())))
    assert residual < 2e-7 and len(bank) == 27
    for (key,bps,mode) in list(bank):
        if key == 'RB40':
            bank['A',bps,mode] = bank.pop((key,bps,mode))
    bdata = pd.read_csv(out/'frozen_def_cond.csv.gz',float_precision='round_trip')
    assert sha(out/'frozen_def_cond.csv.gz') == json.loads((out/'input_receipt.json').read_text('utf8'))['frozen_def_cond_sha256']
    for (bps,mode), table in bdata.groupby(['bps','mode']):
        assert table.date.tolist() == bank['A',bps,mode][0].date.tolist()
        archive,error=restore_archived_account(m,table)
        bank['B',bps,mode] = archive, None, error
    js(out/'baseline_reproduction.json', dict(paths=27, maximum_nav_error_usd=residual, dates=4654, months=223,
                                            archive_B_paths=9, exact_original_tactics_223=True))
    print('A0, A, SPY anchor paths verified and B loaded', flush=True)
    new, audit = construct(spec,m,parent,guard,f,spec['candidates'])
    plans = budget_controls(spec,m,audit,parent)
    static, extra = construct(spec,m,parent,guard,f,plans,plans)
    csv(out/'monthly_budget_targets.csv', pd.concat([audit,extra],ignore_index=True))
    prefix = []
    for label in ('2009-03-12','2018-02-06','2022-06-14','2025-04-09'):
        end = m.dates.index(label)+1
        p = {t:row for t,row in parent.items() if t+1 < end}
        q = g['RB40'][:end]
        subset = replace(m,dates=m.dates[:end],returns=m.returns[:end],closes=m.closes[:end],
                         opens=m.opens[:end],cash_returns=m.cash_returns[:end],log_index=m.log_index[:end],
                         bill_close=m.bill_close[:end],bill_open=m.bill_open[:end],month_ends=tuple(p))
        pre = {t:row for t,row in p.items()}
        for t,w in pre.items():
            w = w.copy()
            w[4] *= .5 if q[t] else 1.
            pre[t] = w
        prior_f = features(subset,pre)
        pre_books, _ = construct(spec,subset,p,q,prior_f,spec['candidates'])
        for key, b in pre_books.items():
            for t,w in b.items():
                np.testing.assert_allclose(new[key][t],w,rtol=0.,atol=2e-11)
            prefix.append(dict(route=key,prefix_close=label,months=len(b),pass_test=True))
    csv(out/'prefix_checks.csv',prefix)
    print('Frozen M3 variants and risk matching solved',flush=True)
    for key, book in {**new,**static,**{k:books[k] for k in ('RB50','RB55','RB60','CAP55','CAP60')}}.items():
        for bps in dr.COSTS:
            bank.update(run_route(m,key,book,guard,bps))
        print('Replayed',key,flush=True)
    bank['_parent'] = parent
    exposure_books, fits = fit_exposures(m,parent,np.zeros_like(guard),bank)
    del bank['_parent']
    for key, book in exposure_books.items():
        for bps in dr.COSTS:
            bank.update(run_route(m,key,book,np.zeros_like(guard),bps))
    csv(out/'exposure_fit.csv', fits)
    from tools.market.all_weather_rr2b_analysis import analyze
    analyze(out,m,spec,f,audit,extra,bank)


if __name__ == '__main__':
    main()
