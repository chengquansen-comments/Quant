"""SOXS limit execution with the frozen V3 short decision controllers."""
import datetime as dt
import inspect
import math
from types import FunctionType, SimpleNamespace

from . import weather_leg_reset3_champion as champion
from . import weather_v2_execution as model


def choose(pending, candidate):
    if pending and pending['quantity'] < 0 and candidate['quantity'] > pending['quantity']:
        return pending
    return candidate


def short_account(bars, ends, parameters, *, borrow, extra_slippage, trade_start, shock_trigger, shock_cut,
                  dividends, risk_control, quotes, clock, start, execution, funding, relative, feedback):
    assert clock == 'open'
    rules = model.original_short.RULES
    decide = model.research.decider(parameters)
    cash, shares = rules['initial_equity'], 0.
    state = model.original_short.initial_state()
    pending = previous = None
    weeks, rows, attempts = [], [], []
    last_shock = -5
    for index, bar in enumerate(bars):
        day, close, opening = bar['date'], bar['close'], bar['open']
        pre_funding, during_funding = funding.get(day, (0., 0.))
        if previous:
            if day in funding:
                cash += shares * pre_funding
            else:
                gap = (dt.date.fromisoformat(day) - dt.date.fromisoformat(previous['date'])).days
                cash += -shares * previous['close'] * borrow * gap / 365.25 - shares * dividends.get(day, 0.)
        old_shares, old_cash = shares, cash
        before_open = cash - shares * opening
        assert before_open > 0, ('LIMIT_SHORT_OPEN_EQUITY', day)
        actual = 0.
        at_open = False
        outstanding = pending
        if pending:
            qty = pending['quantity']
            assert qty >= -shares - 1e-9 and pending['signal_date'] == previous['date']
            extra = extra_slippage + rules['restore_slippage'] * (pending['reason'] in ('RESTORE', 'REGIME_RESTORE'))
            if execution is not None and day >= start:
                limit, price, at_open = execution('SOXS', -qty, pending['signal_date'], day)
            else:
                limit, price, at_open = None, quotes.get(day, (opening,))[0] * (1-extra if qty>0 else 1+extra), True
            fee = 0.
            if price is not None:
                assert math.isfinite(price) and price > 0
                if limit is not None:
                    assert (price >= limit if qty > 0 else price <= limit)
                actual = qty
                fee = abs(qty) * price * (rules['fee_rate'] + (extra if limit is not None else 0.))
                cash += qty * price - fee
                shares = max(0., shares + qty)
                outstanding = None
            attempts.append(dict(date=day, signal_date=pending['signal_date'],
                                 first_signal=pending.get('first_signal', pending['signal_date']),
                                 asset='SOXS', quantity=-qty, reason=pending['reason'],
                                 limit=limit, price=price, fee=fee, at_open=at_open))
        breadth, macro = feedback
        if breadth['last_day'] is not None:
            breadth['last_order'] = actual
        prior_cover = macro['prior_base_cover'], macro['prior_extra_cover']
        during = shares * during_funding
        if actual and not at_open:
            # shortcut: unknown fill order around the funding timestamp, use worse inventory until minute matching exists.
            during = min(during, old_shares * during_funding)
        before_funding_cash = cash
        cash += during
        nav = cash - shares * close
        low = min(cash, before_funding_cash) - shares * bar['high']
        if actual and not at_open:
            low = min(low, old_cash - old_shares * bar['high'])
        assert min(nav, low, cash - shares * opening) > 0, ('LIMIT_SHORT_EQUITY', day)
        pending = outstanding
        if day in ends:
            weeks.append(close)
            if len(weeks) >= 8 and day >= trade_start:
                intent = decide(weeks, shares, nav, state)
                state = intent['state']
                if intent['quantity']:
                    pending = choose(pending, {**{k:v for k,v in intent.items() if k!='state'}, 'signal_date':day})
        if shares and previous and index - last_shock >= 5 and close / previous['close'] - 1 >= shock_trigger - 1e-12:
            qty = -shares * shock_cut
            if not pending or qty < pending['quantity']:
                pending = dict(quantity=qty, reason='DAILY_SHOCK_PROTECTION', signal_close=close, signal_date=day)
            last_shock = index
        if day >= trade_start:
            if (pending is outstanding and pending and pending['quantity'] > 0
                    and (state['risk'] or not relative[day]['base_restore_allowed'])):
                pending = None
            pending = risk_control(day, close, shares, nav, pending, state)
        if pending and pending['signal_date'] != day:
            if pending is outstanding and pending['reason'] == 'MACRO_COVER':
                macro['prior_base_cover'], macro['prior_extra_cover'] = prior_cover
            pending = {**pending, 'first_signal':pending.get('first_signal', pending['signal_date']),
                       'signal_date':day, 'signal_close':close}
        rows.append(dict(date=day, nav=nav, before_open=before_open, low_nav=low, pre_notional=old_shares*opening,
                         short_shares=shares, close=close, pending=pending))
        previous = bar
    return rows, attempts


def short_replay(bundle, scenario, execution):
    v2 = champion.v2
    neutral, slip, _ = v2.base.SCENARIOS[scenario]
    marks = bundle['native_marks']['SOXS']
    trades = bundle['native_trades']['SOXS']
    funding = bundle['native_funding']['SOXS']
    dividends = {d:x for d,x in bundle['dividends']['SOXS'].items()
                 if neutral and d < champion.full.FIRST}
    bars = [dict(r, **marks[r['date']]) if r['date'] in marks else r for r in bundle['bars']]
    results, native_status, execution_orders, positions = [], {}, {}, {}
    policy = model.v2.weather_policy
    previous = bundle['previous']
    sample = set(bundle['sample'])
    for gauge in v2.three.SYMBOLS:
        feedback = []

        def ml(*args):
            controller = policy.ml_controller(*args)
            # The existing breadth policy expects the immediately preceding order to fill.
            breadth = inspect.getclosurevars(controller).nonlocals['base']
            internals = inspect.getclosurevars(breadth).nonlocals
            feedback.extend((internals['state'], inspect.getclosurevars(internals['base']).nonlocals['state']))
            return controller

        def account(*args, **kwargs):
            return short_account(*args, **kwargs, funding=funding, relative=bundle['relative'],
                                 execution=execution, feedback=feedback)

        isolated = SimpleNamespace(short_replay=model.v2.short_replay,
            weather_policy=SimpleNamespace(foundation_controller=policy.foundation_controller, ml_controller=ml))
        original = model.short_replay
        run = FunctionType(original.__code__, {**original.__globals__, 'v2':isolated, 'short_account':account})
        (rows, attempts), status = run({**bundle, 'bars':bars}, gauge, dividends, slip,
                                       {d:(p,) for d,p in trades.items()}, 'open')
        seed = next(r['nav'] for r in reversed(rows) if r['date'] < bundle['start'])
        results.append({r['date']:{k:r[k]/seed for k in ('nav','before_open','low_nav','pre_notional')}
                        for r in rows if r['date'] in sample})
        positions[gauge] = {r['date']:dict(quantity=-r['short_shares']/seed, mark=r['close'])
                            for r in rows if r['date'] in sample}
        for decision in status.values():
            decision['close_new_allowed'] = decision['new_allowed']
        if execution is not None:
            opened = {r['date'] for r in attempts if r['price'] is not None and r['quantity'] < 0 and r['at_open']}
            for day in bundle['sample']:
                decision = status[previous[day]]
                if decision['deploy'] and day not in opened:
                    decision['deploy'] = False
                    decision['new_allowed'] = (not decision['weather'] and not decision['trend'] and not decision['ml']
                                               and bundle['relative'][previous[day]]['base_restore_allowed'])
            for row in rows:
                if row['date'] in status:
                    status[row['date']]['pending'] = row['pending']
        native_status[gauge] = status
        execution_orders[gauge] = [r for r in attempts if r['date'] in sample]
    return dict(short_series=results, native_status=native_status, execution_orders=execution_orders, positions=positions)
