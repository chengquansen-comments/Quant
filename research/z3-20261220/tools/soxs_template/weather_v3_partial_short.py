"""Partial native limit fills with actual V3 short inventory feedback."""
import inspect
import math

from . import weather_v3_limit_short as prior
from .weather_v2_long_search import local_variant


MINUTE = 60_000


def timed_book(cash, shares, fills, settlements, opening, mark, adverse):
    """Apply settlement before trades in the same minute."""
    events = [(opening, -1, None)]
    events.extend((stamp, 0, payment) for stamp, payment in settlements)
    events.extend((r['minute'], 1, r) for r in fills)
    events.sort(key=lambda x: (x[0]//MINUTE, x[1], x[0]))
    funding_cashflow = funding_before_open = 0.
    low = math.inf
    equity_at_open = opening_shares = None
    opening_fills = sum(bool(r['at_open']) for r in fills)
    for stamp, kind, value in events:
        if kind == -1:
            opening_shares = shares
            equity_at_open = cash - shares * mark
            funding_before_open = funding_cashflow
        elif kind == 0:
            charge = shares * value
            funding_cashflow += charge
            cash += charge
        else:
            if stamp < opening:
                low = min(low, cash - shares * value['price'])
            cash -= value['signed_quantity'] * value['price'] + value['fee']
            shares -= value['signed_quantity']
            assert shares >= -1e-8
            shares = max(0., shares)
            opening_fills -= bool(value['at_open'])
            if stamp < opening:
                low = min(low, cash - shares * value['price'])
        if stamp >= opening and not opening_fills:
            low = min(low, cash - shares * adverse)
    assert opening_shares is not None
    return cash, shares, equity_at_open, opening_shares, low, funding_before_open, funding_cashflow


def partial_account():
    source = inspect.getsource(prior.short_account)
    left = source.index("        pre_funding, during_funding = ")
    right = source.index("        pending = outstanding", left)
    execution = """        exact = execution is not None and day >= start and day in funding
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
        actual, at_open, filled = 0., False, []
        outstanding = pending
        if pending:
            qty = pending['quantity']
            signal = pending['signal_date']
            assert qty and qty >= -shares - 1e-9 and signal == previous['date']
            extra = extra_slippage + rules['restore_slippage'] * (pending['reason'] in ('RESTORE', 'REGIME_RESTORE'))
            if exact:
                answer = execution.slices('SOXS', -qty, signal, day, role='short', gauge=gauge, reducing=qty<0)
                fills, stages = answer['fills'], answer.get('attempts', [])
            else:
                if execution is not None and day >= start:
                    candidates = execution.candidates('SOXS', -qty, signal, day)['attempts']
                    assert candidates
                else:
                    price = quotes.get(day, (opening,))[0] * (1-extra if qty>0 else 1+extra)
                    candidates = [dict(limit=None, price=price, phase='legacy', minute=None, at_open=True)]
                stages, fills = [], []
                for candidate in candidates:
                    stages.append({**candidate, 'status': 'MISS'})
                    if candidate['price'] is not None:
                        stages[-1]['status'] = 'FILLED'
                        fills.append({**candidate, 'signed_quantity': -qty})
                        break
            cost = 0.
            for row in fills:
                amount, price = row['signed_quantity'], row['price']
                assert math.isfinite(amount) and amount * qty < 0 and math.isfinite(price) and price > 0
                limit = row['limit']
                if limit is not None:
                    assert (price >= limit if qty > 0 else price <= limit)
                fee = abs(amount)*price*(rules['fee_rate']+(extra if limit is not None else 0.))
                filled.append(dict(row, fee=fee))
                cost += fee
            actual = -math.fsum(row['signed_quantity'] for row in filled)
            assert abs(actual) <= abs(qty) + 1e-9
            if not math.isclose(actual, qty, rel_tol=1e-12, abs_tol=1e-12):
                outstanding = dict(pending, quantity=qty-actual)
            else:
                outstanding = None
            at_open = bool(filled) and outstanding is None and all(row['at_open'] for row in filled)
            last = filled[-1] if filled else stages[-1] if stages else {}
            phase = 'pre' if any(row['phase']=='pre' for row in filled) else last.get('phase')
            status = ('FILLED' if outstanding is None else 'PARTIAL') if filled else 'MISS'
            avg = (math.fsum(abs(row['signed_quantity'])*row['price'] for row in filled)/abs(actual)
                   if filled else None)
            attempts.append(dict(date=day, signal_date=signal, first_signal=pending.get('first_signal', signal),
                                 asset='SOXS', quantity=-qty, reason=pending['reason'],
                                 filled_quantity=-actual, remaining=-outstanding['quantity'] if outstanding else 0.,
                                 regular_open_filled_quantity=math.fsum(r['signed_quantity'] for r in filled if r['at_open']),
                                 limit=last.get('limit'), price=avg, fee=cost, at_open=at_open, status=status,
                                 phase=phase, minute=filled[0]['minute'] if filled else None,
                                 fills=filled, stages=stages))
        breadth, macro = feedback
        if breadth['last_day'] is not None:
            breadth['last_order'] = actual
        prior_cover = macro['prior_base_cover'], macro['prior_extra_cover']
        if actual < 0:
            ordinary, owned = prior_cover
            consumed = -actual
            prior_cover = max(0.,ordinary-consumed), max(0.,owned-max(0.,consumed-ordinary))
        if exact:
            regular_open = execution.opening(day, 'SOXS')
            assert all(isinstance(r['minute'], int) and r['minute']>0 and
                       (r['phase']=='pre')==(r['minute']<regular_open) and
                       (not r['at_open'] or r['minute']==regular_open) for r in filled)
            assert all(a['minute']<=b['minute'] for a,b in zip(filled,filled[1:]))
            events = execution.settlements('SOXS', day)
            cash, shares, before_open, opening_shares, low, open_funding, during = timed_book(
                cash, shares, filled, events, regular_open, opening, bar['high'])
        else:
            for row in filled:
                cash -= row['signed_quantity']*row['price']+row['fee']
                shares = max(0.,shares-row['signed_quantity'])
            during = shares * during_funding
            if actual and not at_open:
                during = min(during, old_shares * during_funding)
            open_funding = 0.
            low = cash + min(during,0.) - shares * bar['high']
            if actual and not at_open:
                low = min(low, old_cash + min(during,0.) - old_shares*bar['high'])
            cash += during
        assert math.isclose(shares-old_shares,actual,rel_tol=1e-10,abs_tol=1e-8)
        nav = cash - shares * close
        low = min(nav,before_open,low)
        assert before_open>0, ('LIMIT_SHORT_OPEN_EQUITY', day)
        assert min(nav,low)>0, ('LIMIT_SHORT_EQUITY', day)
"""
    body = (source[:left] + execution + source[right:]).replace("relative, feedback):", "relative, feedback, gauge):")
    before = "pre_notional=old_shares*opening,"
    assert body.count(before) == 1
    body = body.replace(before, "pre_notional=opening_shares*opening,")
    before = "short_shares=shares, close=close, pending=pending))"
    assert body.count(before) == 1
    body = body.replace(before, "short_shares=shares, close=close, pending=pending,\n"
                        "                         funding_before_open=open_funding, funding_cashflow=during))")
    return local_variant(prior.short_account, source, body, {'timed_book':timed_book})


short_account = partial_account()


def partial_replay():
    source = inspect.getsource(prior.short_replay)
    body = source.replace('execution=execution, feedback=feedback)', 'execution=execution, feedback=feedback, gauge=gauge)')
    anchor = "    results, native_status, execution_orders, positions = [], {}, {}, {}"
    assert body.count(anchor)==1
    body = body.replace(anchor, anchor + "\n    seeds, raw_close_nav = {}, {}")
    anchor = "        results.append({r['date']"
    assert body.count(anchor)==1
    body = body.replace(anchor, "        seeds[gauge] = seed\n"
                        "        raw_close_nav[gauge] = {r['date']:r['nav'] for r in rows}\n" + anchor)
    anchor = "execution_orders=execution_orders, positions=positions)"
    assert body.count(anchor)==1
    body = body.replace(anchor, "execution_orders=execution_orders, positions=positions,\n"
                        "                seeds=seeds, raw_close_nav=raw_close_nav)")
    return local_variant(prior.short_replay, source, body, {'short_account':short_account})


short_replay = partial_replay()


def check():
    days = ['2026-08-03','2026-08-04','2026-08-05']
    bars = [dict(date=d,open=10.,high=10.,low=10.,close=10.) for d in days]
    orders = []

    class Execution:
        def slices(self,asset,quantity,signal,day,*,role,gauge,reducing):
            assert (asset,role,gauge,reducing) == ('SOXS','short','SOXX',False)
            orders.append((signal,quantity))
            return {'fills':[
                dict(signed_quantity=-1.,price=10.,minute=120_000,phase='pre',at_open=False,limit=10.),
                dict(signed_quantity=-.5,price=10.,minute=240_000,phase='regular',at_open=True,limit=10.),
            ] if day==days[1] else []}

        def settlements(self,asset,day):
            return [(119_999,1.),(120_059,2.),(180_011,4.),(240_001,8.),(300_000,1.)]

        def opening(self,day,asset):
            return 240_000

    def policy(day,price,shares,nav,pending,state):
        return dict(quantity=2.,reason='REFILL',signal_date=day,signal_close=price) if day==days[0] else pending

    rows, attempts = short_account(bars,[],{},borrow=0.,extra_slippage=0.,trade_start=days[0],
        shock_trigger=.15,shock_cut=.1,dividends={},risk_control=policy,quotes={},clock='open',
        start=days[0],execution=Execution(),funding=dict.fromkeys(days,(0.,0.)),
        relative={d:dict(base_restore_allowed=True) for d in days},
        feedback=(dict(last_day=None,last_order=0.),dict(prior_base_cover=0.,prior_extra_cover=0.)),gauge='SOXX')
    assert orders == [(days[0],-2.), (days[1],-.5)]
    assert [r['status'] for r in attempts] == ['PARTIAL','MISS']
    assert attempts[0]['phase']=='pre' and attempts[0]['remaining']==-.5 and not attempts[0]['at_open']
    assert attempts[1]['first_signal']==days[0] and attempts[1]['remaining']==-.5
    assert rows[1]['pre_notional']==10. and rows[1]['short_shares']==1.5
    assert rows[1]['funding_before_open']==4. and rows[1]['funding_cashflow']==13.5
    assert math.isclose(rows[1]['nav']-rows[1]['before_open'],9.5-.5*10*.00036)
