"""Replay two linear USDT perpetual longs sharing equity and margin."""
import datetime as dt
import itertools
import math


SYMBOLS = ('ETHUSDT', 'SOLUSDT')
HOUR = 3_600_000
STEP, DAY, OFFSET = 4 * HOUR, 24 * HOUR, 20 * HOUR


def _date(stamp):
    return dt.datetime.fromtimestamp(stamp / 1000, dt.timezone.utc).date().isoformat()


def _joint_orders(equity, positions, marks, openings, weights, fee, slippage):
    # Fill direction determines both execution and fees. Solve both legs against
    # one post-cost NAV and accept the sign combination consistent with its orders.
    for directions in itertools.product((1, -1), repeat=len(SYMBOLS)):
        prices = {s: openings[s] * (1 + d * slippage) for s, d in zip(SYMBOLS, directions)}
        impact = {s: prices[s] * (1 + d * fee) - marks[s] for s, d in zip(SYMBOLS, directions)}
        denominator = 1 + math.fsum(weights[s] * impact[s] / marks[s] for s in SYMBOLS)
        if denominator <= 0:
            continue
        after = (equity + math.fsum(positions[s] * impact[s] for s in SYMBOLS)) / denominator
        if after <= 0 or not math.isfinite(after):
            continue
        sizes = {s: weights[s] * after / marks[s] for s in SYMBOLS}
        if all(d * (sizes[s] - positions[s]) >= 0 for s, d in zip(SYMBOLS, directions)):
            return sizes, prices
    raise ValueError('No solvent simultaneous fill reaches these leverage targets at the supplied prices')


def replay(markets, targets, slippage, *, seed=100_000., fee=.0005, maintenance=.03, drift=.10):
    """Settle opening funding on prior inventory and intrabar events on the new inventory.

    The stress couples both four-hour mark lows to the lowest cash balance reached in
    that bar. The lows' actual timestamps and their relationship to funding are unknown.
    """
    if set(markets) != set(SYMBOLS):
        raise ValueError('Expected ETHUSDT and SOLUSDT markets')
    first_market, second_market = (markets[s] for s in SYMBOLS)
    if not first_market or len(first_market) != len(second_market):
        raise ValueError('Expected nonempty, equally long markets')
    first = first_market[0][0]
    if first % DAY != OFFSET:
        raise ValueError('Replay must begin at a 20:00 UTC opening')
    if (not math.isfinite(seed) or seed <= 0 or not 0 <= fee < 1 or not 0 <= slippage < 1
            or not 0 <= maintenance < 1 or not math.isfinite(drift) or drift < 0):
        raise ValueError('Invalid account parameters')
    # cash + marked inventory is the linear perpetual account equity.
    cash = seed
    positions = dict.fromkeys(SYMBOLS, 0.)
    prior = None
    ledger = []
    book = dict(status='complete', ledger=ledger, fills=[], fees=0., net_funding_paid=0.,
                funding_by_symbol=dict.fromkeys(SYMBOLS, 0.), traded_notional=0., lowest_margin_ratio=None)

    def record(stamp, prices):
        notionals = {s: positions[s] * prices[s] for s in SYMBOLS}
        gross = math.fsum(notionals.values())
        equity = cash + gross
        ledger.append(dict(date=_date(stamp), equity=equity, nav=equity / seed,
                           positions=positions.copy(), leverage={s: n / equity for s, n in notionals.items()},
                           gross_leverage=gross / equity))

    def margin_hit(stage, prices, balance, funding_through):
        gross = math.fsum(positions[s] * prices[s] for s in SYMBOLS)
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

    for i, rows in enumerate(zip(first_market, second_market)):
        stamp = first + i * STEP
        openings, marks, lows, closes = {}, {}, {}, {}
        opening_funding, later = {}, {}
        for s, row in zip(SYMBOLS, rows):
            if len(row) not in (8, 9):
                raise ValueError(f'Invalid market row for {s} at {stamp}')
            t, opening, volume, mark, low, close, rate, funding_mark = row[:8]
            if (t != stamp or not all(math.isfinite(x) for x in row[1:8]) or
                    min(opening, low, funding_mark) <= 0 or low > min(mark, close) or volume < 0):
                raise ValueError(f'Invalid or unaligned four-hour bar for {s} at {stamp}')
            openings[s], marks[s], lows[s], closes[s] = opening, mark, low, close
            opening_funding[s] = positions[s] * rate * funding_mark
            previous = stamp
            for event_time, event_rate, event_mark in (row[8] if len(row) == 9 else ()):
                if (not previous < event_time < stamp + STEP or not math.isfinite(event_rate)
                        or not math.isfinite(event_mark) or event_mark <= 0):
                    raise ValueError(f'Invalid intrabar funding for {s} at {event_time}')
                later.setdefault(event_time, {})[s] = event_rate * event_mark
                previous = event_time
        settle(opening_funding)
        if not i:
            record(stamp, marks)
        if margin_hit('open', marks, cash, stamp):
            return book
        if stamp % DAY == OFFSET:
            weights = targets[_date(stamp)]
            if set(weights) != set(SYMBOLS) or not all(math.isfinite(w) and w >= 0 for w in weights.values()):
                raise ValueError(f'Invalid target weights on {_date(stamp)}')
            equity = cash + math.fsum(positions[s] * marks[s] for s in SYMBOLS)
            if prior != weights or any(abs(positions[s] * marks[s] / equity - weights[s]) > drift
                                       for s in SYMBOLS):
                sizes, prices = _joint_orders(equity, positions, marks, openings, weights, fee, slippage)
                for s, row in zip(SYMBOLS, rows):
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
            prior = weights
        # Coincident settlements share one account balance. A later credit cannot
        # rescue a breach at an earlier, lower balance; only settle through that stress.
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
            return book
        if (stamp + STEP) % DAY == OFFSET:
            record(stamp + STEP, closes)
    return book
