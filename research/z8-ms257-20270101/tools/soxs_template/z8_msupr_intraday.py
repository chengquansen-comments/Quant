"""MS69 hybrid risk diagnostics. No live data, decisions or changes to the fill engine.

Rows are common-close intervals [t,e), marks are minute closes. Portfolio equity
starts from the fixed account size and includes the crypto path only until the
daily V7 and third credits settle. V7 subscribed notional and third obligations
are frozen, not simulated minute marks for those sleeves.
"""
import numpy as np


def capture(y):
    """Copy only lightweight public replay events, never the full minute tape."""
    src = y.source
    bounds = src['bounds']
    assert all(r[0] == i for i, r in enumerate(bounds))
    assert len(src['requests']) == len(src['orders'])
    pending = []
    for req, order in zip(src['requests'], src['orders']):
        leg, amt, quotes = order[2], order[4], order[9]
        assert leg == req[2] and order[0] == req[1]
        if leg < 4 and amt > 0 and quotes:
            # A repricing is still the same outstanding order.
            pending.append((int(quotes[0][0]), leg, amt))
            if order[8] > 0:
                pending.append((int(quotes[-1][1]), leg, -order[8]))
    fills = []
    for oid, leg, at, px, amount in src['fills']:
        assert leg < 4 and src['requests'][oid][2] == leg
        fills.append((int(at), leg, amount, px))
        if amount > 0:
            pending.append((int(at), leg, -amount))
    return dict(fills=np.asarray(fills, float).reshape(-1, 4),
                pending=np.asarray(sorted(pending), float).reshape(-1, 3),
                submit=np.array([r[4] for r in bounds]),
                opened=np.array([r[10][:4]*r[4] for r in bounds]),
                holdings={int(r[1]): np.array(r[5][:4]) for r in src['ledger']},
                daily=np.asarray(src['rawflow'])[:, :4].copy(),
                closing=np.asarray(src['balances'])[1:].copy())


def finish(c, x, tape):
    """All pressure fields are ratios. Timestamps are exclusive minute ends in UTC ms.

    peak_pending uses outstanding buys and a conservative V7 obligation
    envelope. At this same stamp, pending_pre excludes outstanding purchases
    and pending_held also excludes old V7 commitments. No pending sale credit.
    peak_buy_first postpones all interval crypto exits, at fixed equity.
    peak_tie_first postpones only same-minute exits, at fixed equity.
    The two ordering bounds use observed marks, not counterfactual cash paths.
    """
    from .z8_wx06_water import du
    from .z8_msu_plan import guard, S
    bars, funds, terms, _, lot, _, _, _, origin = du.market
    fee = du.u.COST[c]
    fills, orders = tape['fills'], tape['pending']
    assert len(terms) == len(x['book']) == len(tape['submit']) == 1300
    assert np.all(np.diff(fills[:, 0]) >= 0)
    assert terms[0][0] == 0
    assert all(terms[i-1][3] == t[0] for i, t in enumerate(terms) if i)
    lot = np.asarray(lot[:4])
    prior = None
    outstanding = np.zeros(4)
    results = []
    for i, (t, submit, _, e, _) in enumerate(terms):
        # Apply actual execution timestamps, including fills of the previous batch.
        n = e-t
        lo, hi = np.searchsorted(fills[:, 0], [t, e])
        sub = fills[lo:hi]
        adds = np.zeros((n, 4))
        sells = np.zeros_like(adds)
        payment = np.zeros(n)
        for stamp, leg, amount, price in sub:
            k, j = int(stamp)-t, int(leg)
            if amount > 0:
                adds[k, j] += amount
            else:
                sells[k, j] -= amount
            payment[k] += amount*price + abs(amount)*price*fee
        remaining = np.zeros_like(adds)
        l, r = np.searchsorted(orders[:, 0], [t, e])
        for stamp, leg, delta in orders[l:r]:
            remaining[int(stamp)-t, int(leg)] += delta
        remaining[0] += outstanding
        np.cumsum(remaining, axis=0, out=remaining)
        assert np.all(remaining >= -1.e-7*lot-1.e-8)
        remaining = np.maximum(0., np.rint(remaining/lot)*lot)
        outstanding = remaining[-1].copy()
        if prior is None:
            # No order precedes the first batch. Its pre-order inventory
            # identifies the initial position independently of settlement.
            assert not len(sub) or sub[0, 0] > submit
            prior = np.rint(tape['opened'][i]/bars[submit, :4, 0]/lot)*lot
        current = np.rint((prior+np.cumsum(adds-sells, axis=0))/lot)*lot
        np.testing.assert_allclose(current[-1], tape['holdings'][e], rtol=0, atol=1.e-8)
        mark = bars[t:e, :4, 3]
        start = bars[t-1, :4, 3] if t else bars[0, :4, 0]
        # Fills at j mature before funding on [j,j+1), never before j.
        funding = np.sum(current*funds[t:e, :4], axis=1)
        paid = np.cumsum(funding)
        credit, third_credit, initial, reserve = tape['daily'][i]
        np.testing.assert_allclose(initial+reserve, S, rtol=0, atol=1.e-6)
        cash = initial-prior@start-np.cumsum(payment)
        b = submit-t
        opened = current[b]*bars[submit, :4, 0]
        np.testing.assert_allclose(opened, tape['opened'][i], rtol=1.e-9, atol=1.e-6)
        submit_error = abs(cash[b]+opened.sum()-(paid[b-1] if b else 0.)-tape['submit'][i])
        value = current*mark
        equity = cash+reserve-paid+value.sum(1)
        close_error = abs(equity[-1]+credit+third_credit-tape['closing'][i])
        assert submit_error < 1.e-5 and close_error < 1.e-5, (i, submit_error, close_error)
        assert np.min(equity) > 0 and np.min(current) >= -1.e-9
        v7 = x['goal'][i, 4:]
        old, carry = x['decision'][i, 16:19], x['decision'][i, 19:22]
        upper = np.maximum(guard.stack(old, v7), guard.stack(carry, v7))
        owed = float(x['decision'][i, 22])

        def pressure(coin, envelope=False):
            v = upper*np.sign(-guard.g.SEVERE[4:]) if envelope else v7
            weights = np.column_stack((coin/S, np.broadcast_to(v, (len(coin), 3))))
            return guard.pressures(weights, owed, 1.3, .45, .15)

        fixed = pressure(value)
        fraction = fixed*S/equity
        unfilled = remaining*mark
        reserved = pressure(value+unfilled, True)*S/equity
        tied = pressure(value+sells*mark)
        all_buys = pressure((prior+np.cumsum(adds, axis=0))*mark)
        peak = int(np.argmax(fraction))
        p = int(np.argmax(reserved))
        pending_pre = float(pressure(value[p:p+1], True)[0]*S/equity[p])
        results.append(dict(peak_fixed=float(fixed.max()), peak_equity=float(fraction[peak]),
            peak_pending=float(reserved[p]), peak_buy_first=float(all_buys.max()),
            peak_tie_first=float(tied.max()), peak_stamp=int(origin+(t+peak+1)*60000),
            pending_stamp=int(origin+(t+p+1)*60000), end_stress=float(fixed[-1]),
            pending_pre=pending_pre, pending_held=float(fraction[p]),
            pending_open=float(unfilled[p].sum()/S),
            max_pending=float(unfilled.sum(1).max()/S), min_equity=float(equity.min()),
            submit_error=submit_error, close_error=close_error, minutes=n,
            risky_minutes=int(np.sum(fraction >= 1.)), pending_minutes=int(np.sum(reserved >= 1.)),
            peak_crypto=float(value[peak].sum()/S), peak_base=float(equity[peak]),
            v7_gross=float(sum(abs(v7))), third_owed=owed))
        prior = current[-1].copy()
    return {key: np.asarray([row[key] for row in results]) for key in results[0]}
