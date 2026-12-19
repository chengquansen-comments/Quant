"""Isolated portfolio exposure and completed-close execution replays."""
import datetime as dt
import math
from types import FunctionType, SimpleNamespace

from . import engine as original_short, research, weather_independent_v2 as v2
from .decade_study import START
from .weather_soxlb_leg_mix import FUNDING

CAP = 3.


def price_at(market, quotes, asset, day, field):
    quote = quotes.get(asset, {}).get(day)
    if quote is not None:
        return quote[0], 'binance'
    return market[asset][day][field], f'etf_{field}'


def short_account(bars, ends, parameters, *, borrow, extra_slippage, trade_start,
                  shock_trigger, shock_cut, dividends, risk_control, quotes, clock, start):
    decide = research.decider(parameters)
    rules = original_short.RULES
    cash, shares = rules['initial_equity'], 0.
    state, pending, prior = original_short.initial_state(), None, None
    weeks, rows, fills = [], [], []
    last_shock = -5

    def fill(order, mark, source):
        nonlocal cash, shares
        quantity = order['quantity']
        assert -shares - 1e-9 <= quantity
        restore = order['reason'] in ('RESTORE', 'REGIME_RESTORE')
        slip = extra_slippage + rules['restore_slippage'] * restore
        execution = mark * (1 - slip if quantity > 0 else 1 + slip)
        fee = abs(quantity) * execution * rules['fee_rate']
        cash += quantity * execution - fee
        shares = max(0., shares + quantity)
        fills.append(dict(order, date=day, source=source, price=execution, fee=fee))

    for i, bar in enumerate(bars):
        day, close, opening = bar['date'], bar['close'], bar['open']
        if prior:
            gap = (dt.date.fromisoformat(day) - dt.date.fromisoformat(prior['date'])).days
            cash += -shares * prior['close'] * borrow * gap / 365.25 - shares * dividends.get(day, 0.)
        open_nav = cash - shares * opening
        assert open_nav > 0, ('SHORT_OPEN', day)
        immediate = clock == 'close' and day >= start
        default = close if immediate else opening
        execution, source = quotes.get(day, (default,))[0], 'binance' if day in quotes else 'etf_' + ('close' if immediate else 'open')
        pre_trade = cash - shares * execution
        pre_notional = shares * execution
        if pending:
            # The first scored close-clock session inherits the warmup order at its open.
            fill(pending, opening if immediate else execution, 'etf_open' if immediate else source)
            pending = None
        if not immediate:
            post_trade = cash - shares * execution
            post_notional = shares * execution
        before_close = cash - shares * close
        low_nav = cash - shares * bar['high']
        assert min(before_close, low_nav, cash - shares * opening) > 0, ('SHORT_INTRADAY', day)
        if day in ends:
            weeks.append(close)
            if len(weeks) >= 8 and day >= trade_start:
                intent = decide(weeks, shares, before_close, state)
                state = intent['state']
                if intent['quantity']:
                    pending = {**{k:v for k,v in intent.items() if k != 'state'}, 'signal_date':day}
        if shares and prior and i-last_shock >= 5 and close/prior['close']-1 >= shock_trigger-1e-12:
            quantity = -shares * shock_cut
            if not pending or quantity < pending['quantity']:
                pending = dict(quantity=quantity, reason='DAILY_SHOCK_PROTECTION', signal_close=close, signal_date=day)
            last_shock = i
        if day >= trade_start:
            pending = risk_control(day, close, shares, before_close, pending, state)
        if immediate:
            pre_trade, pre_notional = cash-shares*execution, shares*execution
            if pending:
                fill(pending, execution, source)
                pending = None
            post_trade, post_notional = cash-shares*execution, shares*execution
        nav = cash - shares * close
        assert min(nav, pre_trade, post_trade) > 0, ('SHORT_EQUITY', day)
        rows.append(dict(date=day, nav=nav, open_nav=open_nav, low_nav=low_nav,
                         pre_trade=pre_trade, pre_notional=pre_notional, post_trade=post_trade,
                         post_notional=post_notional, risk_notional=3*post_notional))
        prior = bar
    return dict(ledger=rows, fills=fills)


def short_replay(bundle, asset, dividends, slippage, quotes, clock):
    # Inject only the execution account into an isolated copy of the frozen function.
    # The underlying weather, foundation and ML controllers retain their original globals.
    def simulate(*args, **kwargs):
        return short_account(*args, **kwargs, quotes=quotes, clock=clock, start=bundle['start'])

    policy = SimpleNamespace(simulate=simulate, foundation_controller=v2.weather_policy.foundation_controller,
                             ml_controller=v2.weather_policy.ml_controller)
    run = FunctionType(v2.short_replay.__code__, {**v2.short_replay.__globals__, 'weather_policy': policy})
    return run(bundle['bars'], bundle['ends'], bundle['relative'], dividends, bundle['forecasts'],
               bundle['schedules'][asset][1], FUNDING, slippage, START)


def long_replay(gauge, bundle, carry, fee, quotes, clock):
    market, distributions, signals = (bundle[k] for k in ('market','distributions','signals'))
    execution_market = bundle.get('execution_market', market)
    cash, quantity = 1., 0.
    asset = state = cold = pending = None
    weak = False
    rows, fills = {}, []
    for i, day in enumerate(bundle['sample']):
        previous_day = bundle['previous'][day]
        if i:
            gap = (dt.date.fromisoformat(day)-dt.date.fromisoformat(previous_day)).days
            cash *= 1 + carry[day] * gap / 365
        if asset:
            cash += quantity * distributions[asset].get(day, 0.)
        opening = cash + quantity * market[asset][day]['open'] if asset else cash
        field = 'close' if clock == 'close' else 'open'

        def equity_at_trade():
            held = quantity * price_at(execution_market, quotes, asset, day, field)[0] if asset else 0.
            return cash + held, held

        def trade(order, pre_nav):
            nonlocal cash, asset, quantity
            name, target, weight, signal_day, tolerance = order
            if asset and asset != target:
                price, source = price_at(execution_market, quotes, asset, day, field)
                amount = quantity * price
                fills.append(dict(date=day, signal_date=signal_day, asset=asset, amount=-amount, source=source))
                cash += amount * (1-fee)
                asset, quantity = None, 0.
                if clock == 'open':
                    return
                pre_nav = cash
            if target:
                price, source = price_at(execution_market, quotes, target, day, field)
                amount = pre_nav * weight - quantity * price
                if abs(amount) >= tolerance * pre_nav:
                    if amount > 0:
                        amount = min(amount, max(0., cash)/(1+fee))
                    cash -= amount + abs(amount)*fee
                    quantity += amount/price
                    asset = target
                    fills.append(dict(date=day, signal_date=signal_day, asset=asset, amount=amount, source=source))

        pre_trade, pre_notional = equity_at_trade()
        if clock == 'open' and pending:
            trade(pending, pre_trade)
        low = cash + quantity * market[asset][day]['low'] if asset else cash
        row = signals[day][gauge]
        if row['bull'] and row['relative'] < 0:
            weak = True
        elif (not i or day[:7] != previous_day[:7]) and row['relative'] >= 0:
            weak = False
        previous = state
        state, target, weight = v2.long.long_audit.decision(gauge, row, weak, state, cold, i, True)
        recession = row['sahm'] is not None and row['sahm'] >= .5 and not row['above200'] and not row['above50']
        if recession:
            state, target, weight = 'SAHM', None, 0.
        elif target == 'SOXL' and row['bubble']:
            state, target, weight = ('BUBBLE', gauge, .5) if row['above200'] and row['above50'] else ('BUBBLE', None, 0.)
        cold = (i if cold is None or row['flip'] else cold) if target != 'SOXL' else None
        pending = (state, target, weight, day, .20 if state == previous == 'NORMAL' else .05)
        if clock == 'close':
            trade(pending, pre_trade)
        post_trade, post_notional = equity_at_trade()
        nav = cash + quantity * market[asset][day]['close'] if asset else cash
        assert min(nav, low, opening, pre_trade, post_trade) > 0 and cash >= -1e-10 and quantity >= 0, ('LONG_EQUITY', gauge, day)
        beta = 3. if asset == 'SOXL' else 0. if asset in ('SPY', None) else 1.
        rows[day] = dict(nav=nav, open_nav=opening, low_nav=low, pre_trade=pre_trade, pre_notional=pre_notional,
                         post_trade=post_trade, post_notional=post_notional, risk_notional=beta*post_notional, asset=asset)
    return rows, fills


def limit_short(units, reserves, parts, fees, before, mode):
    value = math.fsum(u*r['post_trade']+c for u,r,c in zip(units,parts,reserves,strict=True))
    risk = math.fsum(u*r['risk_notional'] for u,r in zip(units,parts,strict=True))
    if not mode or risk <= CAP * value + 1e-12:
        return None
    notionals = [units[i]*parts[i]['post_notional'] for i in range(3)]
    available = [n if mode=='trim' else max(0.,n-before[i]) for i,n in enumerate(notionals)]
    excess = (risk-CAP*value)/(3.-CAP*fees[0])
    total = math.fsum(available)
    covered = min(total, excess)
    for i, room in enumerate(available):
        if room:
            amount = covered * room/total
            assert amount <= notionals[i]+1e-12
            removed = units[i]*min(1.,amount/notionals[i])
            reserves[i] += removed*parts[i]['post_trade'] - amount*fees[i]
            units[i] -= removed
            assert reserves[i]>=-1e-12
    after = (risk-3*covered)/(value-covered*fees[0])
    actual = math.fsum(u*r['risk_notional'] for u,r in zip(units,parts,strict=True))
    actual_nav = math.fsum(u*r['post_trade']+c for u,r,c in zip(units,parts,reserves,strict=True))
    assert math.isclose(actual/actual_nav, after, abs_tol=1e-10)
    if mode == 'trim':
        assert after <= CAP+1e-10
    return dict(before=risk/value, after=after, covered=covered, covered_weight=covered/value, fee=covered*fees[0])


def portfolio(days, parts, blocked, deploy, fees, clock, mode):
    units = [weight/3 for weight in v2.GOAL for _ in range(3)]
    reserves = [0.]*6
    ledger, caps, transfers = [], [], []
    for day in days:
        rows = [part[day] for part in parts]
        old_units, old_reserve = list(units), math.fsum(reserves)
        opening, closing, lows, notional = ([r[k] for r in rows] for k in ('pre_trade','nav','low_nav','pre_notional'))
        gross = math.fsum(u*p+c for u,p,c in zip(units,opening,reserves,strict=True))
        costs = {}
        for i in range(3):
            if reserves[i] > 0 and deploy[day][i] and not blocked[day][i]:
                invest = reserves[i]/(1+fees[i]*notional[i]/opening[i])
                costs['deploy_'+str(i)] = reserves[i]-invest
                units[i] += invest/opening[i]
                reserves[i] = 0.
        values = [u*p+c for u,p,c in zip(units,opening,reserves,strict=True)]
        legs = [math.fsum(values[:3]),math.fsum(values[3:])]
        stops = list(blocked[day])+[False]*3
        if abs(legs[0]/math.fsum(values)-v2.GOAL[0]) > v2.BAND:
            desired = [values[i]/legs[i//3]*v2.GOAL[i//3] for i in range(6)]
            units,reserves,costs['outer'] = v2.allocate(units,reserves,opening,notional,desired,stops,fees)
        values = [u*p+c for u,p,c in zip(units,opening,reserves,strict=True)]
        total = math.fsum(values)
        for i, span in enumerate((slice(0,3),slice(3,6))):
            if max(abs(v/total-v2.GOAL[i]/3) for v in values[span]) > v2.BAND:
                units[span], reserves[span], costs['inner_'+str(i)] = v2.allocate(
                    units[span],reserves[span],opening[span],notional[span],v2.EQUAL,stops[span],fees[span])
        event = limit_short(units, reserves, rows, fees, [u*n for u,n in zip(old_units,notional)], mode)
        if event:
            caps.append(dict(date=day,**event))
        assert all(not stops[i] or units[i]<=old_units[i]+1e-12 for i in range(3))
        navs = [u*p+c for u,p,c in zip(units,closing,reserves,strict=True)]
        nav = math.fsum(navs)
        reserve = math.fsum(reserves)
        if clock == 'close':
            low = min(gross, nav, math.fsum(u*l for u,l in zip(old_units,lows,strict=True))+old_reserve,
                      math.fsum(u*r['open_nav'] for u,r in zip(old_units,rows,strict=True))+old_reserve)
        else:
            # For a cap fill, the cut equity is cash before the intraday range is marked.
            low = min(gross, math.fsum(u*p+c for u,p,c in zip(units,opening,reserves,strict=True)),
                      math.fsum(u*p+c for u,p,c in zip(units,lows,reserves,strict=True)), nav)
        assert min(nav,low)>0, ('PORTFOLIO_EQUITY',day)
        ledger.append(dict(date=day,nav=nav,intraday_lower_bound=low,reserve=reserve,sleeve_nav=navs))
        if costs:
            transfers.append(dict(date=day,costs=costs,reserves=list(reserves)))
    return dict(ledger=ledger, caps=caps, transfers=transfers)
