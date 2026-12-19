"""Compounding external financing overlay on frozen V3 units."""
from datetime import date
import math


DAYS_PER_YEAR = 365.25


def _funded_order(units, equity, price, gross, multiple, fee_rate):
    wanted = multiple * equity - units * price
    if abs(wanted) <= equity * 1e-13:
        return 0., 0., 0.
    fee_per_unit = gross * fee_rate
    denominator = price + math.copysign(multiple * fee_per_unit,wanted)
    if denominator <= 0:
        raise ValueError('V3_TIMED_LEVERAGE_FEE_EXCEEDS_REDEMPTION')
    change = wanted / denominator
    turnover = abs(change) * gross
    return change, turnover, turnover * fee_rate


def replay(days, market, targets, *, trade_fee, borrow_rate, initial_equity=1., base_seed=1., previous_day=None):
    """Rebalance using previous-close targets and realized open marks; missing target holds units."""
    days = list(days)
    parameters = (trade_fee,borrow_rate,initial_equity,base_seed)
    if (not days or days != sorted(set(days)) or not all(math.isfinite(x) for x in parameters)
            or min(trade_fee,borrow_rate)<0 or min(initial_equity,base_seed)<=0
            or (previous_day is not None and previous_day >= days[0])):
        raise ValueError('V3_TIMED_LEVERAGE_PARAMETERS')
    ledger, events = [], []
    units, cash = initial_equity / base_seed, 0.
    interest_paid = 0.
    prior = previous_day

    def result(failure=None):
        return dict(status='ok' if failure is None else 'insolvent', failure=failure,
                    ledger=ledger, events=events,
                    counts=dict(sessions=len(ledger),trades=len(events),
                        increases=sum(e['delta_units']>0 for e in events),
                        decreases=sum(e['delta_units']<0 for e in events),
                        borrow_days=sum(row['borrow_cost']>0 for row in ledger),
                        gross_open_before_gt_one=sum(row['gross_open_before']>1. for row in ledger),
                        gross_open_gt_one=sum(row['gross_open']>1. for row in ledger),
                        gross_post_open_gt_one=sum(row['gross_post_open']>1. for row in ledger),
                        gross_close_gt_one=sum(row['gross_close']>1. for row in ledger),
                        max_gross_post_open=max((row['gross_post_open'] for row in ledger),default=None),
                        max_gross_close=max((row['gross_close'] for row in ledger),default=None),
                        min_low_equity_to_open=min((row['low_equity_to_open'] for row in ledger),default=None)),
                    costs=dict(overlay_fees=math.fsum(e['fee'] for e in events),borrow_interest=interest_paid,
                               gross_turnover=math.fsum(e['gross_turnover'] for e in events)))

    for day in days:
        row = market[day]
        opening, closing, lower, gross, post_gross, close_gross = (row[key] for key in (
            'before_open','nav','intraday_lower_bound','gross_open','gross_post_open','gross_close'))
        base_after_open = row.get('after_open',opening)
        if (not all(math.isfinite(x) for x in (opening,base_after_open,closing,lower,gross,post_gross,close_gross))
                or min(opening,base_after_open,closing,lower)<=0 or min(gross,post_gross,close_gross)<0):
            raise ValueError(f'V3_TIMED_LEVERAGE_MARKET:{day}')
        elapsed = (date.fromisoformat(day)-date.fromisoformat(prior)).days if prior is not None else 0
        borrow = max(0.,-cash) * borrow_rate * elapsed / DAYS_PER_YEAR
        cash -= borrow
        interest_paid += borrow
        before = units * opening + cash
        if not math.isfinite(before):
            raise ValueError(f'V3_TIMED_LEVERAGE_NONFINITE:{day}')
        if before <= 0:
            return result(dict(date=day,phase='open',equity=before,borrow_cost=borrow,cash=cash))
        before_gross = units * gross / before
        multiple = targets.get(prior)
        fee = 0.
        if multiple is not None:
            if isinstance(multiple,bool) or not math.isfinite(multiple) or multiple < 1:
                raise ValueError(f'V3_TIMED_LEVERAGE_TARGET:{prior}')
            change,turnover,fee = _funded_order(units,before,opening,gross,multiple,trade_fee)
            if change:
                units += change
                cash -= change * opening + fee
                if abs(cash) <= before * 1e-13:
                    cash = 0.
                events.append(dict(signal_date=prior,date=day,target=multiple,delta_units=change,
                                   gross_turnover=turnover,fee=fee))
        after = units * opening + cash
        after_base = units * base_after_open + cash
        nav = units * closing + cash
        low = min(before,after,after_base,nav,units * lower + cash)
        notionals = (units*gross, units*post_gross, units*close_gross)
        if not all(math.isfinite(x) for x in (units,cash,after,after_base,nav,low,before_gross,*notionals)):
            raise ValueError(f'V3_TIMED_LEVERAGE_NONFINITE:{day}')
        if low <= 0:
            phase = 'overlay_trade' if after<=0 else 'v3_open' if after_base<=0 else 'close' if nav<=0 else 'intraday'
            return result(dict(date=day,phase=phase,equity=low,borrow_cost=borrow,cash=cash))
        assert math.isclose(after,before-fee,rel_tol=1e-11,abs_tol=1e-13)
        if multiple is not None:
            assert math.isclose(units*opening/after,multiple,rel_tol=1e-10)
        ledger.append(dict(date=day,nav=nav,intraday_lower_bound=low,before_open=before,after_open=after,
                           after_v3_open=after_base,
                           units=units,cash=cash,debt=max(0.,-cash),borrow_cost=borrow,overlay_fee=fee,
                           capital_multiple_open=units*opening/after,capital_multiple_close=units*closing/nav,
                           gross_open_before=before_gross,gross_open=notionals[0]/after,
                           gross_post_open=notionals[1]/after_base,gross_close=notionals[2]/nav,
                           gross_post_open_notional=notionals[1],gross_close_notional=notionals[2],
                           low_equity_to_open=low/before,
                           low_equity_to_post_gross=low/notionals[1] if notionals[1] else None))
        prior = day
    return result()


def check():
    days = ['2026-10-02','2026-10-05','2026-10-06']
    market = {d:dict(before_open=100.,nav=100.,intraday_lower_bound=98.,gross_open=50.,
                     gross_post_open=60.,gross_close=55.) for d in days}
    cash_cost = dict(trade_fee=.001,borrow_rate=.36525,initial_equity=100.,base_seed=100.)
    unlevered = replay(days,market,{},**cash_cost)
    assert unlevered['status']=='ok' and not unlevered['events']
    assert all(r['nav']==100. and r['intraday_lower_bound']==98. for r in unlevered['ledger'])
    targets = {'2026-10-01':2.,days[1]:1.}
    financed = replay(days,market,targets,previous_day='2026-10-01',**cash_cost)
    friday,monday,tuesday = financed['ledger']
    assert math.isclose(friday['gross_post_open'],1.2) and math.isclose(friday['gross_close'],1.1)
    marked = {**market,days[0]:{**market[days[0]],'after_open':99.}}
    actual = replay(days[:1],marked,targets,previous_day='2026-10-01',**cash_cost)['ledger'][0]
    assert actual['gross_post_open']>friday['gross_post_open'] and actual['after_v3_open']<actual['after_open']
    assert math.isclose(monday['borrow_cost'],friday['debt']*.003)
    assert math.isclose(tuesday['borrow_cost'],monday['debt']*.001)
    assert tuesday['cash']==0. and math.isclose(tuesday['capital_multiple_open'],1.)
    assert [row['signal_date'] for row in financed['events']]==['2026-10-01',days[1]]
    assert financed['counts']['gross_close_gt_one']==2
    changed = {**market,days[1]:{**market[days[1]], 'intraday_lower_bound':30.}}
    failed = replay(days,changed,targets,previous_day='2026-10-01',**cash_cost)
    assert failed['status']=='insolvent' and failed['failure']['phase']=='intraday'
    assert failed['failure']['date']==days[1] and failed['ledger']==[friday]
    assert replay(days[:1],market,targets,previous_day='2026-10-01',**cash_cost)['ledger']==[friday]
