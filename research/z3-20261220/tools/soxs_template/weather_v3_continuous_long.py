"""Chronological overnight and regular limit execution for the V3 long sleeves."""
import inspect
import math

from . import weather_v3_limit_long as prior
from .weather_v2_long_search import local_variant


def before_fill(timestamp, minute):
    # A settlement inside the fill minute uses the pre-fill inventory.
    return minute is None or timestamp // 60_000 <= minute // 60_000


def funding_timeline(events, opening, old_quantity, quantity, minute):
    opening_cash = total = trough = 0.
    for timestamp, payment in events:
        total -= (old_quantity if before_fill(timestamp, minute) else quantity) * payment
        if timestamp < opening:
            opening_cash = total
        trough = min(trough, total)
    return opening_cash, total, trough


def continuous_sleeve():
    source = inspect.getsource(prior.sleeve)
    left = source.index("                cash -= quantity * funding")
    right = source.index("        close_mark = ", left)
    chronological = """                if day < champion.full.FIRST:
                    cash -= quantity * funding[asset].get(day, (0., 0.))[0]
        settlement_asset = asset or (wanted[0] if wanted else None)
        exact = settlement_asset is not None and day >= champion.full.FIRST
        events = execution.settlements(settlement_asset, day) if exact else ()
        opening = execution.opening(day, settlement_asset) if exact else 0
        open_mark = market[asset][day]['open'] if asset else 0.
        before_open = cash + quantity * open_mark
        initial_cash = cash
        traded, at_open = False, False
        minute = None
        if wanted:
            route, change, signal, exit_position = wanted
            assert previous < day and asset in (None, route)
            attempts = execution.candidates(route, change, previous, day)['attempts']
            assert attempts, ('V3_LIMIT_EMPTY_PHASES', day, route)
            status, cost = 'MISS', 0.
            stages = []
            for quote in attempts:
                limit, price = quote['limit'], quote['price']
                phase, candidate_minute = quote['phase'], quote['minute']
                stage = {**quote, 'status': 'MISS'}
                stages.append(stage)
                if price is None:
                    continue
                if exact:
                    assert isinstance(candidate_minute, int) and candidate_minute > 0
                available = cash - quantity * math.fsum(
                    payment for ts, payment in events if before_fill(ts, candidate_minute))
                quoted_fee = abs(change) * price * fee
                required = change * price + quoted_fee
                adding_short = route == 'SOXS' and change < 0
                can_fund = (abs(change) * price + quoted_fee <= available + 2 * quantity * price + 1e-10
                            if adding_short else required <= available + 1e-10)
                if not can_fund:
                    stage['status'] = status = 'CASH_BLOCKED'
                    continue
                cash -= required
                quantity = 0. if exit_position else quantity + change
                asset = route if quantity else None
                traded, status, cost = True, 'FILLED', quoted_fee
                stage['status'] = status
                minute = candidate_minute
                at_open = quote['at_open']
                break
            orders.append(dict(leg='long', gauge=symbol, date=day, signal_date=previous, asset=route,
                               signed_quantity=change, limit=limit, price=price if traded else None,
                               fee=cost, at_open=at_open, status=status, state=signal, phase=phase,
                               minute=minute, stages=stages, reason='SWITCH_EXIT' if exit_position else 'TARGET'))

        open_funding, during, funding_low = funding_timeline(events, opening, open_quantity, quantity, minute)
        if exact:
            if traded and minute < opening:
                open_asset, open_quantity = asset, quantity
                open_mark = market[asset][day]['open'] if asset else 0.
                before_open = cash + quantity * open_mark
                at_open = True
            before_open += open_funding
"""
    body = source[:left] + chronological + source[right:]
    before = "cash + min(0., during) + quantity * adverse"
    assert body.count(before) == 1
    body = body.replace(before, "cash + funding_low + quantity * adverse")
    before = "initial_cash + min(0., during) + open_quantity * old_adverse"
    assert body.count(before) == 1
    body = body.replace(before, "initial_cash + funding_low + open_quantity * old_adverse")
    before = "open_signed_quantity=open_quantity)"
    assert body.count(before) == 1
    body = body.replace(before, "open_signed_quantity=open_quantity, funding_before_open=open_funding,\n"
                        "                           funding_cashflow=during)")
    return local_variant(prior.sleeve, source, body,
                         {'before_fill': before_fill, 'funding_timeline': funding_timeline})


sleeve = continuous_sleeve()
long_replay = local_variant(prior.long_replay, 's: sleeve(', 's: continuous(', {'continuous': sleeve})


def check():
    assert funding_timeline([(119_999, 1.), (120_059, 2.), (180_011, 4.)],
                            180_000, -1., -2., 120_000) == (3., 11., 0.)
    days = ['2026-08-03', '2026-08-04', '2026-08-05']
    marks = {'SOXS': dict.fromkeys(days, dict(open=10., high=10., low=10., close=10.))}
    targets = {days[0]: ('DEFENSE', 'SOXS', -.9, .05),
               days[1]: ('CASH', None, 0., .05), days[2]: ('CASH', None, 0., .05)}

    class Execution:
        def __init__(self, late):
            self.late = late

        def limit_price(self, asset, quantity, signal, day):
            return 10.

        def settlements(self, asset, day):
            assert asset == 'SOXS'
            return [(120_001, 1.), (180_002, 1.), (240_001, 1.)]

        def opening(self, day, asset):
            return 240_000

        def candidates(self, asset, quantity, signal, day):
            assert signal < day
            price = 14. if self.late and quantity < 0 else 10.
            return {'attempts': [
                dict(limit=10., price=price, at_open=False, phase='pre', minute=120_000),
                dict(limit=10., price=10., at_open=True, phase='regular', minute=240_000)]}

    def replay(late):
        return sleeve('SOXX', targets, marks, {'SOXS': {}}, dict.fromkeys(days, 0.),
                      {'SOXS': {}}, Execution(late), 0.)

    early = replay(False)
    row = early['ledger'][days[1]]
    assert early['execution_orders'][0]['phase'] == 'pre'
    assert row['open_signed_quantity'] == -.09
    assert math.isclose(row['funding_before_open'], .09)
    assert math.isclose(row['funding_cashflow'], .18)
    row = early['ledger'][days[2]]
    assert row['open_signed_quantity'] == 0 and math.isclose(row['funding_cashflow'], .09)
    late = replay(True)
    assert [q['status'] for q in late['execution_orders'][0]['stages']] == ['CASH_BLOCKED', 'FILLED']
    assert late['ledger'][days[1]]['funding_cashflow'] == 0.
