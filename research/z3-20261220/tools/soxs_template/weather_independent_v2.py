"""Pure revised independent-leg replay and risk-aware capital transfers."""
import datetime as dt
import math

from . import weather_mix_long as long, weather_policy

VERSION = 'soxs-soxl-independent-shared-soxx-low38-v2'
GOAL = (.75, .25)
EQUAL = (1 / 3,) * 3
BAND = .05 + 1e-12


def long_replay(symbol, signals, market, distributions, carry, fee):
    days = list(signals)
    cash, quantity = 1., 0.
    asset = state = cold = pending = None
    weak = False
    rows, fills = {}, []
    for i, day in enumerate(days):
        if i:
            gap = (dt.date.fromisoformat(day) - dt.date.fromisoformat(days[i - 1])).days
            cash *= 1 + carry[day] * gap / 365
        if asset:
            cash += quantity * distributions[asset].get(day, 0.)
        pre_notional = quantity * market[asset][day]['open'] if asset else 0.
        pre_nav = cash + pre_notional
        if pending:
            name, target, weight, signal_day, tolerance, _ = pending
            if asset and asset != target:
                fills.append(dict(date=day, signal_date=signal_day, asset=asset, amount=-pre_notional, state=name))
                cash += pre_notional * (1 - fee)
                asset, quantity = None, 0.
            elif target:
                price = market[target][day]['open']
                amount = pre_nav * weight - quantity * price
                if abs(amount) >= tolerance * pre_nav:
                    if amount > 0:
                        amount = min(amount, max(0., cash) / (1 + fee))
                    cash -= amount + abs(amount) * fee
                    quantity += amount / price
                    asset = target
                    fills.append(dict(date=day, signal_date=signal_day, asset=asset, amount=amount, state=name))
        row = signals[day][symbol]
        if row['bull'] and row['relative'] < 0:
            weak = True
        elif (not i or day[:7] != days[i - 1][:7]) and row['relative'] >= 0:
            weak = False
        previous = state
        state, target, weight = long.long_audit.decision(symbol, row, weak, state, cold, i, True)
        recession = row['sahm'] is not None and row['sahm'] >= .5 and not row['above200'] and not row['above50']
        if recession:
            state, target, weight = 'SAHM', None, 0.
        elif target == 'SOXL' and row['bubble']:
            state, target, weight = ('BUBBLE', symbol, .5) if row['above200'] and row['above50'] else ('BUBBLE', None, 0.)
        cold = (i if cold is None or row['flip'] else cold) if target != 'SOXL' else None
        pending = (state, target, weight, day, .20 if state == previous == 'NORMAL' else .05, False)
        nav = cash + quantity * market[asset][day]['close'] if asset else cash
        low_nav = cash + quantity * market[asset][day]['low'] if asset else cash
        if not all(math.isfinite(v) and v > 0 for v in (pre_nav, nav, low_nav)) or cash < -1e-10 or quantity < 0:
            raise ValueError(f'INDEPENDENT_V2_LONG_EQUITY:{symbol}:{day}')
        rows[day] = dict(nav=nav, before_open=pre_nav, low_nav=low_nav, pre_notional=pre_notional,
                         asset=asset, state=state, quantity=quantity)
    assert all(f['signal_date'] < f['date'] for f in fills)
    return dict(ledger=rows, fills=fills, pending=pending, weak=weak)


def short_replay(bars, ends, price, dividends, forecasts, levels, funding, slippage, trade_start):
    days = [b['date'] for b in bars]
    entries = {d: levels[d] for p, d in zip([None] + days[:-1], days, strict=True)
               if levels[d] > levels.get(p, 0.)}
    gated = {d: {**r, 'base_restore_allowed': r['base_restore_allowed'] and not levels[d]}
             for d, r in price.items() if d in levels}
    foundation = weather_policy.foundation_controller(dict(foundation='relative70'), price, {}, ends)
    core = weather_policy.ml_controller('cut25', forecasts, gated, ends, days)
    status = {}
    ml_active = False

    def apply(day, close, shares, nav, pending, state):
        nonlocal ml_active
        order = foundation(day, close, shares, nav, pending, state)
        wanted = shares * entries.get(day, 0.)
        if wanted > max(0., -order['quantity'] if order else 0.):
            order = dict(quantity=-wanted, reason='WEATHER_COVER', signal_date=day, signal_close=close)
        if levels[day] and order and order['quantity'] > 0:
            order = None
        before = len(core.events)
        accepted = core(day, close, shares, nav, order, state)
        for event in core.events[before:]:
            if event['event'] == 'MACRO_ENTER':
                ml_active = True
            elif event['event'] == 'MACRO_EXIT':
                ml_active = False
        if levels[day] and accepted and accepted['quantity'] > 0:
            raise ValueError('INDEPENDENT_V2_SHORT_RISK_BYPASS')
        allowed = not levels[day] and price[day]['base_restore_allowed'] and not state['risk'] and not ml_active
        deploy = accepted is not None and accepted['quantity'] > 0
        status[day] = dict(new_allowed=bool(allowed or deploy), deploy=deploy, ml=ml_active,
                           trend=state['risk'], weather=levels[day], pending=accepted)
        return accepted

    account = weather_policy.simulate(bars, ends, parameters={'base_target': 1.},
        shock_trigger=.15, shock_cut=.1, trade_start=trade_start,
        borrow=funding * 365.25 / 365, extra_slippage=slippage,
        dividends=dividends, risk_control=apply)
    return account, status


def allocate(units, reserves, opening, notional, weights, blocked, fees):
    values = [u * p + c for u, p, c in zip(units, opening, reserves, strict=True)]
    gross = math.fsum(values)

    def proposed(net):
        next_units, next_cash = [], []
        for u, c, p, current, target, stop in zip(units, reserves, opening, values, weights, blocked, strict=True):
            delta = net * target - current
            if delta >= 0:
                next_units.append(u if stop else u + delta / p)
                next_cash.append(c + delta if stop else c)
            else:
                from_cash = min(c, -delta)
                next_cash.append(c - from_cash)
                next_units.append(max(0., u + (delta + from_cash) / p))
        cost = math.fsum(abs(a - b) * n * fee
                        for a, b, n, fee in zip(next_units, units, notional, fees, strict=True))
        return next_units, next_cash, cost

    low, high = 0., gross
    for _ in range(55):
        net = (low + high) / 2
        _, _, cost = proposed(net)
        if net + cost > gross:
            high = net
        else:
            low = net
    after, cash, cost = proposed((low + high) / 2)
    assert math.isclose(math.fsum(u * p + c for u, p, c in zip(after, opening, cash, strict=True)) + cost,
                        gross, rel_tol=1e-12, abs_tol=1e-12)
    assert all(not stop or new <= old + 1e-12 for stop, new, old in zip(blocked, after, units, strict=True))
    return after, cash, cost


def portfolio_replay(days, sleeves, blocked, deploy, fees):
    units = [w / 3 for w in GOAL for _ in EQUAL]
    reserves = [0.] * 6
    ledger, events = [], []
    for day in days:
        parts = [s[day] for s in sleeves]
        opening, closing, lows, notional = ([p[k] for p in parts]
                                           for k in ('before_open', 'nav', 'low_nav', 'pre_notional'))
        old_units = list(units)
        gross = math.fsum(u * p + c for u, p, c in zip(units, opening, reserves, strict=True))
        costs = {}
        for i in range(3):
            if reserves[i] > 0 and deploy[day][i] and not blocked[day][i]:
                invest = reserves[i] / (1 + fees[i] * notional[i] / opening[i])
                costs['deploy_' + str(i)] = reserves[i] - invest
                units[i] += invest / opening[i]
                reserves[i] = 0.
        values = [u * p + c for u, p, c in zip(units, opening, reserves, strict=True)]
        leg_values = [math.fsum(values[:3]), math.fsum(values[3:])]
        stops = list(blocked[day]) + [False] * 3
        if abs(leg_values[0] / math.fsum(values) - GOAL[0]) > BAND:
            desired = [values[i] / leg_values[i // 3] * GOAL[i // 3] for i in range(6)]
            units, reserves, costs['outer'] = allocate(units, reserves, opening, notional, desired, stops, fees)
        values = [u * p + c for u, p, c in zip(units, opening, reserves, strict=True)]
        total = math.fsum(values)
        for i, span in enumerate((slice(0, 3), slice(3, 6))):
            if max(abs(v / total - GOAL[i] / 3) for v in values[span]) > BAND:
                u, c, cost = allocate(units[span], reserves[span], opening[span], notional[span],
                                       EQUAL, stops[span], fees[span])
                units[span], reserves[span] = u, c
                costs['inner_' + str(i)] = cost
        assert all(not stops[i] or units[i] <= old_units[i] + 1e-12 for i in range(3))
        navs = [u * p + c for u, p, c in zip(units, closing, reserves, strict=True)]
        nav = math.fsum(navs)
        low_nav = min(gross, math.fsum(u * p + c for u, p, c in zip(units, opening, reserves, strict=True)),
                      math.fsum(u * p + c for u, p, c in zip(units, lows, reserves, strict=True)))
        if min(nav, low_nav) <= 0:
            raise ValueError('INDEPENDENT_V2_PORTFOLIO_NONPOSITIVE:' + day)
        ledger.append(dict(date=day, nav=nav, intraday_lower_bound=low_nav,
                           reserve=math.fsum(reserves), sleeve_nav=navs))
        if costs:
            events.append(dict(date=day, costs=costs, reserves=list(reserves)))
    return dict(ledger=ledger, transfers=events, units=units, reserves=reserves)
