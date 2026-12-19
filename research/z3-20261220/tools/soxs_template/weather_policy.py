"""Daily weather-risk overlay; original weekly account and ML clocks stay intact."""
import copy
import math

from .alpha_account import simulate
from .alpha_controls import controller as foundation_controller
from .ml_policy import controller as ml_controller
from .decade_study import START


def schedule(days, risk, release):
    if release not in ('daily', 'monthly') or not isinstance(risk, dict):
        raise ValueError('INVALID_WEATHER_SCHEDULE')
    if days != sorted(set(days)):
        raise ValueError('UNSORTED_WEATHER_DAYS')
    active = False
    result = {}
    previous_month = None
    for day in days:
        raw = risk.get(day)
        if raw is not None and not isinstance(raw, bool):
            raise ValueError('INVALID_WEATHER_RISK')
        first = day[:7] != previous_month
        before = active
        if raw is True:
            active = True
        elif raw is False and (release == 'daily' or first):
            active = False
        result[day] = dict(known=raw is not None, active=active,
            entering=active and not before, exiting=before and not active,
            month_first=first, new_allowed=raw is not None and not active)
        previous_month = day[:7]
    return result


def replay(bars, ends, price, dividends, forecasts, risk, funding_annual, slippage,
           cut=.25, release='monthly', margin=None):
    if (isinstance(cut, bool) or cut not in (0., .25, 1.)
            or isinstance(funding_annual, bool) or not math.isfinite(funding_annual)
            or not 0 <= funding_annual < .5):
        raise ValueError('INVALID_WEATHER_ACTION')
    days = [b['date'] for b in bars]
    sched = schedule(days, risk, release)
    gated = {d: {**v, 'base_restore_allowed': v['base_restore_allowed'] and sched[d]['new_allowed']}
             for d, v in price.items() if d in sched}
    foundation = foundation_controller(dict(foundation='relative70'), price, {}, ends)
    core = ml_controller('cut25', forecasts, gated, ends, days)
    state = dict(last_q=None, last_order=0., base_cover=0., extra_cover=0., remaining=0., core_remaining=0.)
    events, trace = [], {}

    def apply(day, p, q, nav, pending, base_state):
        delta = 0. if state['last_q'] is None else q - state['last_q']
        if state['last_q'] is not None and not math.isclose(delta, state['last_order'], rel_tol=1e-9, abs_tol=1e-8):
            raise ValueError('WEATHER_FILL_NOT_RECONCILED')
        core_offset = min(max(0., delta), state['core_remaining'])
        offset = min(max(0., delta - core_offset), state['remaining'])
        added = min(state['extra_cover'], max(0., -delta - state['base_cover']))
        state['remaining'] = max(0., state['remaining'] - offset) + added
        if added:
            events.append(dict(date=day, event='WEATHER_COVER_FILLED', quantity=added))
        if offset:
            events.append(dict(date=day, event='WEATHER_INVENTORY_OFFSET', quantity=offset))
        proposed = foundation(day, p, q, nav, pending, base_state)
        original = copy.deepcopy(proposed)
        base_cover = max(0., -proposed['quantity']) if proposed else 0.
        extra = 0.
        s = sched[day]
        if s['entering']:
            wanted = q * cut
            if wanted > base_cover:
                proposed = dict(quantity=-wanted, reason='WEATHER_COVER', signal_date=day, signal_close=p)
                extra = wanted - base_cover
            events.append(dict(date=day, event='WEATHER_ENTER', entry_shares=q, cut=cut))
        if s['exiting']:
            events.append(dict(date=day, event='WEATHER_EXIT', remaining=state['remaining']))
        if not s['new_allowed'] and proposed and proposed['quantity'] > 0:
            proposed = None
        before = len(core.events)
        accepted = core(day, p, q, nav, proposed, base_state)
        fresh = core.events[before:]
        actual_core_offset = 0.
        for event in fresh:
            if event['event'] == 'MACRO_INVENTORY_OFFSET':
                actual_core_offset += event['quantity']
                state['core_remaining'] = max(0., state['core_remaining'] - event['quantity'])
            elif event['event'] == 'MACRO_COVER_FILLED':
                state['core_remaining'] += event['quantity']
            elif event['event'] == 'MACRO_ENTER':
                state['core_remaining'] = 0.
        if not math.isclose(actual_core_offset, core_offset, rel_tol=1e-9, abs_tol=1e-8):
            raise ValueError('WEATHER_CORE_OFFSET_MISMATCH')
        events.extend(fresh)
        if not s['new_allowed'] and accepted and accepted['quantity'] > 0:
            raise ValueError('WEATHER_GATE_BYPASSED')
        cover = max(0., -accepted['quantity']) if accepted else 0.
        state.update(last_q=q, last_order=accepted['quantity'] if accepted else 0.,
            base_cover=base_cover, extra_cover=min(extra, max(0., cover - base_cover)))
        trace[day] = dict(date=day, shares=q, nav=nav, submitted=copy.deepcopy(accepted), original=original,
            remaining=state['remaining'], added=added, offset=offset, core_offset=core_offset, risk=copy.deepcopy(s))
        return accepted

    account = simulate(bars, ends, parameters={'base_target': .7}, shock_trigger=.15, shock_cut=.1,
        trade_start=START, borrow=funding_annual * 365.25 / 365, extra_slippage=slippage,
        dividends=dividends, risk_control=apply, margin=margin)
    return account, events, trace
