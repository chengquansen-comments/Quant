"""V3 long sleeves with partial fills and timestamped funding."""
import datetime as dt
import math

from . import weather_v3_limit_long as prior
from .weather_v2_long_search import local_variant
from .weather_v3_continuous_long import before_fill


EPS = 1e-12


def retry(day, previous, cash, quantity, asset, last, targets, market, execution, fee, residual):
    wanted = prior.order(day, previous, cash, quantity, asset, last, targets, market, execution, fee)
    if wanted or not residual:
        return wanted
    state, target, weight, _ = targets[previous]
    route, remaining = residual
    if target != route or asset not in (None, route):
        return None
    mark = market[target][previous]['close']
    delta = last['nav'] * weight / mark - quantity
    if delta * remaining <= 0.:
        return None
    change = math.copysign(min(abs(delta), abs(remaining)), delta)
    if (change > 0. and route != 'SOXS') or (change < 0. and route == 'SOXS'):
        free = last['nav'] - abs(quantity) * mark if route == 'SOXS' else cash
        cap = max(0., free) / (execution.limit_price(route, change, previous, day) * (1 + fee))
        change = math.copysign(min(abs(change), cap), change)
    return (route, change, state, False) if abs(change) > EPS else None


def funding_totals(events, filled, opening, initial_quantity):
    opening_cash = total = trough = 0.
    for timestamp, amount in events:
        quantity = initial_quantity + math.fsum(
            f['signed_quantity'] for f in filled if not before_fill(timestamp, f['minute']))
        total -= quantity * amount
        if timestamp < opening:
            opening_cash = total
        trough = min(trough, total)
    return opening_cash, total, trough


def transact(symbol, day, signal_day, wanted, cash, quantity, events, execution, fee, exact):
    route, change, signal, exit_position = wanted
    assert signal_day < day and change
    reducing = quantity * change < 0.
    quotes = execution.slices(route, change, signal_day, day, role='long', gauge=symbol, reducing=reducing)
    filled, rejected = [], []
    initial_cash, initial_quantity = cash, quantity
    for quote in quotes['fills']:
        amount, price, minute = quote['signed_quantity'], quote['price'], quote['minute']
        assert amount * change > 0. and math.isfinite(price) and price > 0.
        assert not exact or (type(minute) is int and minute > 0)
        assert not (exact and filled) or minute >= filled[-1]['minute']
        assert abs(quantity + amount - initial_quantity) <= abs(change) * (1 + EPS) + EPS
        due = [event for event in events if before_fill(event[0], minute)]
        accrued = funding_totals(due, filled, 0, initial_quantity)[1]
        cost = abs(amount) * price * fee
        required = amount * price + cost
        collateral = cash + accrued + 2 * quantity * price if route == 'SOXS' and amount < 0. else cash + accrued
        spend = abs(amount) * price + cost if route == 'SOXS' and amount < 0. else required
        order = {**quote, 'fee': cost}
        if spend > collateral + 1e-10:
            rejected.append({**order, 'status': 'CASH_BLOCKED'})
            release = getattr(execution, 'release_fill', None)
            if release is not None:
                release(quote)
            continue
        cash -= required
        quantity += amount
        filled.append({**order, 'cash_delta': -required, 'status': 'FILLED'})

    done = math.fsum(f['signed_quantity'] for f in filled)
    left = change - done
    status = 'PARTIAL' if filled and abs(left) > EPS else (
        'FILLED' if filled else ('CASH_BLOCKED' if rejected else 'MISS'))
    if abs(quantity) <= EPS:
        quantity = 0.
    phases = {f['phase'] for f in filled}
    assert math.isclose(cash, initial_cash + math.fsum(r['cash_delta'] for r in filled), abs_tol=1e-10)
    return cash, quantity, dict(date=day, signal_date=signal_day, leg='long', asset=route,
        signed_quantity=change, filled_quantity=done, remaining=left, status=status, state=signal,
        price=(math.fsum(f['signed_quantity'] * f['price'] for f in filled) / done if done else None),
        at_open=any(f['at_open'] and f['phase'] in ('regular', 'legacy') for f in filled),
        phase='mixed' if len(phases) > 1 else next(iter(phases), None), minute=filled[0]['minute'] if filled else None,
        limit=execution.limit_price(route, change, signal_day, day), reducing=reducing,
        fee=math.fsum(f['fee'] for f in filled), fills=filled,
        stages=quotes.get('attempts', []), cash_blocked=rejected,
        reason='SWITCH_EXIT' if exit_position else 'TARGET')


def sleeve(symbol, targets, market, distributions, carry, funding, execution, fee):
    cash, quantity, asset = 1., 0., None
    previous = residual = None
    rows, orders, fills = {}, [], []
    for day, (state, _, _, _) in targets.items():
        outstanding = residual
        wanted = None if previous is None else retry(
            day, previous, cash, quantity, asset, rows[previous], targets, market, execution, fee, outstanding)
        residual = None
        initial_quantity = quantity
        if previous is not None:
            gap = (dt.date.fromisoformat(day) - dt.date.fromisoformat(previous)).days
            prior_value = quantity * market[asset][previous]['close'] if asset else 0.
            free = max(0., cash + prior_value) if quantity < 0 else cash
            cash += free * carry[day] * gap / 365
            if asset:
                cash += quantity * distributions[asset].get(day, 0.)
                if day < prior.champion.full.FIRST:
                    if quantity < 0:
                        cash += prior_value * prior.champion.v2.base.FUNDING * gap / 365
                    cash -= quantity * funding[asset].get(day, (0., 0.))[0]
        initial_cash = cash
        route = asset or (wanted[0] if wanted else None)
        exact = route is not None and day >= prior.champion.full.FIRST
        events = execution.settlements(route, day) if exact else ()
        opening = execution.opening(day, route) if exact else 0
        today = []
        if wanted:
            assert wanted[0] == route
            cash, quantity, record = transact(symbol, day, previous, wanted, cash, quantity, events, execution, fee, exact)
            orders.append({**record, 'gauge': symbol})
            today = record['fills']
            fills.extend({**f, 'date': day, 'signal_date': previous, 'asset': route, 'gauge': symbol} for f in today)
            if record['status'] == 'PARTIAL':
                residual = route, record['remaining']
            elif not today and outstanding and outstanding[0] == route and outstanding[1] * wanted[1] > 0.:
                residual = route, math.copysign(min(abs(outstanding[1]), abs(wanted[1])), wanted[1])

        pre, during, funding_low = funding_totals(events, today, opening, initial_quantity)
        early = [f for f in today if exact and f['minute'] < opening]
        open_quantity = initial_quantity + math.fsum(f['signed_quantity'] for f in early)
        open_asset = route if abs(open_quantity) > EPS else None
        open_mark = market[route][day]['open'] if open_asset else 0.
        open_cash = initial_cash + math.fsum(f['cash_delta'] for f in early)
        before_open = open_cash + pre + open_quantity * open_mark
        asset = route if quantity else None
        close_mark = market[route][day]['close'] if asset else 0.
        nav = cash + during + quantity * close_mark
        low = min(before_open, nav)
        if route:
            bar = market[route][day]
            risk_quantity, risk_cash = open_quantity, open_cash
            for f in today[len(early):]:
                if not f['at_open'] and risk_quantity:
                    low = min(low, risk_cash + funding_low + risk_quantity * bar['high' if risk_quantity < 0 else 'low'])
                risk_quantity += f['signed_quantity']
                risk_cash += f['cash_delta']
            low = min(low, risk_cash + funding_low + risk_quantity * bar['high' if risk_quantity < 0 else 'low'])
        cash += during
        if not all(math.isfinite(v) and v > 0. for v in (nav, low, before_open)):
            raise ValueError(f'V3_PARTIAL_LONG_EQUITY:{symbol}:{day}')
        assert (quantity <= 0. if asset == 'SOXS' else quantity >= 0.)
        rows[day] = dict(nav=nav, low_nav=low, before_open=before_open, pre_notional=abs(open_quantity) * open_mark,
            open_asset=open_asset, open_signed_quantity=open_quantity, open_mark=open_mark, asset=asset,
            logical_asset=symbol if asset == 'SOXS' else asset, cash=cash, quantity=abs(quantity),
            signed_quantity=quantity, close_mark=close_mark, state=state,
            funding_before_open=pre, funding_cashflow=during)
        previous = day
    return dict(ledger=rows, fills=fills, execution_orders=orders)


long_replay = local_variant(prior.long_replay, 's: sleeve(', 's: partial_sleeve(', {'partial_sleeve': sleeve})


def check():
    days = ['2026-08-03', '2026-08-04', '2026-08-05', '2026-08-06', '2026-08-07']
    market = {s: dict.fromkeys(days, dict(open=10., high=10., low=10., close=10.)) for s in ('SOXS', 'SOXL')}
    targets = {d: ('DEFENSE', 'SOXS', -.30, .10) if i == 0 else ('DEFENSE', 'SOXS', -.18, .10)
               for i, d in enumerate(days)}

    class Execution:
        def limit_price(self, asset, quantity, previous, day):
            return 10.

        def opening(self, day, asset):
            return 240_000

        def settlements(self, asset, day):
            return [(120_001, 1.), (180_001, 1.), (240_001, 1.)] if day == days[2] else ()

        def __init__(self, miss_retry=False):
            self.miss_retry = miss_retry

        def slices(self, asset, change, previous, day, role, gauge, reducing):
            assert role == 'long' and gauge == 'SOXX' and day > previous
            assert reducing == (asset == 'SOXS' and change > 0.)
            if self.miss_retry and day == days[3]:
                return {'fills': []}
            partial = day == days[2]
            amount = change / 2 if partial else change
            return {'fills': [dict(signed_quantity=amount, price=10., limit=10., phase='pre' if partial else 'regular',
                                   minute=120_000 if partial else 240_000, at_open=not partial)]}

    def replay(path, *, miss_retry=False):
        return sleeve('SOXX', path, market, {s: {} for s in market}, dict.fromkeys(days, 0.),
                      {s: {} for s in market}, Execution(miss_retry), 0.)

    result = replay(targets)
    row = result['ledger'][days[2]]
    retry_order = next(o for o in result['execution_orders'] if o['date'] == days[3])
    assert result['execution_orders'][1]['status'] == 'PARTIAL'
    assert math.isclose(row['open_signed_quantity'], -.024)
    assert math.isclose(row['funding_cashflow'], .078)
    assert retry_order['signed_quantity'] < .01 and retry_order['status'] == 'FILLED'
    assert [o['status'] for o in replay(targets, miss_retry=True)['execution_orders']][-2:] == ['MISS', 'FILLED']
    switched = replay({d: targets[d] if i == 0 else ('ATTACK', 'SOXL', .80, .10) for i, d in enumerate(days)})
    assert switched['ledger'][days[2]]['asset'] == 'SOXS'
    assert switched['ledger'][days[3]]['asset'] is None
    assert switched['ledger'][days[4]]['asset'] == 'SOXL'
