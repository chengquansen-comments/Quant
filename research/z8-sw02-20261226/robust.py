"""SW02 research audit. No strategy or I/O. Inputs are independently replayed paths."""
import sys
from itertools import combinations

import numpy as np

# The repository's legacy research imports use a deep module chain.
sys.setrecursionlimit(max(sys.getrecursionlimit(), 5000))
from tools.soxs_template import z2_robustness as g

EPS = 1e-10


def _all(xs):
    values = list(xs)
    if False in values:
        return False
    return True if values and None not in values else None


def _stats(nav, ds):
    return g.engine.nav_stats(nav, ds)


def _compare(y, b, ds):
    """Common-session Calmar, growth and terminal wealth, rebased at slice start."""
    a, ref = (_stats(v, ds) for v in (y, b))
    delta = None if None in (a['calmar'], ref['calmar']) else a['calmar'] - ref['calmar']
    rel = (1 + a['total']) / (1 + ref['total']) - 1
    return dict(calmar=a['calmar'], base_calmar=ref['calmar'], delta_calmar=delta,
                cagr_delta=a['cagr'] - ref['cagr'], relative=rel,
                improved=None if delta is None else bool(delta > EPS and rel > EPS))


def _walk(ds, keys, nav):
    plans, folds = {}, []
    for name, length in [('walk', 0), ('roll', 504)]:
        plan = {0: keys[0]}
        for start in range(631, len(ds)-1, 126):
            low = max(126, start-1-length) if length else 126
            stop = min(start+126, len(ds)-1)
            scores = {}
            for k in keys:
                scores[k] = [_stats(nav(c, k)[low:start], ds[low:start])['calmar']
                             for c in g.COSTS]
            use = {k: min(s) for k, s in scores.items() if None not in s}
            choice = max(use, key=use.get) if use else keys[0]
            plan[start] = choice
            folds.append(dict(scenario=name, train_start=ds[low], train_end=ds[start-1],
                              train_n=start-1-low, start=ds[start], end=ds[stop],
                              test_n=stop-start, key=choice, main=scores[choice][0],
                              stress=scores[choice][1], valid=len(use),
                              tied=sum(s == use.get(choice) for s in use.values())))
        plans[name] = plan
    return plans, folds


def _pbo(matrix, keys, blocks):
    """Use the common CSCV implementation. Check missing Calmars before ranking."""
    chunks = np.array_split(np.arange(len(matrix['main'])), blocks)
    ties = []
    missing = 0
    for folds in combinations(range(blocks), blocks//2):
        idx = np.concatenate([chunks[i] for i in folds])
        a = np.minimum(*(g.audit.batch_calmar(matrix[c][idx]) for c in g.COSTS))
        missing += int((~np.isfinite(a)).sum())
        ties.append(int((a == np.max(a)).sum()))
    valid = missing == 0
    audit = g.audit.pbo(matrix, blocks, keys) if valid else None
    splits = audit['splits'] if valid else []
    summary = dict(blocks=blocks, pbo=audit['pbo'] if valid else None,
                   folds=len(ties), missing=missing,
                   median_ties=sum(r['rank_fraction'] == .5 for r in splits) if valid else None,
                   train_ties=sum(n > 1 for n in ties) if valid else None)
    details = [dict(blocks=blocks, fold=i, train_tie_size=ties[i],
                    inside='|'.join(map(str, r['in_blocks'])), winner=r['winner'],
                    train=r['train'], test=r['test'], rank=r['rank_fraction'])
               for i, r in enumerate(splits)]
    return summary, details


def _matched(cost, y, b, ds):
    """Ex-post linear attribution. Never enlarge a sleeve or infer new execution."""
    gy, gb = (np.mean(v['gross'], axis=0) for v in (y, b))
    target = np.minimum(gy, gb)
    factors = [np.divide(target, gross, out=np.ones_like(gross), where=gross > 0)
               for gross in (gy, gb)]
    curves, rows = [], []
    for v, f in zip((y, b), factors):
        ret = np.asarray(v['legs']) @ f
        if np.any(ret <= -1):
            raise ValueError('Matched series insolvent')
        curves.append(np.r_[1., np.cumprod(1 + ret)])
    comparison = _compare(*curves, ds)
    for j in range(3):
        rows.append(dict(cost=cost, column=j, candidate_mean=gy[j], baseline_mean=gb[j],
                         matched_mean=target[j], candidate_scale=factors[0][j],
                         baseline_scale=factors[1][j], **comparison))
    return rows, comparison['improved']


def analyze(ds, paths, keys, neighbors, groups, schedules_only=False):
    """Return replay schedules only, or CSV-ready tables for the first challenger.

    A key in paths is (cost, version, scenario). Date indices bound returns as
    [start, end). gross and legs are simultaneous three-column arrays of weights
    and net simple-return contributions. Column order is preserved throughout.
    """
    base, k = keys[:2]
    assert len(ds) == 1301 and all(x < y for x, y in zip(ds, ds[1:]))
    assert len(set(keys)) == len(keys)
    assert len(set(neighbors)) == len(neighbors) and set(neighbors) <= set(keys[2:])

    def path(c, key, tag='normal'):
        return paths[c, key, tag]

    def nav(c, key, tag='normal'):
        return np.asarray(path(c, key, tag)['nav'], dtype=float)

    plans, folds = _walk(ds, keys, nav)
    if schedules_only:
        return plans
    assert groups[0][0] == 0 and groups[-1][1] == len(ds)-1
    assert all(i < j for i, j in groups)
    assert all(a[1] == b[0] for a, b in zip(groups, groups[1:]))
    tables = {'rb_folds': folds}

    def add(name, row):
        tables.setdefault('rb_'+name, []).append(row)

    M = {}
    perf = {}
    for c in g.COSTS:
        returns = []
        for key in keys:
            z = path(c, key)
            v = nav(c, key)
            assert v.shape == (len(ds),) and np.isfinite(v).all() and min(v) > 0
            cal = np.asarray(z['cal'])
            assert cal.ndim == 1 and min(cal) > 0 and np.isfinite(cal).all()
            ret = np.diff(v) / v[:-1]
            returns.append(ret)
            for field in ('legs', 'gross'):
                arr = np.asarray(z[field])
                assert arr.shape == (len(ret), 3) and np.isfinite(arr).all()
            assert np.min(z['gross']) >= -EPS
            np.testing.assert_allclose(np.sum(z['legs'], axis=1), ret, atol=1e-8, rtol=1e-8)
            dd = float(np.max(1-cal/np.maximum.accumulate(cal)))
            perf[c, key] = dict(calendar_dd=dd, **_stats(v, ds))
            add('family', dict(cost=c, key=key, **perf[c, key]))
        M[c] = np.column_stack(returns)
    pbo = []
    for n in (8, 6):
        summary, details = _pbo(M, keys, n)
        add('pbo', summary)
        pbo.append(summary['pbo'])
        for row in details:
            add('splits', row)
    # Report the worst of the two frozen block choices, as in J30.
    pbo_max = max(pbo) if None not in pbo else None
    probabilities = {}
    for c in g.COSTS:
        for key in keys:
            for trials in (len(keys), 2808+len(keys)):
                dsr = g.dsr(M[c], keys.index(key), trials)
                if key == k and trials == len(keys):
                    probabilities[c] = dsr
                add('dsr', dict(cost=c, key=key, trials=trials,
                                **(dsr or dict(iid=None, adjusted=None, effective_n=None, threshold=None))))

    near = []
    for neighbor in neighbors:
        deltas = {}
        for c in g.COSTS:
            m, b = perf[c, neighbor]['calmar'], perf[c, base]['calmar']
            deltas[c] = None if None in (m, b) else m-b
        passed = None if None in deltas.values() else bool(min(deltas.values()) > EPS)
        near.append(passed)
        add('neighbors', dict(key=neighbor, main_delta=deltas['main'],
                              stress_delta=deltas['stress'], joint=passed))
    windows, ev, omitted = {}, {}, {}
    full, late, wf, matched, large = [], [], [], [], []
    for c in g.COSTS:
        y, b = nav(c, k), nav(c, base)
        comp = _compare(y, b, ds)
        gain = comp['cagr_delta']
        saved = perf[c, base]['calendar_dd'] - perf[c, k]['calendar_dd']
        large.append((gain >= .20 and saved >= 0, gain >= 0 and saved >= .05))
        full.append(None if comp['delta_calmar'] is None else comp['delta_calmar'] > EPS)
        add('compare', dict(cost=c, scenario='normal', start=ds[0], end=ds[-1], **comp))
        delayed = _compare(nav(c, k, 'delay'), nav(c, base, 'delay'), ds)
        late.append(delayed['improved'])
        add('compare', dict(cost=c, scenario='delay', start=ds[0], end=ds[-1], **delayed))
        rows, ok = _matched(c, path(c, k), path(c, base), ds)
        matched.append(ok)
        for row in rows:
            add('matched', row)
        for tag in ('walk', 'roll'):
            v = nav(c, k, tag)
            np.testing.assert_allclose(v[:632]/v[0], b[:632]/b[0], atol=1e-8, rtol=1e-8)
            outside = _compare(v[631:], b[631:], ds[631:])
            wf.append(outside['improved'])
            add('compare', dict(cost=c, scenario=tag, start=ds[631], end=ds[-1], **outside))

        windows[c] = {}
        for width in (126, 252):
            for side in ('head', 'tail'):
                w = g.windows(ds, y, b, width, side == 'tail')
                windows[c][f'{width}-{side}'] = w
                add('windows', dict(cost=c, width=width, side=side, wins=w['wins'],
                                    count=w['count'], fraction=w['wins']/w['count'],
                                    joint=sum(row['joint'] for row in w['rows']),
                                    remainder=w['remainder'], status=w['status']))
                for row in w['rows']:
                    add('periods', dict(cost=c, width=width, side=side, **row))

        d = np.log(y/y[0])-np.log(b/b[0])
        ev[c] = {ds[l]: float(d[h]-d[l]) for l, h in groups}
        summary = g.concentration(ev[c])
        residual = float(d[-1]-sum(ev[c].values()))
        assert abs(residual) < EPS
        add('concentration', dict(cost=c, **summary, residual=residual))
        omitted[c] = {}
        for i, (l, h) in enumerate(groups):
            effect = ev[c][ds[l]]
            trial = _compare(nav(c, k, 'omit'+str(i)), b, ds)
            omitted[c][ds[l]] = trial['improved']
            add('events', dict(cost=c, group=i, start=ds[l], end=ds[h], log_effect=effect,
                               positive_share=max(0., effect)/summary['positive_sum']
                               if summary['positive_sum'] else None,
                               best=ds[l] == summary['best'], **trial))

    if any(row['valid'] < len(keys) for row in folds):
        wf.append(None)
    for scope, complete in (('local', True), ('historical', False)):
        result = g.decide(windows, probabilities, pbo_max,
                          near if None not in near else [], _all(matched), _all(late), _all(full),
                          complete=complete, independent_events=ev, omissions=omitted,
                          walk_forward=_all(wf), forward=None,
                          original_limits=any(all(v) for v in zip(*large)))
        if scope == 'historical' and result['gates']['matched'] == g.PASS:
            # Scaling realized contributions is an attribution, not an executable replay.
            result['gates']['matched'] = g.UNKNOWN
        for name, status in result['gates'].items():
            add('gates', dict(scope=scope, key=k, gate=name, status=status))
        add('gates', dict(scope=scope, key=k, gate='overall', status=g.verdict(result['gates'])))
    return {name: [{k: v.item() if isinstance(v, np.generic) else v for k, v in r.items()}
                   for r in rows] for name, rows in tables.items() if rows}

