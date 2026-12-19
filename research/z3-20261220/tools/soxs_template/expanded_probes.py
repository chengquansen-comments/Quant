"""Independent, fixed-rule expansion probes and hypothesis-level research feedback."""
import copy
import math

from .alpha_account import simulate
from .decade_study import START
from .outer_probes import features as old_features
from .outer_research import metric_view, reward

PRIMARY = {
    'rates_inflation': ('macro', '利率与通胀交互'),
    'credit_price': ('macro', '信用与价格确认'),
    'liquidity_trend': ('macro', '流动性与趋势交互'),
    'asymmetric_volatility': ('volatility', '方向不对称波动'),
    'path_efficiency_carry': ('carry', '路径效率与carry'),
    'shared_budget_experts': ('structure', '共享预算专家组合'),
}
MACRO = tuple(k for k, v in PRIMARY.items() if v[0] == 'macro')
ANCHORS = ('carry_rebalance', 'relative_strength', 'volatility_budget')
REQUIRED = {
    'rates_inflation': (('DGS2_change', 'DFII10_change'), ('T10YIE_change', 'T10Y2Y_change')),
    'credit_price': (('BAMLH0A0HYM2_change', 'BAA10Y_change'), ()),
    'liquidity_trend': (('WRESBAL_change', 'DTWEXBGS_change', 'RRPONTSYD_change'), ()),
}


def specifications():
    result = [dict(id=k, probe=k, component='joint', macro=k in MACRO, primary=True) for k in PRIMARY]
    for k in (*MACRO, 'path_efficiency_carry'):
        for c in ('a', 'b'):
            result.append(dict(id=k+'__'+c, probe=k, component=c,
                               macro=k in MACRO and (c == 'a' or k == 'rates_inflation'), primary=False))
    result.append(dict(id='symmetric_rms', probe='symmetric_rms', component='joint', macro=False, primary=False))
    result.extend(dict(id=k, probe=k, component='joint', macro=False, primary=False) for k in ANCHORS)
    return result


def price_features(days, prices):
    result = old_features(days, prices)
    closes = {r['session']: r['close'] for r in prices['SOXS']}
    qqq = {r['session']: r['close'] for r in prices['QQQ']}
    returns = []
    for i, day in enumerate(days):
        if i:
            returns.append(math.log(closes[day]/closes[days[i-1]]))
        if day not in result:
            continue
        r = returns[-20:]
        scale = sum(abs(x) for x in r)
        result[day].update(soxs_return20=sum(r), qqq_return20=math.log(qqq[day]/qqq[days[i-20]]),
                          efficiency20=abs(sum(r))/scale if scale else 0.,
                          adverse_vol20=math.sqrt(2*252*sum(max(x, 0.)**2 for x in r)/20),
                          rms_vol20=math.sqrt(252*sum(x*x for x in r)/20))
    return result


def capped_budget(vol):
    if not math.isfinite(vol) or vol < 0:
        raise ValueError('INVALID_EXPANSION_VOLATILITY')
    return min(.7, .5/vol) if vol else .7


def targets(spec, price, features):
    k, component = spec['probe'], spec['component']
    if spec not in specifications():
        raise ValueError('UNREGISTERED_EXPANSION_SPEC')
    result = {}
    for day, p in price.items():
        m = features.get(day, {})
        needed = REQUIRED.get(k, ((), ()))
        names = needed[0] if component == 'a' else needed[1] if component == 'b' else needed[0]+needed[1]
        missing = [n for n in names if m.get(n) is None]
        if missing:
            result[day] = dict(target=None, status='DATA_HOLD', missing=missing)
            continue
        if any(isinstance(m[n], bool) or not math.isfinite(m[n]) for n in names):
            raise ValueError('INVALID_EXPANSION_MACRO_VALUE')
        a = b = None
        if k == 'rates_inflation':
            if component != 'b': a = m['DGS2_change'] > 0 and m['DFII10_change'] > 0
            if component != 'a': b = m['T10YIE_change'] <= 0 and m['T10Y2Y_change'] < 0
        elif k == 'credit_price':
            if component != 'b': a = m['BAMLH0A0HYM2_change'] > 0 and m['BAA10Y_change'] > 0
            b = p['qqq_return20'] < 0 and p['relative20'] < 0
        elif k == 'liquidity_trend':
            if component != 'b':
                a = m['WRESBAL_change'] < 0 and (m['DTWEXBGS_change'] > 0 or m['RRPONTSYD_change'] > 0)
            b = p['qqq_return20'] < 0
        elif k == 'path_efficiency_carry':
            a, b = p['soxs_return20'] > 0, p['efficiency20'] > .3
        if k in (*MACRO, 'path_efficiency_carry'):
            risk = a if component == 'a' else b if component == 'b' else a and b
            target = .35 if risk else .7
        else:
            experts = (.7, .7 if p['relative20'] > 0 else 0., capped_budget(p['soxs_vol20']))
            if k == 'shared_budget_experts': target = sum(experts)/3
            elif k == 'asymmetric_volatility': target = capped_budget(p['adverse_vol20'])
            elif k == 'symmetric_rms': target = capped_budget(p['rms_vol20'])
            else: target = experts[ANCHORS.index(k)]
        result[day] = dict(target=target, status='KNOWN', condition_a=a, condition_b=b)
    return result


def replay(bars, ends, stream, dividends, cost, kind, execution_delay=0, margin=None):
    if type(execution_delay) is not int or execution_delay not in (0, 1):
        raise ValueError('INVALID_EXPANSION_EXECUTION_DELAY')
    weeks = set(ends); calendar = {b['date']: i for i, b in enumerate(bars)}
    state = dict(last_shares=None, last_order=0., queue=None, has_opened=False, last_day=None)
    trace, events = {}, []
    def apply(day, p, q, nav, unused_pending, unused_state):
        if not all(math.isfinite(x) for x in (p, q, nav)) or p <= 0 or q < 0 or nav <= 0:
            raise ValueError('INVALID_EXPANSION_ACCOUNT')
        if state['last_day'] is not None and day <= state['last_day']:
            raise ValueError('UNSORTED_EXPANSION_SESSIONS')
        if state['last_shares'] is not None:
            if not math.isclose(q-state['last_shares'], state['last_order'], rel_tol=1e-9, abs_tol=1e-8):
                raise ValueError('EXPANSION_FILL_NOT_RECONCILED')
            if q > 0: state['has_opened'] = True
        returned = decision = target = None
        if state['queue'] is not None:
            if calendar[day] >= state['queue']['due_index']:
                returned = {**state['queue']['intent'], 'submitted_date': day}
                state['queue'] = None
        elif day in weeks:
            target = stream[day]['target']
            if target is not None:
                if not math.isfinite(target) or not 0 <= target <= .7:
                    raise ValueError('INVALID_EXPANSION_TARGET')
                qty = target*nav/p-q
                if abs(qty) > max(1e-12, 4*math.ulp(q)):
                    reason = 'RESTORE' if qty > 0 and q == 0 and state['has_opened'] else 'REFILL' if qty > 0 else 'PROBE_COVER'
                    decision = dict(quantity=qty, reason=reason, signal_date=day, decision_date=day,
                                    signal_close=p, probe=kind, target_exposure=target)
                    if execution_delay:
                        state['queue'] = dict(due_index=calendar[day]+execution_delay, intent=decision)
                    else: returned = {**decision, 'submitted_date': day}
                    events.append(dict(date=day, event='PROBE_DECISION', quantity=qty, target=target, reason=reason))
            else:
                events.append(dict(date=day, event='DATA_HOLD', missing=stream[day]['missing']))
        trace[day] = dict(date=day, shares=q, nav=nav, target=target, decision=copy.deepcopy(decision),
                          submitted=copy.deepcopy(returned), queue=copy.deepcopy(state['queue']))
        state.update(last_day=day, last_shares=q, last_order=returned['quantity'] if returned else 0.)
        return returned
    account = simulate(bars, ends, parameters={'base_target': .625}, trend_risk=False, warmup_weeks=1,
                       trade_start=START, borrow=cost[0], extra_slippage=cost[1], dividends=dividends,
                       risk_control=apply, margin=margin)
    return account, events, trace


def initial_state():
    return dict(completed=[], observations=[], hypotheses={k:dict(value=0., weight=0., updates=0.,
        prior_clusters={'macro': 3, 'carry': 2, 'volatility': 2, 'structure': 0}[family],
        pilot_survived=False) for k, (family, _) in PRIMARY.items()})


def choose(state):
    pilots = [k for k in PRIMARY if 'pilot:'+k not in state['completed']]
    if pilots:
        return 'pilot:'+min(pilots, key=lambda k: (state['hypotheses'][k]['prior_clusters'], k)), dict(rule='COVERAGE_FIRST')
    scores = {k:h['value']+math.sqrt(2*math.log(1+len(state['completed']))/h['weight'])
              for k, h in state['hypotheses'].items() if h['pilot_survived'] and 'validation:'+k not in state['completed']}
    return ('validation:'+min(scores, key=lambda k: (-scores[k], k)) if scores else None,
            dict(rule='HYPOTHESIS_WEIGHTED_UCB', scores=scores))


def observe(trials, reference, stage, stress=None):
    window = 'development' if stage == 'pilot' else 'validation'
    return {lag:dict(valid=True, candidate=[metric_view(r[window]) for r in trial['runs']],
                     reference=[metric_view(r[window]) for r in reference],
                     execution_stress_survived=stress is None or all(metric_view(r['validation'])['survived'] for r in stress[lag]['runs']))
            for lag, trial in trials.items()}


def update(state, action, observation):
    stage, key = action.split(':')
    if key not in PRIMARY or stage not in ('pilot', 'validation'):
        raise ValueError('INVALID_EXPANSION_ACTION')
    if action in state['completed']: raise ValueError('DUPLICATE_EXPANSION_REWARD')
    if stage == 'validation' and not state['hypotheses'][key]['pilot_survived']:
        raise ValueError('EXPANSION_VALIDATION_REQUIRES_SURVIVING_PILOT')
    scores = {lag:reward(value) for lag, value in observation.items()}
    if not scores or any(x['total'] is None for x in scores.values()):
        raise ValueError('INVALID_EXPANSION_EXPERIMENT_NOT_ECONOMIC_FAILURE')
    worst = min(scores, key=lambda lag: (scores[lag]['total'], lag))
    result = copy.deepcopy(state); h = result['hypotheses'][key]; w = .25 if stage == 'pilot' else 1.
    h['value'] += (scores[worst]['total']-h['value'])*w/(h['weight']+w)
    h['weight'] += w; h['updates'] += 1
    if stage == 'pilot': h['pilot_survived'] = all(x['stage_survived'] for x in scores.values())
    feedback = dict(per_delay=scores, worst_delay=worst, total=scores[worst]['total'])
    result['completed'].append(action); result['observations'].append(dict(action=action, feedback=feedback))
    return result, feedback
