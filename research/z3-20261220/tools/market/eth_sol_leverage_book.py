"""Four-hour version of the frozen two-leg book for leverage guard research."""
import math

from .eth_sol_roll_book import DAY, OFFSET, STEP, SYMBOLS, _date, _joint_orders


DAILY_CAP = 2.5
EMERGENCY_CAP = 2.2
DRIFT_ALERT = 3.5
SHOCK_ALERT = -.05


def replay(markets, targets, slip, *, seed, fee, maintenance, drift, cap_days=(),
           shock_guard=False, drift_guard=False, audit_start=None, audit_stop=None):
    """Use completed marks for protection and the following openings for fills."""
    first_market, second_market = (markets[s] for s in SYMBOLS)
    first = first_market[0][0]
    if len(first_market) != len(second_market) or first % DAY != OFFSET:
        raise ValueError('Expected aligned four-hour markets from a daily open')
    cash = seed
    positions = dict.fromkeys(SYMBOLS, 0.)
    ledger = []
    book = dict(status='complete', ledger=ledger, fills=[], fees=0., net_funding_paid=0.,
                funding_by_symbol=dict.fromkeys(SYMBOLS, 0.), traded_notional=0., lowest_margin_ratio=None)
    diagnostics = dict(alerts=[], audit=[])
    last_daily_target = None
    raw = None
    protection_until = None
    recent_returns = None
    recent_gross = 0.

    def notionals(prices):
        return {s: positions[s] * prices[s] for s in SYMBOLS}

    def snapshot(prices):
        gross = math.fsum(notionals(prices).values())
        equity = cash + gross
        return dict(equity=equity, nav=equity / seed, gross_leverage=gross / equity)

    def record(stamp, prices):
        exposures = notionals(prices)
        point = snapshot(prices)
        ledger.append(dict(date=_date(stamp), **point, positions=positions.copy(),
                           leverage={s: amount / point['equity'] for s, amount in exposures.items()}))

    def margin_hit(stage, prices, balance, funding_through):
        gross = math.fsum(notionals(prices).values())
        if not gross:
            return False
        equity = balance + gross
        ratio = equity / gross
        previous = book['lowest_margin_ratio']
        book['lowest_margin_ratio'] = ratio if previous is None else min(previous, ratio)
        if ratio > maintenance:
            return False
        book.update(status='margin_limit', margin_event=dict(
            timestamp=stamp, stage=stage, equity=equity, gross_notional=gross, margin_ratio=ratio,
            marks=prices.copy(), lows=lows.copy(), positions=positions.copy(),
            cash=balance, funding_through=funding_through))
        return True

    def settle(payments):
        nonlocal cash
        total = math.fsum(payments.values())
        cash -= total
        book['net_funding_paid'] += total
        for s, payment in payments.items():
            book['funding_by_symbol'][s] += payment

    def fill(weights, equity, reduce_only):
        nonlocal cash
        sizes, prices = _joint_orders(equity, positions, marks, openings, weights, fee, slip)
        if reduce_only and any(sizes[s] > positions[s] for s in SYMBOLS):
            raise ValueError('Protection would increase a leg')
        for s, row in zip(SYMBOLS, rows, strict=True):
            delta = sizes[s] - positions[s]
            if not delta:
                continue
            if row[2] == 0:
                raise ValueError(f'No traded volume for {s} at scheduled fill {stamp}')
            value = delta * prices[s]
            cost = abs(value) * fee
            cash -= value + cost
            positions[s] = sizes[s]
            book['fees'] += cost
            book['traded_notional'] += abs(value)
            book['fills'].append(dict(timestamp=stamp, symbol=s, target=weights[s],
                                      delta=delta, price=prices[s], fee=cost))

    for i, rows in enumerate(zip(first_market, second_market, strict=True)):
        stamp = first + i * STEP
        openings, marks, lows, closes = {}, {}, {}, {}
        opening_funding, later = {}, {}
        for s, row in zip(SYMBOLS, rows, strict=True):
            t, opening, _, mark, low, close, rate, funding_mark = row[:8]
            if t != stamp:
                raise ValueError(f'Unaligned four-hour bar for {s} at {stamp}')
            openings[s], marks[s], lows[s], closes[s] = opening, mark, low, close
            opening_funding[s] = positions[s] * rate * funding_mark
            for event_time, event_rate, event_mark in (row[8] if len(row) == 9 else ()):
                later.setdefault(event_time, {})[s] = event_rate * event_mark
        settle(opening_funding)
        if not i:
            record(stamp, marks)
        if margin_hit('open', marks, cash, stamp):
            return book, diagnostics

        daily = stamp % DAY == OFFSET
        if daily:
            raw = targets[_date(stamp)]
        double_attack = all(raw[s] == 1.5 for s in SYMBOLS)
        if not double_attack or (daily and protection_until is not None and stamp >= protection_until):
            protection_until = None
        reasons = []
        if double_attack and recent_returns is not None:
            if shock_guard and all(move <= SHOCK_ALERT for move in recent_returns.values()):
                reasons.append('joint_drop')
            if drift_guard and recent_gross > DRIFT_ALERT:
                reasons.append('gross_drift')
        if reasons:
            protection_until = stamp + DAY

        audit = audit_start is not None and audit_start <= stamp < audit_stop
        opening_state = snapshot(marks)
        fills_start = len(book['fills'])
        if daily:
            if protection_until is not None:
                weights = dict.fromkeys(SYMBOLS, EMERGENCY_CAP / 2)
            elif double_attack and _date(stamp) in cap_days:
                weights = dict.fromkeys(SYMBOLS, DAILY_CAP / 2)
            else:
                weights = raw
            equity = opening_state['equity']
            if last_daily_target != weights or any(abs(positions[s] * marks[s] / equity - weights[s]) > drift
                                                   for s in SYMBOLS):
                fill(weights, equity, reduce_only=False)
            last_daily_target = weights
        elif reasons and opening_state['gross_leverage'] > EMERGENCY_CAP:
            amounts = notionals(marks)
            gross = math.fsum(amounts.values())
            weights = {s: EMERGENCY_CAP * amounts[s] / gross for s in SYMBOLS}
            fill(weights, opening_state['equity'], reduce_only=True)

        if reasons:
            diagnostics['alerts'].append(dict(execution_timestamp=stamp, reasons=reasons,
                                               previous_close_gross=recent_gross, returns=recent_returns,
                                               before=opening_state, after=snapshot(marks),
                                               fills=len(book['fills']) - fills_start))
        after_fill = snapshot(marks) if audit else None
        projected = worst = cash
        worst_time = stamp
        intrabar_payments = []
        for event_time in sorted(later):
            payments = {s: positions[s] * rate_mark for s, rate_mark in later[event_time].items()}
            intrabar_payments.append((event_time, payments))
            projected -= math.fsum(payments.values())
            if projected < worst:
                worst, worst_time = projected, event_time
        hit = margin_hit('low', lows, worst, worst_time)
        for event_time, payments in intrabar_payments:
            if not hit or event_time <= worst_time:
                settle(payments)
        if hit:
            return book, diagnostics

        closing_state = snapshot(closes)
        recent_gross = closing_state['gross_leverage']
        recent_returns = {s: closes[s] / marks[s] - 1 for s in SYMBOLS}
        if audit:
            diagnostics['audit'].append(dict(timestamp=stamp, opening=opening_state, after_fill=after_fill,
                                              closing=closing_state, reasons=reasons, returns=recent_returns,
                                              fills=len(book['fills']) - fills_start))
        if (stamp + STEP) % DAY == OFFSET:
            record(stamp + STEP, closes)
    return book, diagnostics
