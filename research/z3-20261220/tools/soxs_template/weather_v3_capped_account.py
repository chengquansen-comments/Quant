"""Compound V3 units with an opening gross-exposure constraint and session range audit."""
from datetime import date
import math

from .weather_v3_timed_leverage_account import DAYS_PER_YEAR, _funded_order


TOLERANCE = 1e-10
EXPOSURE_FIELDS = ('gross_open_before', 'gross_open', 'gross_post_open', 'gross_close',
                   'gross_intraday_upper')


def add_range_bounds(bundle, market):
    """Bound the post-open session's absolute notional from the recorded ETF or contract marks."""
    marks = {'SOXS': bundle['etf_soxs'], 'SOXL': bundle['etf_soxl'], 'SPY': bundle['market']['SPY']}
    marks = {asset: {**rows, **bundle['native_marks'][asset]} for asset, rows in marks.items()}
    enriched = {}
    for day, row in market.items():
        quantities = row['post_open_signed_quantity']
        high_notional = 0.
        for asset, quantity in quantities.items():
            bar = marks[asset][day]
            if not (0 < bar['low'] <= min(bar['open'], bar['close'])
                    <= max(bar['open'], bar['close']) <= bar['high']):
                raise ValueError(f'V3_CAP_MARK_RANGE:{asset}:{day}')
            high_notional += abs(quantity) * bar['high']
        # A net quantity can represent gross exposure only when its sleeves have equal signs.
        for field, gross_field in [('open', 'gross_post_open'), ('close', 'gross_close')]:
            check = math.fsum(abs(q) * marks[s][day][field] for s, q in quantities.items())
            if not math.isclose(check, row[gross_field], rel_tol=1e-10, abs_tol=1e-12):
                raise ValueError(f'V3_CAP_OFFSETTING_INVENTORY:{day}:{field}')
        enriched[day] = {**row, 'session_gross_upper_notional': high_notional}
    return enriched


def replay(days, market, targets, *, trade_fee, borrow_rate, gross_cap=2., initial_equity=1.,
           base_seed=1., previous_day=None):
    """Targets are funded capital multiples known at the prior close. Outside cash earns zero."""
    days = list(days)
    if (not days or days != sorted(set(days)) or previous_day is not None and previous_day >= days[0]
            or not all(math.isfinite(x) for x in (trade_fee, borrow_rate, gross_cap, initial_equity, base_seed))
            or min(trade_fee, borrow_rate) < 0 or min(gross_cap, initial_equity, base_seed) <= 0):
        raise ValueError('V3_CAP_PARAMETERS')
    ledger, events = [], []
    units, cash = initial_equity / base_seed, 0.
    interest_paid = 0.
    prior = previous_day

    def result(failure=None):
        counts = dict(sessions=len(ledger), trades=len(events),
                      cap_days=sum(r['cap_binding'] for r in ledger),
                      borrow_days=sum(r['borrow_cost'] > 0 for r in ledger))
        for key in EXPOSURE_FIELDS:
            counts['max_' + key] = max((r[key] for r in ledger), default=None)
            counts[key + '_gt_two_days'] = sum(r[key] > 2. + TOLERANCE for r in ledger)
        return dict(status='ok' if failure is None else 'insolvent', failure=failure, ledger=ledger,
                    events=events, counts=counts, costs=dict(borrow_interest=interest_paid,
                        overlay_fees=math.fsum(e['fee'] for e in events),
                        gross_turnover=math.fsum(e['gross_turnover'] for e in events)))

    for day in days:
        row = market[day]
        opening, post, gross, post_gross = (row[k] for k in
            ('before_open', 'after_open', 'gross_open', 'gross_post_open'))
        if not (min(opening, post) > 0 and min(gross, post_gross) >= 0):
            raise ValueError(f'V3_CAP_OPEN_MARKS:{day}')
        elapsed = (date.fromisoformat(day) - date.fromisoformat(prior)).days if prior else 0
        borrow = max(0., -cash) * borrow_rate * elapsed / DAYS_PER_YEAR
        cash -= borrow
        interest_paid += borrow
        before = units * opening + cash
        if before <= 0:
            return result(dict(date=day, phase='open', equity=before))
        before_gross = units * gross / before
        wanted = targets.get(prior, units * opening / before)
        if isinstance(wanted, bool) or not math.isfinite(wanted) or wanted < 0:
            raise ValueError(f'V3_CAP_TARGET:{prior}')
        # With post-overlay equity A, U=M*A/open. Enforce both U*gross/A and
        # U*post_gross/(A+U*(post-open)) using observable opening inventories and fills.
        denominator = max(gross, post_gross + gross_cap * (opening - post))
        limit = gross_cap * opening / denominator if denominator > 0 else math.inf
        multiple = min(wanted, limit)
        change, turnover, fee = _funded_order(units, before, opening, gross, multiple, trade_fee)
        if change:
            units += change
            if multiple == 0:
                units = 0.
            cash -= change * opening + fee
            if abs(cash) <= before * 1e-13:
                cash = 0.
            events.append(dict(date=day, signal_date=prior, target=wanted, capped_target=multiple,
                               delta_units=change, gross_turnover=turnover, fee=fee))
        after = units * opening + cash
        after_base = units * post + cash
        nav = units * row['nav'] + cash
        low = min(before, after, after_base, nav, units * row['intraday_lower_bound'] + cash)
        if min(after, after_base, nav, low) <= 0:
            phase = 'overlay_trade' if after <= 0 else 'v3_open' if after_base <= 0 else 'close' if nav <= 0 else 'intraday'
            return result(dict(date=day, phase=phase, equity=low))
        gross_open = units * gross / after
        gross_post = units * post_gross / after_base
        gross_close = units * row['gross_close'] / nav
        # Prices from this session enter diagnostics only after the opening order is fixed.
        range_upper = units * row['session_gross_upper_notional'] / low
        if (not all(math.isfinite(x) for x in (low, range_upper, nav, before_gross))
                or not math.isclose(after, before - fee, rel_tol=1e-10, abs_tol=1e-12)
                or not math.isclose(units * opening / after, multiple, rel_tol=1e-10, abs_tol=1e-12)
                or max(gross_open, gross_post) > gross_cap + TOLERANCE
                or max(gross_post, gross_close) > range_upper + TOLERANCE):
            raise ValueError(f'V3_CAP_ACCOUNT_RECONCILIATION:{day}')
        ledger.append(dict(date=day, nav=nav, before_open=before, after_open=after,
                           after_v3_open=after_base, intraday_lower_bound=low, units=units, cash=cash,
                           debt=max(0., -cash), borrow_cost=borrow, overlay_fee=fee,
                           capital_multiple_open=units * opening / after,
                           capital_multiple_close=units * row['nav'] / nav, target=wanted,
                           cap_binding=wanted > limit + TOLERANCE, gross_open_before=before_gross,
                           gross_open=gross_open, gross_post_open=gross_post, gross_close=gross_close,
                           gross_intraday_upper=range_upper, gross_post_open_notional=units * post_gross,
                           gross_close_notional=units * row['gross_close'], low_equity_to_open=low / before))
        prior = day
    return result()


def check():
    from .weather_v3_timed_leverage_account import replay as original

    days = ['2026-10-02', '2026-10-05', '2026-10-06']
    prior = '2026-10-01'
    market = {d: dict(before_open=100., after_open=99., nav=100., intraday_lower_bound=97.,
                      gross_open=70., gross_post_open=140., gross_close=130., session_gross_upper_notional=145.)
              for d in days}
    terms = dict(initial_equity=100., base_seed=100., trade_fee=.002, borrow_rate=.36525, previous_day=prior)
    base = original(days, market, {}, **terms)['ledger']
    capped = replay(days, market, dict.fromkeys([prior, *days], 1.), **terms)
    assert not capped['events'] and all(r['nav'] == b['nav'] and r['gross_post_open'] == b['gross_post_open']
                                       for r, b in zip(capped['ledger'], base, strict=True))
    targets = {prior: 2., days[0]: 0., days[1]: .5}
    run = replay(days, market, targets, **terms)
    a, b, c = run['ledger']
    assert a['cap_binding'] and math.isclose(a['gross_post_open'], 2.)
    assert a['gross_intraday_upper'] > 2. and a['overlay_fee'] > 0
    assert b['units'] == 0 and b['cash'] == b['nav'] and math.isclose(b['borrow_cost'], a['debt'] * .003)
    assert math.isclose(c['capital_multiple_open'], .5) and c['cash'] > 0 and c['borrow_cost'] == 0
    assert [e['signal_date'] for e in run['events']] == [prior, days[0], days[1]]
    adverse = {**market, days[0]: {**market[days[0]], 'session_gross_upper_notional':240., 'intraday_lower_bound':87.}}
    drift = replay(days, adverse, targets, **terms)
    assert drift['events'] == run['events'] and drift['ledger'][0]['gross_intraday_upper'] > a['gross_intraday_upper']
    assert replay(days[:1], market, targets, **terms)['ledger'] == [a]
    gap = {**market, days[1]: {**market[days[1]], 'before_open':50., 'after_open':49., 'gross_open':180.}}
    crossed = replay(days, gap, targets, **terms)
    assert crossed['ledger'][1]['gross_open_before'] > 2 and crossed['ledger'][1]['gross_open'] == 0.
    tight = replay(days, market, {}, gross_cap=.5, **terms)
    assert tight['ledger'][0]['capital_multiple_open'] < 1 and math.isclose(tight['ledger'][0]['gross_post_open'], .5)


if __name__ == '__main__':
    check()
