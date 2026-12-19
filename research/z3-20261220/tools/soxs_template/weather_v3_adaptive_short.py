"""Minute-aware limit execution for the V3 SOXS short sleeves."""
import inspect
import math

from . import weather_v3_limit_short as prior
from .weather_v2_long_search import local_variant
from .weather_v3_continuous_long import before_fill, funding_timeline


def adaptive_account():
    source = inspect.getsource(prior.short_account)
    left = source.index("        pre_funding, during_funding = ")
    right = source.index("        pending = outstanding", left)
    chronological = """        exact = execution is not None and day >= start and day in funding
        events = execution.settlements('SOXS', day) if exact else ()
        regular_open = execution.opening(day, 'SOXS') if exact else 0
        pre_funding, during_funding = funding.get(day, (0., 0.))
        if previous:
            if day in funding:
                if not exact:
                    cash += shares * pre_funding
            else:
                gap = (dt.date.fromisoformat(day) - dt.date.fromisoformat(previous['date'])).days
                cash += -shares * previous['close'] * borrow * gap / 365.25 - shares * dividends.get(day, 0.)
        old_shares, old_cash = shares, cash
        opening_shares = shares
        before_open = cash - shares * opening
        actual, at_open, minute = 0., False, None
        outstanding = pending
        if pending:
            qty = pending['quantity']
            assert qty >= -shares - 1e-9 and pending['signal_date'] == previous['date']
            extra = extra_slippage + rules['restore_slippage'] * (pending['reason'] in ('RESTORE', 'REGIME_RESTORE'))
            if execution is not None and day >= start:
                candidates = execution.candidates('SOXS', -qty, pending['signal_date'], day)['attempts']
            else:
                price = quotes.get(day, (opening,))[0] * (1-extra if qty>0 else 1+extra)
                candidates = [dict(limit=None, price=price, at_open=True, phase='legacy', minute=None)]
            assert candidates, ('V3_ADAPTIVE_SHORT_EMPTY_PHASES', day)
            stages, fee = [], 0.
            for quote in candidates:
                limit, price, phase = quote['limit'], quote['price'], quote['phase']
                stage = {**quote, 'status': 'MISS'}
                stages.append(stage)
                if price is None:
                    continue
                assert math.isfinite(price) and price > 0
                if limit is not None:
                    assert (price >= limit if qty > 0 else price <= limit)
                minute = quote['minute']
                at_open = quote['at_open']
                if exact:
                    assert isinstance(minute, int) and minute > 0
                    assert (phase == 'pre') == (minute < regular_open)
                    assert not at_open or minute == regular_open
                actual = qty
                fee = abs(qty) * price * (rules['fee_rate'] + (extra if limit is not None else 0.))
                cash += qty * price - fee
                shares = max(0., shares + qty)
                outstanding = None
                stage['status'] = 'FILLED'
                break
            attempts.append(dict(date=day, signal_date=pending['signal_date'],
                                 first_signal=pending.get('first_signal', pending['signal_date']),
                                 asset='SOXS', quantity=-qty, reason=pending['reason'],
                                 limit=limit, price=price, fee=fee, at_open=at_open,
                                 status='FILLED' if actual else 'MISS', phase=phase, minute=minute, stages=stages))
        breadth, macro = feedback
        if breadth['last_day'] is not None:
            breadth['last_order'] = actual
        prior_cover = macro['prior_base_cover'], macro['prior_extra_cover']
        if exact:
            open_funding, during, funding_low = funding_timeline(
                events, regular_open, -old_shares, -shares, minute)
            if minute is not None and minute < regular_open:
                opening_shares = shares
                before_open = cash - shares * opening
            before_open += open_funding
        else:
            during = shares * during_funding
            if actual and not at_open:
                during = min(during, old_shares * during_funding)
            open_funding, funding_low = 0., min(during, 0.)
        nav = cash + during - shares * close
        low = min(nav, before_open, cash + funding_low - shares * bar['high'])
        if actual and not at_open and (not exact or minute >= regular_open):
            low = min(low, old_cash + funding_low - old_shares * bar['high'])
        if exact and actual and minute < regular_open:
            pre_fill_cash = old_cash + old_shares * math.fsum(
                amount for stamp, amount in events if before_fill(stamp, minute))
            # The fill mark is a trade price proxy outside the regular mark window.
            low = min(low, pre_fill_cash - old_shares * price)
        cash += during
        assert before_open > 0, ('LIMIT_SHORT_OPEN_EQUITY', day)
        assert min(nav, low) > 0, ('LIMIT_SHORT_EQUITY', day)
"""
    body = source[:left] + chronological + source[right:]
    before = "pre_notional=old_shares*opening,"
    assert body.count(before) == 1
    body = body.replace(before, "pre_notional=opening_shares*opening,")
    before = "short_shares=shares, close=close, pending=pending))"
    assert body.count(before) == 1
    body = body.replace(before, "short_shares=shares, close=close, pending=pending,\n"
                        "                         funding_before_open=open_funding, funding_cashflow=during))")
    return local_variant(prior.short_account, source, body,
                         {'funding_timeline': funding_timeline, 'before_fill': before_fill})


short_account = adaptive_account()
short_replay = local_variant(prior.short_replay, 'return short_account(', 'return adaptive_account(',
                             {'adaptive_account': short_account})


def check():
    days = ['2026-08-03', '2026-08-04', '2026-08-05']
    bars = [dict(date=d, open=10., high=10., low=10., close=10.) for d in days]
    funding = {d: (7., 8.) for d in days}

    class Execution:
        def candidates(self, asset, quantity, signal, day):
            assert asset == 'SOXS' and quantity == -1. and signal < day
            quote = dict(limit=10., price=None, at_open=False, phase='pre', minute=None)
            if day == days[-1]:
                quote.update(price=10., minute=120_000)
            return {'attempts': [quote, dict(limit=10., price=10. if day == days[-1] else None,
                                            at_open=True, phase='regular', minute=240_000)]}

        def opening(self, day, asset):
            return 240_000

        def settlements(self, asset, day):
            return [(119_999, 1.), (120_059, 2.), (180_011, 4.), (240_001, 8.)]

    def policy(day, close, shares, nav, pending, state):
        if day == days[0]:
            return dict(quantity=1., reason='REFILL', signal_date=day, signal_close=close)
        return pending

    breadth = dict(last_day=None, last_order=0.)
    macro = dict(prior_base_cover=0., prior_extra_cover=0.)
    rows, orders = short_account(bars, [], {}, borrow=0., extra_slippage=0., trade_start=days[0],
        shock_trigger=.15, shock_cut=.1, dividends={}, risk_control=policy, quotes={}, clock='open',
        start=days[0], execution=Execution(), funding=funding,
        relative={d: dict(base_restore_allowed=True) for d in days}, feedback=(breadth, macro))
    assert [o['status'] for o in orders] == ['MISS', 'FILLED']
    assert orders[1]['phase'] == 'pre' and orders[1]['first_signal'] == days[0]
    assert len(orders[1]['stages']) == 1 and not orders[1]['at_open']
    assert rows[1]['funding_cashflow'] == 0. and rows[1]['short_shares'] == 0.
    assert rows[2]['funding_before_open'] == 4. and rows[2]['funding_cashflow'] == 12.
    assert rows[2]['pre_notional'] == 10. and rows[2]['short_shares'] == 1.
    assert math.isclose(rows[2]['nav'] - rows[2]['before_open'], 8.)
