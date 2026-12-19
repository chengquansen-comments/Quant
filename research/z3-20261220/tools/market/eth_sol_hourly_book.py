"""Hourly leverage protection with funding charged to the opening inventory."""
import math

from .eth_sol_hourly_inputs import HOUR
from .eth_sol_leverage_book import DAY, DRIFT_ALERT, EMERGENCY_CAP, OFFSET, SYMBOLS, _date, _joint_orders


def replay(markets, targets, slip, *, seed, fee, maintenance, drift, drop=None, gross_guard=False,
           daily_trade_opens=None, daily_mark_closes=None, audit_start=None, audit_stop=None):
    first_market, second_market = (markets[s] for s in SYMBOLS)
    first = first_market[0][0]
    if len(first_market) != len(second_market) or first % DAY != OFFSET:
        raise ValueError('Expected aligned hourly markets from a daily open')
    cash = seed
    positions = dict.fromkeys(SYMBOLS, 0.)
    book = dict(status='complete', ledger=[], fills=[], fees=0., net_funding_paid=0.,
                funding_by_symbol=dict.fromkeys(SYMBOLS, 0.), traded_notional=0., lowest_margin_ratio=None)
    diagnostics = dict(alerts=[], audit=[])
    prior_target = raw = protection_until = last_returns = None
    last_gross = 0.

    def notionals(prices):
        return {s: positions[s] * prices[s] for s in SYMBOLS}

    def snapshot(prices):
        gross = math.fsum(notionals(prices).values())
        equity = cash + gross
        return dict(equity=equity, nav=equity / seed, gross_leverage=gross / equity)

    def record(time, prices):
        point = snapshot(prices)
        exposures = notionals(prices)
        book['ledger'].append(dict(date=_date(time), **point, positions=positions.copy(),
                                   leverage={s: amount / point['equity'] for s, amount in exposures.items()}))

    def margin_hit(stage, prices):
        gross = math.fsum(notionals(prices).values())
        if not gross:
            return False
        equity = cash + gross
        ratio = equity / gross
        previous = book['lowest_margin_ratio']
        book['lowest_margin_ratio'] = ratio if previous is None else min(previous, ratio)
        if ratio > maintenance:
            return False
        book.update(status='margin_limit', margin_event=dict(
            timestamp=stamp, stage=stage, equity=equity, gross_notional=gross, margin_ratio=ratio,
            marks=prices.copy(), lows=lows.copy(), positions=positions.copy(), cash=cash, funding_through=stamp))
        return True

    def fill(weights, equity, reduce_only):
        nonlocal cash
        sizes, prices = _joint_orders(equity, positions, marks, openings, weights, fee, slip)
        if reduce_only and any(sizes[s] > positions[s] for s in SYMBOLS):
            raise ValueError('Hourly protection would increase a leg')
        for s, row in zip(SYMBOLS, rows, strict=True):
            delta = sizes[s] - positions[s]
            if not delta:
                continue
            if row[2] == 0:
                raise ValueError(f'No traded volume for {s} at execution hour {stamp}')
            value = delta * prices[s]
            cost = abs(value) * fee
            cash -= value + cost
            positions[s] = sizes[s]
            book['fees'] += cost
            book['traded_notional'] += abs(value)
            book['fills'].append(dict(timestamp=stamp, symbol=s, target=weights[s],
                                      delta=delta, price=prices[s], fee=cost))

    for index, rows in enumerate(zip(first_market, second_market, strict=True)):
        stamp = first + index * HOUR
        openings, marks, lows, closes, funding = {}, {}, {}, {}, {}
        for s, row in zip(SYMBOLS, rows, strict=True):
            t, openings[s], _, marks[s], lows[s], closes[s], rate, basis = row
            if t != stamp:
                raise ValueError(f'Hourly bar misaligned for {s} at {stamp}')
            funding[s] = positions[s] * rate * basis
        payment = math.fsum(funding.values())
        cash -= payment
        book['net_funding_paid'] += payment
        for s, charge in funding.items():
            book['funding_by_symbol'][s] += charge
        if not index:
            record(stamp, marks)
        if margin_hit('open', marks):
            return book, diagnostics

        daily = stamp % DAY == OFFSET
        if daily:
            raw = targets[_date(stamp)]
            if daily_trade_opens is not None:
                openings = daily_trade_opens[stamp]
        in_attack = all(raw[s] == 1.5 for s in SYMBOLS)
        if not in_attack or (daily and protection_until is not None and stamp >= protection_until):
            protection_until = None
        reasons = []
        if in_attack and last_returns is not None:
            if drop is not None and all(move <= -drop for move in last_returns.values()):
                reasons.append('joint_drop')
            if gross_guard and last_gross > DRIFT_ALERT:
                reasons.append('gross_drift')
        if reasons:
            protection_until = stamp + DAY

        opening = snapshot(marks)
        fills_before = len(book['fills'])
        if daily:
            weights = dict.fromkeys(SYMBOLS, EMERGENCY_CAP / 2) if protection_until is not None else raw
            equity = opening['equity']
            if prior_target != weights or any(abs(positions[s] * marks[s] / equity - weights[s]) > drift
                                              for s in SYMBOLS):
                fill(weights, equity, reduce_only=False)
            prior_target = weights
        elif reasons and opening['gross_leverage'] > EMERGENCY_CAP:
            amounts = notionals(marks)
            gross = math.fsum(amounts.values())
            fill({s: EMERGENCY_CAP * amounts[s] / gross for s in SYMBOLS}, opening['equity'], reduce_only=True)

        audit = audit_start is not None and audit_start <= stamp < audit_stop
        fill_count = len(book['fills']) - fills_before
        if reasons:
            diagnostics['alerts'].append(dict(execution_timestamp=stamp, reasons=reasons,
                                               previous_close_gross=last_gross, returns=last_returns,
                                               before=opening, after=snapshot(marks), fills=fill_count))
        after_fill = snapshot(marks) if audit else None
        if margin_hit('low', lows):
            return book, diagnostics
        closing = snapshot(closes)
        last_gross = closing['gross_leverage']
        last_returns = {s: closes[s] / marks[s] - 1 for s in SYMBOLS}
        if audit:
            diagnostics['audit'].append(dict(timestamp=stamp, opening=opening, after_fill=after_fill,
                                              closing=closing, reasons=reasons, returns=last_returns, fills=fill_count))
        if (stamp + HOUR) % DAY == OFFSET:
            daily_closes = daily_mark_closes[stamp + HOUR] if daily_mark_closes is not None else closes
            record(stamp + HOUR, daily_closes)
    return book, diagnostics
