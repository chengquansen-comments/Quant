"""Close-informed capital multiples for the V3 gross-exposure cap study."""
from collections import deque
import math
import statistics

from . import weather_v3_timed_leverage as prior


GRID = {
    'base': {'kind': 'fixed', 'multiple': 1.0},
    'fixed_075': {'kind': 'fixed', 'multiple': 0.75},
    'fixed_110': {'kind': 'fixed', 'multiple': 1.10},
    'fixed_125': {'kind': 'fixed', 'multiple': 1.25},
    'attack_125': {'kind': 'conditional', 'attack': 1.25},
    'attack_150': {'kind': 'conditional', 'attack': 1.50},
    'signal_defense_075': {'kind': 'conditional', 'signal': 0.75},
    'signal_defense_050': {'kind': 'conditional', 'signal': 0.50},
    'dd_defense_075': {'kind': 'conditional', 'drawdown': 0.75},
    'attack_125_signal_075': {'kind': 'conditional', 'attack': 1.25, 'signal': 0.75},
    'attack_150_signal_075': {'kind': 'conditional', 'attack': 1.50, 'signal': 0.75},
    'attack_125_signal_050': {'kind': 'conditional', 'attack': 1.25, 'signal': 0.50},
    'attack_125_dd_075': {'kind': 'conditional', 'attack': 1.25, 'drawdown': 0.75},
    'vol_030': {'kind': 'volatility', 'annual_target': 0.30},
    'vol_040': {'kind': 'volatility', 'annual_target': 0.40},
    'vol_050': {'kind': 'volatility', 'annual_target': 0.50},
}

PARAMETERS = dict(min_attack_gross=0.90, drawdown_enter=0.15, drawdown_exit=0.075,
                  vol_sessions=20, annual_sessions=252, vol_floor=0.50, vol_ceiling=1.50)


def _target(rule, gross, attack_allowed, protective_signal, in_drawdown, annual_vol):
    if rule['kind'] == 'fixed':
        return rule['multiple']
    if rule['kind'] == 'volatility':
        if annual_vol is None:
            return 1.0
        ceiling = 1.0 if protective_signal else PARAMETERS['vol_ceiling']
        if annual_vol == 0.0:
            return ceiling
        return min(ceiling, max(PARAMETERS['vol_floor'], rule['annual_target'] / annual_vol))
    if 'signal' in rule and protective_signal:
        return rule['signal']
    if 'drawdown' in rule and in_drawdown:
        return rule['drawdown']
    if 'attack' in rule and attack_allowed and gross * rule['attack'] > 1.0:
        return rule['attack']
    return 1.0


def targets(days, market, bundle, inputs):
    """Output each completed close's desired capital multiple for the following open."""
    permissions = prior.gate_flags(bundle, inputs)
    gauges = prior.champion.parent.two.GAUGES
    returns = deque(maxlen=PARAMETERS['vol_sessions'])
    plans = {name: {} for name in GRID}
    peak = 1.0
    previous_nav = None
    in_drawdown = False
    for day in days:
        nav = market[day]['nav']
        if previous_nav is not None:
            returns.append(math.log(nav / previous_nav))
        previous_nav = nav
        annual_vol = None
        if len(returns) == returns.maxlen:
            annual_vol = statistics.stdev(returns) * math.sqrt(PARAMETERS['annual_sessions'])
        peak = max(peak, nav)
        drawdown = 1.0 - nav / peak
        if drawdown >= PARAMETERS['drawdown_enter']:
            in_drawdown = True
        elif drawdown <= PARAMETERS['drawdown_exit']:
            in_drawdown = False

        risks = [inputs['native_status'][symbol][day] for symbol in gauges]
        pending_reduction = any(r['pending'] and r['pending']['quantity'] < 0 for r in risks)
        protective_signal = pending_reduction or any(r['weather'] or r['trend'] or r['ml'] for r in risks)
        gross = market[day]['gross_close'] / nav
        attack_allowed = permissions[day]['permission'] and not pending_reduction and gross >= PARAMETERS['min_attack_gross']
        for name, rule in GRID.items():
            plans[name][day] = _target(rule, gross, attack_allowed, protective_signal, in_drawdown, annual_vol)
    return plans
