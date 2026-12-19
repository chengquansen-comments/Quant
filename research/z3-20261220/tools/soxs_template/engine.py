"""Pure SOXS template reconstruction for research; no broker, I/O or SaaS Step."""
import copy
import math

RULES = {
    'strategy_id': 'soxs-v19-template-rebuild', 'version': '1.0.0',
    'base_target': .625, 'two_week_risk': .25, 'one_week_risk': .15,
    'two_week_confirmation': .15, 'early_boundary': .30,
    'early_cuts': [.025, .05, .075], 'late_cuts': [0., .025, .05],
    'restore_drawdown': .15, 'restore_wait_complete_weeks': 1,
    'initial_equity': 20000., 'fee_rate': .00036, 'restore_slippage': .0025,
    'borrow_rate_assumption': 0.,
}


def initial_state():
    return {'risk': False, 'stage': None, 'up_weeks': 0,
            'entry_shares': 0., 'peak_close': 0., 'restore_pending': False}


def decide_week(closes, shares, nav, state):
    """One completed-week decision; signed quantity is frozen at this close."""
    if len(closes) < 8:
        raise ValueError('EIGHT_COMPLETE_WEEKS_REQUIRED')
    if not all(math.isfinite(p) and p > 0 for p in closes):
        raise ValueError('INVALID_WEEKLY_PRICES')
    if not math.isfinite(nav) or nav <= 0 or not math.isfinite(shares) or shares < 0:
        raise ValueError('INVALID_ACCOUNT')
    state = copy.deepcopy(state)
    price = closes[-1]
    one, two = price / closes[-2] - 1, price / closes[-3] - 1
    trigger = two >= RULES['two_week_risk'] - 1e-12 or (
        one >= RULES['one_week_risk'] - 1e-12 and two >= RULES['two_week_confirmation'] - 1e-12)
    qty, reason = 0., 'HOLD'
    if state['risk'] and one < 0:
        state['risk'] = False
        state['restore_pending'] = price / state['peak_close'] <= 1 - RULES['restore_drawdown'] + 1e-12
        # The exit week cannot also count as the extra completed observation week.
        reason = 'RISK_EXIT'
    elif not state['risk'] and trigger:
        state.update(risk=True, stage='early' if price / min(closes[-8:]) - 1 <=
                     RULES['early_boundary'] + 1e-12 else 'late', up_weeks=0,
                     entry_shares=shares, peak_close=price, restore_pending=False)
        reason = 'RISK_ENTER'
    elif not state['risk'] and state['restore_pending']:
        qty = max(0., state['entry_shares'] - shares)
        state['restore_pending'] = False
        reason = 'RESTORE' if qty else 'RESTORE_ALREADY_OFFSET'

    if state['risk']:
        state['peak_close'] = max(state['peak_close'], price)
        if one > 0:
            cuts = RULES['early_cuts'] if state['stage'] == 'early' else RULES['late_cuts']
            qty = -shares * cuts[min(state['up_weeks'], len(cuts) - 1)]
            state['up_weeks'] += 1
            reason = 'RISK_CUT' if qty else 'RISK_HOLD'
    elif qty == 0:
        refill = max(0., RULES['base_target'] * nav / price - shares)
        if refill > 0:
            qty, reason = refill, 'REFILL'
    return {'quantity': qty, 'reason': reason, 'signal_close': price, 'state': state}


def replay(bars, week_ends):
    """Retrospective split-price account. No next-open information enters decisions."""
    if not bars:
        raise ValueError('EMPTY_BARS')
    days = [b['date'] for b in bars]
    if days != sorted(set(days)):
        raise ValueError('DUPLICATE_OR_UNSORTED_BARS')
    for bar in bars:
        if not all(math.isfinite(bar[k]) and bar[k] > 0 for k in ('open', 'close')):
            raise ValueError('INVALID_DAILY_PRICES')
    cash, shares = RULES['initial_equity'], 0.
    state, pending, closes = initial_state(), None, []
    ledger, fills = [], []
    peak, max_dd = cash, 0.
    for bar in bars:
        day, price = bar['date'], bar['close']
        if pending is not None:
            qty = pending['quantity']
            if qty < -shares - 1e-9:
                raise ValueError('COVER_EXCEEDS_SHORT_INVENTORY')
            # Additional adverse slippage applies only to the restoration sell-short fill.
            execution_price = bar['open'] * (1 - RULES['restore_slippage'] if pending['reason'] == 'RESTORE' else 1)
            fee = abs(qty) * execution_price * RULES['fee_rate']
            cash += qty * execution_price - fee
            shares = max(0., shares + qty)
            fills.append({**{k: v for k, v in pending.items() if k != 'state'},
                          'execution_date': day, 'execution_price': execution_price, 'fee': fee})
            pending = None
        nav = cash - shares * price
        peak = max(peak, nav)
        drawdown = nav / peak - 1
        max_dd = min(max_dd, drawdown)
        reason = 'DAILY_MARK'
        if nav > 0 and day in week_ends:
            closes.append(price)
            if len(closes) >= 8:
                decision = decide_week(closes, shares, nav, state)
                state, reason = decision['state'], decision['reason']
                if decision['quantity'] != 0:
                    pending = {**decision, 'signal_date': day}
            else:
                reason = 'WEEKLY_WARMUP'
        ledger.append({'date': day, 'cash': cash, 'short_shares': shares, 'close': price,
                       'nav': nav, 'short_exposure': shares * price / nav if nav > 0 else None,
                       'drawdown': drawdown, 'risk': state['risk'],
                       'stage': state['stage'] if state['risk'] else None, 'reason': reason})
        if nav <= 0:
            return {'status': 'BLOCKED_INSOLVENT', 'rules': copy.deepcopy(RULES),
                    'latest': ledger[-1], 'max_drawdown': max_dd, 'ledger': ledger,
                    'fills': fills, 'pending': None, 'orders_enabled': False}
    return {'status': 'PASS_TEMPLATE_REPLAY', 'identity': 'TEMPLATE_RECONSTRUCTION_NOT_ORIGINAL_FROZEN_ENGINE',
            'rules': copy.deepcopy(RULES), 'start': days[0], 'end': days[-1],
            'latest': ledger[-1], 'max_drawdown': max_dd, 'state': state, 'ledger': ledger,
            'fills': fills, 'pending': {k: v for k, v in pending.items() if k != 'state'} if pending else None,
            'orders_enabled': False, 'historical_parity': 'NOT_CLAIMED',
            'economics': 'SPLIT_PRICE_PROXY; fees included; zero assumed borrow; distributions/margin/recalls excluded',
            'visibility': 'RETROSPECTIVE_CURRENT_OBSERVED_ADJUSTED_HISTORY_NOT_HISTORICAL_PIT'}
