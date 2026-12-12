"""AW-RR-LOOP-002. Pre-trade event support from the frozen S95-RB40 parent."""

import json

import numpy as np
import pandas as pd

from tools.market import all_weather_awdr as dr
from tools.market.all_weather_stage1r import js, sha
from tools.market.all_weather_v21 import pipe_a


FROZEN = '738e4eb816ed9fbdadbc63bad28aec06f887a2e2'
MANIFEST_SHA = '1f8790dd9c3d34a75de8d98177c97077cdbab9a8f54f403a12009561abc8b5db'
GROUP = 'reports/research/all-weather-return-risk-allocation'
PARENT = dr.ROOT / GROUP / 'rr-2c'
OUT = dr.ROOT / GROUP / 'codex-loops/002'
THRESHOLDS = (.08, .10, .12)
FULL = ('SPY', 'TLT', 'IEF', 'GLD', 'DBC', 'QQQ', 'BIL')
NUMERIC_TOL = 1e-12


def verified(relative):
    manifest = PARENT / 'manifest.sha256.json'
    assert sha(manifest) == MANIFEST_SHA
    expected = json.loads(manifest.read_text('utf8'))['files'][relative]
    path = PARENT / relative
    assert sha(path) == expected, path
    return path


def full(weights):
    return np.r_[weights, 1. - weights.sum()]


def forced_weights(held, opening_dbc, guard_now, guard_prev, *, month_end=False):
    """Apply the frozen DBC guard transition to six risk legs at signal close."""
    after = np.asarray(held, dtype=float).copy()
    reapply_protection = month_end and guard_now
    if not reapply_protection and (guard_now == guard_prev or opening_dbc <= 0.):
        return after
    if guard_now:
        after[4] = min(after[4], .5 * opening_dbc)
    else:
        after[4] += max(0., min(opening_dbc-after[4], .30-after[4], 1.-after.sum()))
    return after


def classify(held_after_forced, target, covariance, equity_limit, threshold=.10):
    """Use the actual split of SPY/QQQ to check the combined equity budget."""
    held = full(np.asarray(held_after_forced))
    desired = full(np.asarray(target))
    contribution = held * (covariance @ held)
    held_vol = np.sqrt(contribution.sum())
    target_vol = np.sqrt(desired @ covariance @ desired)
    held_share = (contribution[0]+contribution[5])/contribution[:-1].sum()
    caps = np.bincount(dr.GROUPS, weights=held[:-1], minlength=4)
    capital_ok = bool(held.min() >= -NUMERIC_TOL and np.all(caps <= dr.ROUTE_CAPS + NUMERIC_TOL))
    euler_ok = bool(held_share <= equity_limit + 2e-9)
    risk_ok = bool(held_vol <= target_vol + NUMERIC_TOL)
    amount = float(np.abs(held-desired).sum())
    eligible = capital_ok and euler_ok and risk_ok
    return dict(routine_notional=amount, held_vol=held_vol, target_vol=target_vol,
                held_equity_euler=held_share, equity_limit=equity_limit, capital_ok=capital_ok,
                euler_ok=euler_ok, risk_ok=risk_ok, eligible=eligible,
                skip=eligible and amount <= threshold+NUMERIC_TOL)


def load_inputs():
    """Load frozen total-return prices and pre-guard S95 targets in execution order."""
    frames = []
    for relative in ('fixed-scale/paths/S95-RB40-targets.csv','paths/RB40-targets.csv'):
        frames.append(pd.read_csv(verified(relative),float_precision='round_trip').set_index('date'))
    target, rb = frames
    assert target.index.equals(rb.index)
    m, _, guard = dr.x2.load_frozen()
    times = {day:t for t,day in enumerate(m.dates)}
    returns = np.c_[m.returns, m.cash_returns]
    book, covs, limits = {}, {}, {}
    for day, row in target.iterrows():
        t = times[day]
        cov = pipe_a.estimate(returns,t)*252.
        w = np.array([row.Equity/2.,row.TLT,row.IEF,row.GLD,row.DBC,row.Equity/2.])
        y = full(w)
        p = y * (cov @ y)
        assert abs(np.sqrt(p.sum()) - row.risk)<1e-11
        assert abs((p[0]+p[5])/p[:-1].sum()-row.computed_equity_share)<1e-11
        if guard[t]:
            w[4] *= 2.
        book[t] = w
        covs[t] = cov
        limits[t] = max(.55,float(rb.loc[day,'computed_equity_share']))
    return m,guard,book,covs,limits


def runs(frame, labels):
    result=[]
    labels=pd.Series(labels,index=frame.index)
    for _,q in frame.assign(side=labels).groupby(labels.ne(labels.shift()).cumsum(),sort=False):
        side=q.side.iloc[0]
        if side=='ineligible':
            continue
        result.append(dict(side=side,first=q.date.iloc[0],last=q.date.iloc[-1],
                           start_segment=q.year_segment.iloc[0],months=len(q)))
    return result


def diagnose():
    m,guard,book,covs,limits=load_inputs()
    filename='fixed-scale/paths/S95-RB40.csv.gz'
    path=verified(filename)
    held_cols=['w_'+a for a in FULL]
    data=pd.read_csv(path,usecols=['date','bps','mode',*held_cols],
                     float_precision='round_trip').query('bps==10 and mode=="regular"').set_index('date')
    assert data.index.tolist()==m.dates[m.start:]
    assert np.max(abs(data[held_cols].sum(axis=1)-1.))<1e-12
    result=[]
    for t,pre in book.items():
        if t<m.start:
            continue
        if t+1>=len(m.dates):
            continue
        day=m.dates[t]
        held=data.loc[day,held_cols[:-1]].to_numpy(dtype=float)
        projected=forced_weights(held,pre[4],guard[t],guard[t-1],month_end=True)
        desired=pre.copy()
        desired[4]*=.5 if guard[t] else 1.
        q=classify(projected,desired,covs[t],limits[t])
        period='早段' if day<='2015-12-31' else ('中段' if day<='2020-12-31' else '后段')
        result.append(dict(date=day,execution_date=m.dates[t+1],year_segment=period,
                guard=bool(guard[t]),guard_transition=bool(guard[t]!=guard[t-1]),
                forced_dbc_delta=projected[4]-held[4],**q,
                month_class='skip' if q['skip'] else 'execute',
                **{'after_forced_'+a:w for a,w in zip(FULL,full(projected),strict=True)},
                **{'target_'+a:w for a,w in zip(FULL,full(desired),strict=True)}))
    frame=pd.DataFrame(result)
    assert len(frame)==221 and frame.date.is_unique
    events=[]
    counts=[]
    for threshold in THRESHOLDS:
        below=frame.routine_notional<=threshold+NUMERIC_TOL
        for test,group in [('raw',np.where(below,'small','large')),
                ('constrained',np.where(frame.eligible,np.where(below,'small','large'),'ineligible')),
                ('executable',np.where(frame.eligible & below,'small','execute_other'))]:
            records=runs(frame,group)
            events.extend(dict(threshold=threshold,scope=test,**event) for event in records)
            for side in (('small','execute_other') if test=='executable' else ('small','large')):
                side_events=[q for q in records if q['side']==side]
                sides=[q['start_segment'] for q in side_events]
                counts.append(dict(threshold=threshold,scope=test,side=side,
                    months=sum(q['months'] for q in side_events),events=len(side_events),
                    segments=len(set(sides)),early=sides.count('早段'),mid=sides.count('中段'),late=sides.count('后段')))
    summary=pd.DataFrame(counts)
    main=summary.query('threshold==.10 and scope=="constrained"')
    assert len(main)==2
    passed=bool(((main.events>=6)&(main.segments>=2)).all())
    OUT.mkdir(parents=True,exist_ok=True)
    for label,df in [('monthly',frame),('events',pd.DataFrame(events)),('counts',summary)]:
        df.to_csv(OUT/f'support_{label}.csv',index=False,float_format='%.15g',lineterminator='\n')
    inputs = [filename, 'fixed-scale/paths/S95-RB40-targets.csv', 'paths/RB40-targets.csv']
    js(OUT/'support_gate.json',dict(candidate='S95-RB40-SKIP10@0.1.0',reference='S95-RB40@1.0.0',
       input_commit=FROZEN,input_manifest=MANIFEST_SHA,inputs={key:sha(PARENT/key) for key in inputs},
       clock='10bp parent regular close, next open',
       eligible_months=int(frame.eligible.sum()),sample_months=len(frame),skip_months=int(frame.skip.sum()),
       excluded=dict(first_entry=m.dates[m.start-1],last_no_next_open=m.dates[-1]),
       counts=main.to_dict(orient='records'),pass_gate=passed,
       rule='At 10%, both constraint-qualified sides require >=6 runs each, event starts in >=2 frozen segments. Ineligible months break constrained runs; segments do not split a continuing run. Raw counts are diagnostic.'))
    return passed


if __name__=='__main__':
    print('Supported:',diagnose())
