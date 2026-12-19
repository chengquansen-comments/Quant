"""SQQQ weekly policy with explicit daily weather cover and solvency checks."""
import math

from .study import full_week_endpoints
from sqqq_v12_weekly import EARLY_RISK, LATE_RISK, risk_early, risk_enter


def replay(bars, guard, levels, funding, fees, *, target=1., trend=True, initial_level=0.):
    """Return chronological close marks, next-open fills, and any failure."""
    weeks = full_week_endpoints(bars)
    equity,shares = 1.,0.
    pending = []
    rows,fills = [],[]
    weekly = []
    in_risk = False
    risk_count = 0
    risk_high = risk_entry = 0.
    cuts = ()
    restore = None
    previous_open = previous_day = None
    old_level = initial_level
    failure = None
    for i,b in enumerate(bars):
        op,close,high = b['SQQQ'],b['SQQQ_close'],b['SQQQ_high']
        date = b['date']
        day = date.isoformat()
        if not 0<op<=high or not 0<close<=high or not all(math.isfinite(x) for x in (op,close,high)):
            raise ValueError('SQQQ_WEATHER_INVALID_MARK')
        carry = distribution = 0.
        if previous_day:
            carry = shares*previous_open*funding*(date-previous_day).days/365
            distribution = shares*b.get('dividend',0.)
            equity += shares*(previous_open-op)-carry-distribution
        before_open = equity
        if before_open<=0:
            failure = dict(date=day,stage='BEFORE_OPEN',nav=before_open)
            break
        if i==0 and target and not initial_level:
            pending = [(target/op,'INITIAL_SHORT',0.,None)]
        day_fee = 0.
        for qty,reason,extra,signal in pending:
            qty = max(qty,-shares)
            if abs(qty)<=1e-14:
                continue
            fee = abs(qty)*op*(fees+extra)/10000
            equity -= fee
            day_fee += fee
            shares += qty
            fills.append(dict(signal_date=signal,date=day,quantity=qty,reason=reason,price=op,fee=fee))
        pending = []
        nav = equity+shares*(op-close)
        low_nav = equity+shares*(op-high)
        if min(nav,low_nav,equity)<=0:
            failure = dict(date=day,stage='AFTER_OPEN_OR_HIGH',nav=min(nav,low_nav,equity))
            break
        if i in weeks:
            weekly.append(close)
            rising = len(weekly)>1 and close>weekly[-2]
            falling = len(weekly)>1 and close<weekly[-2]
            if in_risk and falling:
                in_risk = False
                restore = (risk_entry,day) if close<=risk_high*.85 else None
                risk_count = 0
            elif not in_risk and trend and risk_enter(weekly):
                in_risk = True
                risk_count = 1
                cuts = EARLY_RISK if risk_early(weekly) else LATE_RISK
                risk_high,risk_entry,restore = close,shares,None
                if rising and cuts[0]>0 and shares:
                    pending.append((-shares*cuts[0],'RISK_REDUCE',0.,day))
            elif in_risk:
                risk_high = max(risk_high,close)
                if rising:
                    risk_count+=1
                    p = cuts[min(risk_count-1,2)]
                    if p>0 and shares:
                        pending.append((-shares*p,'RISK_REDUCE',0.,day))
            if not in_risk:
                refill = max(0.,target*nav-shares*close)/close
                if refill>1e-12:
                    pending.append((refill,'REFILL',0.,day))
                if restore is not None and restore[1]!=day:
                    qty = max(0.,restore[0]-(shares+refill))
                    if qty>1e-12:
                        pending.append((qty,'RESTORE',25.,day))
                    restore = None
            cap = guard[day]['cap'] if guard is not None else None
            if cap is not None:
                restore = None
                maximum = min(target,cap)*nav/close
                if in_risk:
                    projected = shares+sum(x[0] for x in pending)
                    if projected>maximum+1e-12:
                        pending.append((-(projected-maximum),'GUARD_REDUCE',0.,day))
                else:
                    difference = maximum-shares
                    pending = ([(difference,'GUARD_REDUCE' if difference<0 else 'GUARD_REFILL',0.,day)]
                               if abs(difference)>1e-12 else [])
        level = levels[day] if levels is not None else 0.
        if level:
            pending = [order for order in pending if order[0]<0.]
            if level>old_level and shares*level>-sum(x[0] for x in pending):
                pending = [(-shares*level,'WEATHER_FULL' if level==1. else 'WEATHER_COVER',0.,day)]
        old_level = level
        rows.append(dict(date=day,nav=nav,open_nav=equity,before_open=before_open,intraday_low_nav=low_nav,
                         short_shares=shares,exposure=shares*close/nav,fee=day_fee,funding=carry,
                         distribution=distribution,weather_level=level))
        previous_open,previous_day = op,date
    return dict(ledger=rows,fills=fills,pending=pending,failure=failure)
