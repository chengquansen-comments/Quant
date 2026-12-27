"""One-date lower bounds for unmet core target increases on existing SW paths.

All masses are fractions of each path's beginning equity. This is a diagnostic
of permissible targets, not a replay, cash forecast or bound on actual fills.
The earlier inventory, reference demand, raw dyn25 target and prior grant stay
fixed on each date. H=0 is relaxed to zero gap, even if infeasible. For H>0
we assume unchanged 351 (no fresh request while capital remains committed),
304 reset and run-off limits. Gross additions and risk caps can only tighten
the upper bound on the permitted multiplier.

R   keep today's total reserve.
OG  release all passive reserve, retain max(old position, current target).
O   allow cancellation of all new commitments; old holdings cannot be reused.
G   assume old holdings absent before this date; keep the same current target.
O and G are separate counterfactuals. Neither is a realized capital release.
"""
import numpy as np

BASE = 'Z8.J01-vote-style25@0.1.0'
RETURN = 'Z8.SW02-return@0.1.0'
EPS = 1e-10
TOL = 1e-8
SLEEVES = (('crypto', slice(0, 4), 12), ('V7', slice(4, 7), 11))


def _ratio(x, y):
    return float(x / y) if y > EPS else None


def _lower(raw, reserve, upper, target, demand):
    # Relax every uncommitted day to perfect coverage. An actual reserve
    # reduction need not generate an immediate 351 request or grant.
    possible = raw * ((1 - reserve) * upper)[:, None]
    lower = np.minimum(demand, np.maximum(0., target - possible))
    lower[reserve <= EPS] = 0.
    return lower


def _demand(raw, returned, leg, sl):
    direct = returned['target'][:, sl]
    target = abs(direct)
    sign = np.sign(direct)
    start = (returned['start'][:, sl] if leg == 'crypto' else
             np.vstack((direct[:1], direct[:-1])))
    demand = (target - (sign * start).clip(min=0)).clip(min=0)
    gross = abs(raw[:, sl]).sum(1)
    rise = np.diff(gross, prepend=gross[:1]) > EPS
    mask = rise & (demand.sum(1) > EPS)
    return target, sign, demand, mask


def _gaps(raw, path, leg, sl, mcol, target, sign, demand):
    book = path['book']
    R, O, G = book[:, 0], book[:, 3], book[:, 4]
    OG = np.maximum(O, G)
    assert np.isfinite(book[:, [0, 1, 2, 3, 4, 11, 12]]).all()
    assert np.all((O >= -EPS) & (G >= -EPS) & (R >= OG - EPS) & (R < 1.))
    assert np.all(book[R > EPS, 1:3] <= EPS), '351 request with a positive reserve'
    actual = path['target'][:, sl]
    np.testing.assert_allclose(actual, raw[:, sl] * ((1-R) * book[:, mcol])[:, None],
                               atol=EPS, rtol=0.)
    observed = np.minimum(demand, (target - (sign*actual).clip(min=0)).clip(min=0))
    # A zero-size leg has no retained grant, even if a nominal rate was stored.
    base_gross = abs(raw[:, sl]).sum(1) * (1-R)
    prior = np.r_[0., np.where(base_gross > EPS, book[:, mcol]-1., 0.)[:-1]]
    upper = 1. + (prior-.10).clip(min=0)
    assert np.all(book[R > EPS, mcol] <= upper[R > EPS]+EPS), leg
    bounds = {}
    for key, H in [('R', R), ('OG', OG), ('O', O), ('G', G)]:
        floor = _lower(abs(raw[:, sl]), H, upper, target, demand)
        assert np.all(floor <= observed + EPS), (key, leg, 'unmet target bound')
        bounds[key] = floor.sum(1)
    assert np.all(bounds['R'] <= observed.sum(1)+EPS)
    assert np.all(bounds['OG'] <= bounds['R']+EPS)
    assert np.all(np.maximum(bounds['O'], bounds['G']) <= bounds['OG']+EPS)
    return observed.sum(1), bounds, upper


def _aggregate(names, mask, mass, ref, actual, bounds, old):
    den = float(mass[mask].sum())
    row = dict(**names, n=int(mask.sum()), demand=den,
               old_zero_n=int((mask & (old <= EPS)).sum()),
               J01_gap=_ratio(ref[mask].sum(), den),
               actual_gap=_ratio(actual[mask].sum(), den),
               actual_positive=int((mask & (actual > TOL)).sum()),
               actual_worse_J01=int((mask & (actual > ref+TOL)).sum()))
    for code, floor in bounds.items():
        row['floor_'+code] = _ratio(floor[mask].sum(), den)
        row['positive_'+code] = int((mask & (floor > TOL)).sum())
        row['worse_J01_'+code] = int((mask & (floor > ref+TOL)).sum())
    return row


def analyze(aux, data, keys):
    """Using measure.getdata output, return flat bound_summary and bound_daily.

    The summary shows demand-weighted ratios. Each daily row instead shows
    (unnormalized) fractions of equity. Sample windows use decision dates and
    the existing measure.gap(..., slice='all') trigger and denominator. Blank
    ratios indicate no demand in that subset. Only normal and fixed are used.
    """
    ds = np.asarray(aux['dates'], dtype=str)[:-1]
    years = np.array([d[:4] for d in ds])
    periods = [('all', np.ones(len(ds), dtype=bool))]
    periods.extend((str(y), years == y) for y in np.unique(years))
    summary, daily = [], []
    keys = list(dict.fromkeys(keys))
    for cost in ('main', 'stress'):
        for scenario in ('normal', 'fixed'):
            available = [k for k in keys if (cost, k, scenario) in data]
            if not available:
                continue
            returned = data[cost, RETURN, scenario]
            original = data[cost, BASE, scenario]
            raw = np.asarray(aux[cost])[:-1]
            assert raw.shape == returned['target'].shape == (len(ds), 7)
            for leg, sl, mcol in SLEEVES:
                target, sign, d, trigger = _demand(raw, returned, leg, sl)
                mass = d.sum(1)
                ref = np.minimum(d, (target - (sign * original['target'][:, sl]).clip(min=0))
                                 .clip(min=0)).sum(1)
                for k in available:
                    path = data[cost, k, scenario]
                    meta = dict(cost=cost, key=k, scenario=scenario, leg=leg)
                    actual, bounds, upper = _gaps(raw, path, leg, sl, mcol, target, sign, d)
                    b = path['book']
                    for t in np.flatnonzero(trigger):
                        daily.append(dict(**meta, day=str(ds[t]), demand=float(mass[t]),
                            reserve=float(b[t, 0]), old=float(b[t, 3]), goal=float(b[t, 4]),
                            positive_reserve_multiplier_ceiling=float(upper[t]), J01_gap=float(ref[t]),
                            actual_gap=float(actual[t]),
                            **{'floor_'+name:float(v[t]) for name, v in bounds.items()}))
                    for window, dates in periods:
                        for cohort, old_mask in [('all', True), ('old_zero', b[:, 3] <= EPS),
                                                 ('old_positive', b[:, 3] > EPS)]:
                            mask = trigger & dates & old_mask
                            summary.append(_aggregate(dict(**meta, window=window, cohort=cohort),
                                                      mask, mass, ref, actual, bounds, b[:, 3]))
    return dict(bound_summary=summary, bound_daily=daily)

