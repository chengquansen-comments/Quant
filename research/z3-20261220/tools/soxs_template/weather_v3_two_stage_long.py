"""V3 long sleeves with premarket and regular-session DAY attempts."""
import inspect
import math

from . import weather_v3_limit_long as prior
from .weather_v2_long_search import local_variant


def staged_sleeve():
    source = inspect.getsource(prior.sleeve)
    left = source.index('            limit, price, at_open = execution')
    right = source.index('        old_funding = ', left)
    staged_trade = """            attempts = execution.candidates(route, change, previous, day)['attempts']
            assert attempts, ('V3_LIMIT_EMPTY_PHASES', day, route)
            status, cost = 'MISS', 0.
            stages = []
            for quote in attempts:
                limit, price = quote['limit'], quote['price']
                phase, minute = quote['phase'], quote['minute']
                row = {**quote, 'status': 'MISS'}
                stages.append(row)
                if price is None:
                    continue
                quoted_fee = abs(change) * price * fee
                required = change * price + quoted_fee
                adding_short = route == 'SOXS' and change < 0
                can_fund = (abs(change) * price + quoted_fee <= cash + 2 * quantity * price + 1e-10
                            if adding_short else required <= cash + 1e-10)
                if not can_fund:
                    row['status'] = status = 'CASH_BLOCKED'
                    continue
                cash -= required
                quantity = 0. if exit_position else quantity + change
                asset = route if quantity else None
                traded, status, cost = True, 'FILLED', quoted_fee
                row['status'] = status
                at_open = quote['at_open'] or phase == 'pre'
                if phase == 'pre':
                    open_asset, open_quantity = asset, quantity
                    open_mark = market[asset][day]['open'] if asset else 0.
                    before_open = cash + quantity * open_mark
                break
            orders.append(dict(leg='long', gauge=symbol, date=day, signal_date=previous, asset=route,
                               signed_quantity=change, limit=limit, price=price if traded else None,
                               fee=cost, at_open=quote['at_open'] if traded else False, status=status,
                               state=signal, phase=phase, minute=minute if traded else None, stages=stages,
                               reason='SWITCH_EXIT' if exit_position else 'TARGET'))

"""
    return local_variant(prior.sleeve, source[left:right], staged_trade)


sleeve = staged_sleeve()
long_replay = local_variant(prior.long_replay, 's: sleeve(', 's: staged_sleeve(', {'staged_sleeve': sleeve})


def check():
    days = ['2026-08-03', '2026-08-04']
    marks = {'SOXS': dict.fromkeys(days, dict(open=10., high=10., low=10., close=10.))}
    targets = dict.fromkeys(days, ('DEFENSE', 'SOXS', -.9, .05))
    funding = {'SOXS': {days[1]: (0., 1.)}}

    class Execution:
        def __init__(self, pre, regular):
            self.pre, self.regular = pre, regular

        def limit_price(self, asset, quantity, signal, day):
            return 10.

        def candidates(self, asset, quantity, signal, day):
            assert signal < day and quantity < 0
            return {'attempts': [dict(limit=10., price=p, at_open=True, phase=s, minute=i)
                                 for i, (s, p) in enumerate((('pre', self.pre), ('regular', self.regular)), 1)]}

    def replay(pre, regular):
        result = sleeve('SOXX', targets, marks, {'SOXS': {}}, dict.fromkeys(days, 0.),
                        funding, Execution(pre, regular), 0.)
        row = result['ledger'][days[1]]
        return row, result['execution_orders'][0]

    row, fill = replay(11., 10.)
    assert fill['phase'] == 'pre' and [q['status'] for q in fill['stages']] == ['FILLED']
    assert row['open_signed_quantity'] == row['signed_quantity'] == -.09
    assert math.isclose(row['before_open'], 1.09) and math.isclose(row['nav'], 1.18)
    row, fill = replay(14., 10.)
    assert fill['phase'] == 'regular' and [q['status'] for q in fill['stages']] == ['CASH_BLOCKED', 'FILLED']
    assert row['open_signed_quantity'] == 0 and math.isclose(row['nav'], 1.09)
    row, missed = replay(None, None)
    assert missed['status'] == 'MISS' and [q['status'] for q in missed['stages']] == ['MISS', 'MISS']
    assert row['asset'] is None and row['nav'] == row['before_open'] == 1.
