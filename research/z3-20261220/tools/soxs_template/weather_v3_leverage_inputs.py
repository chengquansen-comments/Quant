"""Exact funded V3 opening inventory, NAV and exposure at the frozen execution clock."""
import math
import sys

from . import weather_leg_reset3_champion as champion


ASSETS = ('SOXS', 'SOXL', 'SPY')


def portfolio_trace(days, args):
    replay = champion.portfolio()
    observed = {}
    preceding = (0.,) * 4

    def inspect_append(frame, event, call):
        nonlocal preceding
        if event != 'c_call' or frame.f_code is not replay.__code__ or call.__name__ != 'append':
            return
        values = frame.f_locals
        if call.__self__ is not values['ledger']:
            return
        day = values['day']
        funds = tuple(values['reserves'])
        if day in observed:
            raise ValueError(f'V3_LEVERAGE_DUPLICATE_TRACE:{day}')
        observed[day] = dict(before_open=values['gross'], units_open=tuple(values['old_units']),
                             reserves_open=preceding, units_after_transfers=tuple(values['units']),
                             reserves_after_transfers=funds, opening_transfer_fee=math.fsum(values['costs'].values()))
        preceding = funds

    previous = sys.getprofile()
    sys.setprofile(inspect_append)
    try:
        book = replay(days, *args)
    finally:
        sys.setprofile(previous)
    if list(observed) != list(days):
        raise ValueError('V3_LEVERAGE_TRACE_COVERAGE')
    return book, observed


def normalized_account(account, start):
    rows = account['ledger']
    seed = next(r['nav'] for r in reversed(rows) if r['date'] < start)
    return {r['date']: r for r in rows}, seed


def long_position(row, gauge):
    if row is None or row['asset'] is None:
        return None, 0.
    asset = row['asset']
    if asset == gauge:
        return 'SOXS', -row['quantity']
    if asset not in ('SOXL', 'SPY'):
        raise ValueError(f'V3_LEVERAGE_UNKNOWN_ASSET:{asset}')
    return asset, row['quantity']


def exposure(positions, units, marks, day, field):
    quantities = dict.fromkeys(ASSETS, 0.)
    notionals = dict.fromkeys(ASSETS, 0.)
    gross = []
    for (asset, quantity), unit in zip(positions, units, strict=True):
        if asset is not None and quantity:
            effective = quantity * unit
            notional = effective * marks[asset][day][field]
            quantities[asset] += effective
            notionals[asset] += notional
            gross.append(abs(notional))
    return math.fsum(gross), notionals, quantities


def market_rows(bundle, inputs, expected_book=None):
    """Return daily market-close path, including pre-trade and post-trade exposure in NAV units."""
    days = bundle['sample']
    gauges = champion.parent.two.GAUGES
    args = champion.parent.portfolio_inputs(days, inputs)
    sleeves = args[0]
    reference = champion.fixed_replay(bundle, inputs) if expected_book is None else expected_book
    book, trace = portfolio_trace(days, args)
    if book != reference:
        raise ValueError('V3_LEVERAGE_FROZEN_LEDGER_MISMATCH')
    marks = {'SOXS': bundle['etf_soxs'], 'SOXL': bundle['etf_soxl'], 'SPY': bundle['market']['SPY']}
    marks = {s: {**rows, **bundle['native_marks'][s]} for s,rows in marks.items()}
    short = {s: normalized_account(inputs['short'][s], bundle['start']) for s in gauges}
    native = {s: normalized_account(inputs['accounts'][s], bundle['start']) for s in gauges}
    longs = {s: inputs['new_long'][s]['ledger'] for s in gauges}
    result = {}
    for ledger in book['ledger']:
        day = ledger['date']
        prior = bundle['previous'][day]
        row = trace[day]
        pre, post, after_trades = [], [], []
        soxs_open = marks['SOXS'][day]['open']
        for s in gauges:
            if day >= champion.full.FIRST:
                account, seed = native[s]
                shadow = account[day]
                initial = -shadow['pre_notional']/seed/soxs_open
                final = -shadow['post_notional']/seed/soxs_open
                equity = shadow['post_trade']/seed
            else:
                account, seed = short[s]
                initial = -account[prior]['short_shares']/seed
                final = -account[day]['short_shares']/seed
                equity = account[day]['cash']/seed + final*soxs_open
            pre.append(('SOXS', initial))
            post.append(('SOXS', final))
            after_trades.append(equity)
        for s in gauges:
            before = longs[s].get(prior)
            shadow = longs[s][day]
            pre.append(long_position(before, s))
            asset, quantity = long_position(shadow, s)
            post.append((asset, quantity))
            equity = shadow['nav'] + shadow['fund_during']
            if asset:
                bar = marks[asset][day]
                equity += quantity*(bar['open']-bar['close'])
            after_trades.append(equity)
        for sleeve, (asset, quantity) in zip(sleeves, pre, strict=True):
            notional = abs(quantity)*marks[asset][day]['open'] if asset else 0.
            if not math.isclose(notional, sleeve[day]['pre_notional'], rel_tol=1e-11, abs_tol=1e-12):
                raise ValueError(f'V3_LEVERAGE_PRE_NOTIONAL_MISMATCH:{asset}:{day}')
        old, new = row['units_open'], row['units_after_transfers']
        opening_gross, opening_signed, opening_qty = exposure(pre, old, marks, day, 'open')
        post_gross, post_signed, post_qty = exposure(post, new, marks, day, 'open')
        closing_gross, closing_signed, closing_qty = exposure(post, new, marks, day, 'close')
        after_open = math.fsum(u*v+c for u,v,c in zip(new, after_trades, row['reserves_after_transfers'], strict=True))
        opening_after_transfer = math.fsum(u*part[day]['before_open']+c for u,part,c in
                                          zip(new, sleeves, row['reserves_after_transfers'], strict=True))
        if (not math.isclose(row['before_open'], opening_after_transfer+row['opening_transfer_fee'],
                             rel_tol=1e-11, abs_tol=1e-12)
                or not math.isfinite(after_open) or after_open <= 0):
            raise ValueError(f'V3_LEVERAGE_OPEN_EQUITY_MISMATCH:{day}')
        result[day] = dict(**ledger, **row, after_transfer_open_equity=opening_after_transfer,
                           after_open=after_open, gross_open=opening_gross, gross_post_open=post_gross,
                           gross_close=closing_gross, open_signed_notional=opening_signed,
                           post_open_signed_notional=post_signed, close_signed_notional=closing_signed,
                           open_signed_quantity=opening_qty, post_open_signed_quantity=post_qty,
                           close_signed_quantity=closing_qty, net_open=math.fsum(opening_signed.values()),
                           net_close=math.fsum(closing_signed.values()))
    return result
