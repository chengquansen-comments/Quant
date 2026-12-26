"""Performance, risk and narrow-family diagnostics on common close paths."""
from datetime import date
import numpy as np
from . import z2_robustness as robust


def returns(nav):
    return nav[1:]/nav[:-1] - 1


def stats(days, nav, market, gross, rows=None):
    r = returns(nav)
    out = robust.engine.nav_stats(nav, days, gross)
    high = np.maximum.accumulate(nav)
    draw = 1 - nav/high
    trough = int(draw.argmax())
    back = np.flatnonzero(nav[trough+1:] >= high[trough])
    elapsed = np.arange(len(days))
    underwater = elapsed - np.maximum.accumulate(np.where(draw > 0, 0, elapsed))
    episodes = np.split(draw, np.flatnonzero(draw == 0)[1:])
    up = market > 0
    out.update(final_equity=float(nav[-1]/nav[0]*100000), avg_gross=float(np.mean(gross[:-1])),
        drawdown10_count=sum(int(x.max() >= .1) for x in episodes),
        sessions_below20=int((draw >= .20).sum()), longest_underwater=int(underwater.max()),
        recovery=days[trough+1+back[0]] if back.size else None,
        recovery_sessions=int(back[0]+1) if back.size else None,
        upside_capture=float(r[up].sum()/market[up].sum()) if up.any() else None)
    if rows:
        years = (date.fromisoformat(days[-1])-date.fromisoformat(days[0])).days/365.25
        out.update(annual_turnover=sum(a['turn'] for a in rows)/years,
            fee=sum(a['fee'] for a in rows), interest=sum(a['interest'] for a in rows),
            open_peak=max(a['open_gross'] for a in rows), peak_name=max(a['peak_name'] for a in rows),
            over170=sum(int(a['open_gross'] > 1.7+1e-10) for a in rows),
            close_over170=sum(int(a['gross'] > 1.7+1e-10) for a in rows),
            min_cushion=min(a['guard'] for a in rows),
            max_error=max(abs(a['error']) for a in rows),
            borrow_fraction=float(np.mean([a['cash'] < -1e-7 for a in rows])))
    return out


def matched(days, a, b, market, fee):
    # Attribution only. Scale down the higher mean exposure via a cash mix.
    mean = [float(np.mean(x['gross'][:-1])) for x in (a,b)]
    target = min(mean)
    result = []
    for item, exposure in zip((a,b), mean):
        fraction = target/exposure
        r = returns(item['nav'])
        drift = fraction*(1-fraction)*abs(r)*item['gross'][1:]
        nav = 100000*np.r_[1., np.cumprod(1 + fraction*r - fee*drift)]
        result.append(dict(fraction=fraction, **stats(days, nav, market, fraction*item['gross'])))
    return dict(target=target, leaders=result[0], other=result[1])


def intervals(gross):
    # An exposure episode includes entry and exit. Merge short flat spells.
    live = np.flatnonzero((gross[:-1] > 1e-10) | (gross[1:] > 1e-10))
    if not len(live):
        return []
    return [(int(x[0]), int(x[-1]+1)) for x in np.split(live, np.flatnonzero(np.diff(live)>21)+1)]


def audit(days, paths, full, family, neighbors, checks):
    costs = robust.COSTS
    matrix, periods, events, probabilities, folds = {}, {}, {}, {}, {}
    episodes = intervals(paths['main']['leaders']['gross'] + paths['stress']['leaders']['gross'])
    for c in costs:
        runs = paths[c]
        nav, base = (runs[k]['nav'] for k in ('leaders','v7'))
        matrix[c] = np.column_stack([returns(runs[k]['nav']) for k in family])
        probabilities[c] = robust.dsr(matrix[c], family.index('leaders'), len(family))
        periods[c] = {f'{n}-{end}':robust.windows(days, nav, base, n, end=='tail')
                      for n in (126,252) for end in ('head','tail')}
        rel = np.diff(np.log(nav/runs['sector']['nav']))
        pieces = {days[i+1]+'_'+days[j]: float(rel[i:j].sum()) for i,j in episodes}
        events[c] = dict(robust.concentration(pieces), episodes=pieces,
                         residual=float(rel.sum()-sum(pieces.values())))
        # Chronological fixed-rule test. No refitting to the training interval.
        folds[c] = []
        for year in ('2024','2025','2026'):
            loc = [i for i,d in enumerate(days) if d.startswith(year)]
            i, j = loc[0]-1, loc[-1]+1
            def score(v):
                return robust.engine.nav_stats(v[i:j],days[i:j])['calmar']
            folds[c].append(dict(history_end=days[i], start=days[i+1], end=days[j-1],
                                rule='leaders', candidate=score(nav), v7=score(base)))
    pbo = {str(n):robust.audit.pbo(matrix,n,family) for n in (6,8)}
    for result in pbo.values():
        result['ties_at_median'] = sum(row['rank_fraction']==.5 for row in result['splits'])
    def improves(k):
        return all(full[c][k]['calmar'] > full[c]['v7']['calmar'] for c in costs)
    hits = {k:improves(k) for k in neighbors}
    def match(c):
        comp = checks[c]['matched_v7']
        return comp['leaders']['calmar'] > comp['other']['calmar']
    def walk(c):
        i = next(j for j,d in enumerate(days) if d.startswith('2024'))-1
        def calc(k):
            return robust.engine.nav_stats(paths[c][k]['nav'][i:], days[i:])['calmar']
        return calc('leaders') > calc('v7')
    gates = robust.decide(periods, probabilities, pbo['8']['pbo'], list(hits.values()),
        all(match(c) for c in costs), improves('delayed'), improves('leaders'),
        complete=True, walk_forward=all(walk(c) for c in costs),
        original_limits=all(full[c]['leaders']['over170']==0 and
                            full[c]['leaders']['min_cushion']>0 for c in costs))
    return dict(gates, version=robust.ID, family=family, windows=periods, dsr=probabilities,
                pbo=pbo, neighbors=hits, sector_diagnostic=events, fixed_rule_folds=folds,
                note='仅本轮新族。V7 连续持仓与恢复期无法确认独立事件，正式集中度和撤回验收缺证。选股相对同规则 SOXX 的在仓段仅作诊断。')
