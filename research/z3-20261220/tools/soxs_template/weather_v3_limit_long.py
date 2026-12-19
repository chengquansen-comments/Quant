"""Actual-position DAY-limit execution for the V3 long sleeves."""
import datetime as dt
import math

from . import weather_soxs_long_champion as champion


def decisions(symbol, signals):
    state = cold = None
    weak = False
    result = {}
    month = None
    for i, (day, gauges) in enumerate(signals.items()):
        row = gauges[symbol]
        if row['bull'] and row['relative'] < 0:
            weak = True
        elif month != day[:7] and row['relative'] >= 0:
            weak = False
        month = day[:7]
        previous = state
        state, target, weight = champion.v2.engine.long.long_audit.decision(
            symbol, row, weak, state, cold, i, True)
        recession = row['sahm'] is not None and row['sahm'] >= .5 and not row['above200'] and not row['above50']
        if recession:
            state, target, weight = 'SAHM', None, 0.
        elif target == 'SOXL' and row['bubble']:
            state, target, weight = ('BUBBLE', symbol, .5) if row['above200'] and row['above50'] else ('BUBBLE', None, 0.)
        cold = (i if cold is None or row['flip'] else cold) if target != 'SOXL' else None
        tolerance = .20 if state == previous == 'NORMAL' else .05
        if target == symbol:
            target, weight, tolerance = 'SOXS', -weight / 3, tolerance / 3
        result[day] = state, target, weight, tolerance
    return result


def order(day, previous, cash, quantity, asset, prior, targets, market, execution, fee):
    state, target, weight, tolerance = targets[previous]
    if asset and asset != target:
        return asset, -quantity, state, True
    if target is None:
        return
    mark = market[target][previous]['close']
    nav = prior['nav']
    change = nav * weight / mark - quantity
    if abs(change * mark) < tolerance * nav:
        return
    if (change > 0 and target != 'SOXS') or (change < 0 and target == 'SOXS'):
        limit = execution.limit_price(target, change, previous, day)
        free = nav - abs(quantity) * mark if target == 'SOXS' else cash
        change = math.copysign(min(abs(change), max(0., free) / (limit * (1 + fee))), change)
    if change:
        return target, change, state, False


def sleeve(symbol, targets, market, distributions, carry, funding, execution, fee):
    cash, quantity, asset = 1., 0., None
    previous = None
    ledger, orders = {}, []
    for day, (state, _, _, _) in targets.items():
        wanted = None if previous is None else order(
            day, previous, cash, quantity, asset, ledger[previous], targets, market, execution, fee)
        open_asset, open_quantity = asset, quantity
        if previous is not None:
            gap = (dt.date.fromisoformat(day) - dt.date.fromisoformat(previous)).days
            prior_value = quantity * market[asset][previous]['close'] if asset else 0.
            free = max(0., cash + prior_value) if quantity < 0 else cash
            cash += free * carry[day] * gap / 365
            if asset:
                cash += quantity * distributions[asset].get(day, 0.)
                if quantity < 0 and day < champion.full.FIRST:
                    cash += prior_value * champion.v2.base.FUNDING * gap / 365
                cash -= quantity * funding[asset].get(day, (0., 0.))[0]
        open_mark = market[asset][day]['open'] if asset else 0.
        before_open = cash + quantity * open_mark
        initial_cash = cash
        traded, at_open = False, False
        if wanted:
            route, change, signal, exit_position = wanted
            assert previous < day and asset in (None, route)
            limit, price, at_open = execution(route, change, previous, day)
            cost = 0.
            status = 'MISS'
            if price is not None:
                cost = abs(change) * price * fee
                required = change * price + cost
                adding_short = route == 'SOXS' and change < 0
                can_fund = (abs(change) * price + cost <= cash + 2 * quantity * price + 1e-10
                            if adding_short else required <= cash + 1e-10)
                if can_fund:
                    cash -= required
                    quantity = 0. if exit_position else quantity + change
                    asset = route if quantity else None
                    traded, status = True, 'FILLED'
                else:
                    cost, status = 0., 'CASH_BLOCKED'
            orders.append(dict(leg='long', gauge=symbol, date=day, signal_date=previous, asset=route,
                               signed_quantity=change, limit=limit, price=price if traded else None,
                               fee=cost, at_open=at_open if traded else False, status=status, state=signal,
                               reason='SWITCH_EXIT' if exit_position else 'TARGET'))

        old_funding = -open_quantity * funding[open_asset].get(day, (0., 0.))[1] if open_asset else 0.
        new_funding = -quantity * funding[asset].get(day, (0., 0.))[1] if asset else 0.
        during = min(old_funding, new_funding) if traded and not at_open else new_funding
        close_mark = market[asset][day]['close'] if asset else 0.
        nav = cash + during + quantity * close_mark
        adverse = market[asset][day]['high' if quantity < 0 else 'low'] if asset else 0.
        low = min(before_open, nav, cash + min(0., during) + quantity * adverse)
        if traded and not at_open and open_asset:
            old_adverse = market[open_asset][day]['high' if open_quantity < 0 else 'low']
            low = min(low, initial_cash + min(0., during) + open_quantity * old_adverse)
        cash += during
        if not all(math.isfinite(x) and x > 0 for x in (before_open, low, nav)):
            raise ValueError(f'V3_LIMIT_LONG_EQUITY:{symbol}:{day}')
        assert (quantity <= 0 if asset == 'SOXS' else quantity >= 0)
        ledger[day] = dict(nav=nav, before_open=before_open, low_nav=low,
                           pre_notional=abs(open_quantity) * open_mark, asset=asset,
                           logical_asset=symbol if asset == 'SOXS' else asset,
                           quantity=abs(quantity), signed_quantity=quantity, cash=cash, state=state,
                           close_mark=close_mark, open_mark=open_mark, open_asset=open_asset,
                           open_signed_quantity=open_quantity)
        previous = day
    return dict(ledger=ledger, fills=[r for r in orders if r['status']=='FILLED'], execution_orders=orders)


def long_replay(bundle, scenario, execution):
    neutral, slip, cash_yield = champion.v2.base.SCENARIOS[scenario]
    days = bundle['sample']
    signals = {d: bundle['signals'][d] for d in days}
    market = {'SOXS': bundle['etf_soxs'], 'SOXL': bundle['etf_soxl'], 'SPY': bundle['market']['SPY']}
    market = {s: {**etf, **bundle['native_marks'][s]} for s, etf in market.items()}
    etf_dividends = {**bundle['etf_dividends'], 'SPY': bundle['distributions']['SPY']}
    distributions = {s: {d: x for d, x in etf_dividends[s].items() if d < champion.full.FIRST}
                     for s in market}
    if not neutral:
        distributions['SOXS'] = {}
    carry = {d: bundle['carry'][d] if cash_yield and d < champion.full.FIRST else 0. for d in days}
    gauges = champion.v2.three.SYMBOLS
    new_long = {s: sleeve(s, decisions(s, signals), market, distributions, carry, bundle['native_funding'],
                          execution, champion.v2.base.SPOT_FEE + slip) for s in gauges}
    return dict(new_long=new_long, execution_orders=[r for s in gauges for r in new_long[s]['execution_orders']])


def check():
    days = ['2020-01-0' + str(i) for i in range(1, 8)]
    marks = {a: dict.fromkeys(days, dict(open=10., high=10., low=10., close=10.)) for a in ('SOXS', 'SOXL')}

    class Execution:
        def limit_price(self, asset, quantity, signal, day):
            assert signal < day
            return 10.

        def __call__(self, asset, quantity, signal, day):
            limit = self.limit_price(asset, quantity, signal, day)
            return limit, None if day in (days[1], days[4]) else limit, True

    targets = {d: ('DEFENSE', 'SOXS', -.3, .05) if i < 3 else ('ATTACK', 'SOXL', .9, .05)
               for i, d in enumerate(days)}
    book = sleeve('SOXX', targets, marks, {a: {} for a in marks}, dict.fromkeys(days, 0.),
                  {a: {} for a in marks}, Execution(), .001)
    rows, orders = book['ledger'], book['execution_orders']
    assert [o['status'] for o in orders] == ['MISS', 'FILLED', 'MISS', 'FILLED', 'FILLED']
    assert orders[2]['signed_quantity'] > 0 and orders[2]['date'] == days[4]
    assert orders[3]['signed_quantity'] == orders[2]['signed_quantity']
    assert rows[days[5]]['asset'] is None and rows[days[6]]['asset'] == 'SOXL'
    assert orders[4]['signal_date'] == days[5]
