"""Independent Z1 audit accounting. No original execution or return code is imported."""

from dataclasses import dataclass
from datetime import date, datetime, timezone
from math import fsum, isfinite

import numpy as np


@dataclass(frozen=True)
class Rule:
    share: float = .55
    band: float = .025
    clock: str = 'month'
    lookback: int = 0
    floor: float = 0.
    power: float = 1.


def clocks(days):
    last = None
    result = []
    epoch = date(1970, 1, 5).toordinal()
    for label in days:
        day = date.fromisoformat(label)
        month = 12*day.year+day.month-1
        now = dict(day=label, week=day.isocalendar()[:2], month=month, quarter=month//3,
                   half=month//6, year=month//12, **{'2week':(day.toordinal()-epoch)//14,'2month':month//2})
        result.append(set() if last is None else {k for k,v in now.items() if v!=last[k]})
        last = now
    return result


def vol_weights(prices, lookback, low, power):
    changes = prices[1:]/prices[:-1]-1
    targets = np.full(len(prices), .5)
    for i in range(lookback,len(prices)):
        a,b = np.std(changes[i-lookback:i],axis=0,ddof=1)**power
        targets[i] = np.clip(b/(a+b) if a+b else .5,low,1-low)
    return targets


def settle(values, target, gross, fee_rate):
    """Solve a self-financing allocation by partitioning the absolute notional fee."""
    a,b = values
    v = a+b
    x,y = target
    ga,gb = gross
    first,second = v*x-a,v*y-b
    signs = (1 if first>=0 else -1,1 if second>=0 else -1)
    for u,w in (signs,(1,1),(-1,-1),(-signs[0],-signs[1])):
        denominator = 1.+fee_rate*(u*ga*x+w*gb*y)
        if denominator<=0:
            continue
        fee = fee_rate*(u*ga*first+w*gb*second)/denominator
        new_a,new_b = (v-fee)*x,(v-fee)*y
        if fee >= -v*1e-14 and min(u*(new_a-a),w*(new_b-b)) >= -v*1e-14 and v>fee:
            volume = ga*abs(new_a-a)+gb*abs(new_b-b)
            return new_a,new_b,fee,volume
    raise ValueError('no solvent outer allocation')


def outer(days, prices, gross, rule=Rule(), *, start=0, stop=None, fee_rate=.001, delay=1,
          seed=100_000., vol=None, reviews=None, fill=1., skip=(), detail=False):
    if stop is None:
        stop=len(days)
    reviews=clocks(days) if reviews is None else reviews
    prices,gross=np.asarray(prices),np.asarray(gross)
    weights = vol if rule.lookback else None
    if rule.lookback and weights is None:
        weights=vol_weights(prices,rule.lookback,rule.floor,rule.power)
    init=weights[start-1] if weights is not None and start else (weights[0] if weights is not None else rule.share)
    q1,q2 = seed*init/prices[start,0],seed*(1-init)/prices[start,1]
    nav = np.empty(stop-start)
    exposure = np.empty(stop-start)
    leg = np.empty((stop-start,2)) if detail else None
    trades, orders = [], []
    pending = None
    for j in range(start,stop):
        p1,p2=prices[j]
        a,b=q1*p1,q2*p2
        before=a+b
        executed=False
        fx=0.
        if pending is not None and pending[0]==j:
            _,signal,w=pending
            pending=None
            if signal not in skip and fill>0:
                effective=a/before+fill*(w-a/before)
                a,b,fx,n=settle((a,b),(effective,1-effective),gross[j],fee_rate)
                q1,q2=a/p1,b/p2
                executed=True
                trades.append((days[j],signal,n/before,fx))
        v=a+b
        if not isfinite(v) or v<=0:
            raise ValueError(f'insolvent portfolio {days[j]}')
        nav[j-start]=v
        exposure[j-start]=(a*gross[j,0]+b*gross[j,1])/v
        if detail:
            leg[j-start]=(a,b)
        if j>start and not executed and pending is None and rule.clock in reviews[j]:
            target=weights[j] if weights is not None else rule.share
            if abs(a/v-target)>rule.band+1e-12:
                pending=j+delay,days[j],target
                orders.append((days[j],target))
    return dict(nav=nav,gross=exposure,trades=trades,leg=leg,signals=orders)


def nav_stats(nav, days, gross=None, turnover=None, annual=252.):
    nav=np.asarray(nav,dtype=float)
    if len(nav)<2 or np.any(nav<=0):
        return dict(status='insufficient_or_insolvent')
    years=(date.fromisoformat(days[-1])-date.fromisoformat(days[0])).days/365.25
    rates=nav[1:]/nav[:-1]-1
    dd=1-nav/np.maximum.accumulate(nav)
    mdd=float(max(dd))
    i=int(np.argmax(dd)); hi=int(np.argmax(nav[:i+1]))
    cagr=float((nav[-1]/nav[0])**(1/years)-1)
    vol=float(np.std(rates,ddof=1)) if len(rates)>1 else 0.
    dn=float(np.mean(np.minimum(rates,0)**2)**.5)
    count=max(1,int(np.ceil(len(rates)*.05)))
    return dict(cagr=cagr,drawdown=mdd,calmar=cagr/mdd if mdd else None,
                sharpe=float(np.mean(rates)/vol*annual**.5) if vol else None,
                sortino=float(np.mean(rates)/dn*annual**.5) if dn else None,
                annual_vol=vol*annual**.5,cvar95=float(-np.mean(np.sort(rates)[:count])),
                ending=float(nav[-1]),total=float(nav[-1]/nav[0]-1),peak=days[hi],trough=days[i],
                worst_day=days[int(np.argmin(rates))+1],worst_return=float(min(rates)),
                max_gross=None if gross is None else float(np.max(gross)),
                annual_turnover=None if turnover is None else fsum(turnover)/years,sessions=len(nav))


def stats(result, days):
    return dict(nav_stats(result['nav'],days,result['gross'],[r[2] for r in result['trades']]),
                trades=len(result['trades']),cost=fsum(r[3] for r in result['trades']))


def solve_crypto(cash, quantities, market_prices, execution_open, target, fee, slip):
    """Find post-fill marked equity from cash conservation, using a scalar root."""
    starting=cash+fsum(a*b for a,b in zip(quantities,market_prices,strict=True))

    def result(estimate):
        final=[w*estimate/p for w,p in zip(target,market_prices,strict=True)]
        changes=[new-old for new,old in zip(final,quantities,strict=True)]
        prices=[p*(1+slip if q>=0 else 1-slip) for p,q in zip(execution_open,changes,strict=True)]
        charges=[abs(q*p)*fee for p,q in zip(prices,changes,strict=True)]
        remaining=cash-fsum(q*p+h for q,p,h in zip(changes,prices,charges,strict=True))
        wealth=remaining+fsum(q*p for q,p in zip(final,market_prices,strict=True))
        return estimate-wealth,remaining,final,prices,charges,changes

    lo,hi=0.,max(starting*2,1.)
    if result(lo)[0]>0 or result(hi)[0]<0:
        raise ValueError('perpetual allocation cannot be funded')
    for _ in range(55):
        mid=(lo+hi)/2
        if result(mid)[0]>0:
            hi=mid
        else:
            lo=mid
    return result((lo+hi)/2)[1:]


def crypto(hourly, targets, start, stop, anchors, *, seed, fee, slip, drift, delay_hours=0,
           funding_scale=1., maintenance=.03, limit=None, participation=None):
    symbols=tuple(hourly)
    tables={s:{r[0]:r for r in rows if start<=r[0]<stop} for s,rows in hourly.items()}
    day=86_400_000; hour=3_600_000; offset=20*hour
    cash=seed
    qty=[0.]*len(symbols)
    prior=pending=None
    fills,records,marks,targets_executed=[],[],[],[]
    smallest=(float('inf'),None)
    trades_notional=funding_total=0.
    limit_event=None
    for stamp in range(start,stop,hour):
        bars=[tables[s][stamp] for s in symbols]
        opens=[r[1] for r in bars]
        opening_marks=[r[3] for r in bars]
        cashflow=fsum(q*r[6]*r[7]*funding_scale for q,r in zip(qty,bars,strict=True))
        cash-=cashflow
        funding_total+=cashflow
        notional=fsum(q*p for q,p in zip(qty,opening_marks,strict=True))
        equity=cash+notional
        if stamp==start:
            records.append((stamp,equity,cash,tuple(qty)))
        ratio=equity/notional if notional else float('inf')
        if ratio<smallest[0]:smallest=(ratio,stamp)
        if ratio<=maintenance:
            limit_event=(stamp,'open',ratio)
            break
        if stamp%day==offset:
            label=datetime.fromtimestamp(stamp/1000,timezone.utc).date().isoformat()
            target=[targets[label][s] for s in symbols]
            if limit is not None and sum(target)>limit:
                target=[w*limit/sum(target) for w in target]
            if prior!=target or any(abs(q*p/equity-w)>drift for q,p,w in zip(qty,opening_marks,target,strict=True)):
                pending=(stamp+delay_hours*hour,stamp,target)
            prior=target
        if pending is not None and pending[0]==stamp:
            _,signal,target=pending
            pending=None
            if delay_hours==0:
                opens=[anchors['daily_trade_opens'][stamp][s] for s in symbols]
            new_cash,new_qty,price,charges,changes=solve_crypto(cash,qty,opening_marks,opens,target,fee,slip)
            if participation is not None:
                limited=[min(abs(d),bars[i][2]*participation)*(1 if d>=0 else -1) for i,d in enumerate(changes)]
                changes=limited
                new_qty=[q+d for q,d in zip(qty,changes,strict=True)]
                charges=[abs(d*p)*fee for d,p in zip(changes,price,strict=True)]
                new_cash=cash-fsum(d*p+f for d,p,f in zip(changes,price,charges,strict=True))
            for s,b,change,p,f,w in zip(symbols,bars,changes,price,charges,target,strict=True):
                if change and abs(change)>1e-12:
                    if b[2]<=0:
                        raise ValueError(f'order without volume {stamp} {s}')
                    fills.append(dict(timestamp=stamp,signal=signal,symbol=s,delta=change,price=p,fee=f,target=w))
                    trades_notional+=abs(change*p)
            cash,qty=new_cash,new_qty
            targets_executed.append(signal)
        low=fsum(q*r[4] for q,r in zip(qty,bars,strict=True))
        ratio=(cash+low)/low if low else float('inf')
        if ratio<smallest[0]:smallest=(ratio,stamp)
        if ratio<=maintenance:
            limit_event=(stamp,'hour_low',ratio)
            break
        close_stamp=stamp+hour
        settled_20=close_stamp%day==offset
        close_prices=[anchors['daily_mark_closes'][close_stamp][s] for s in symbols] if settled_20 else [r[5] for r in bars]
        marked=fsum(q*p for q,p in zip(qty,close_prices,strict=True))
        wealth=cash+marked
        marks.append((close_stamp,wealth,marked/wealth,(cash+low),cash))
        if settled_20:records.append((close_stamp,wealth,cash,tuple(qty)))
    return dict(fills=fills,records=records,marks=marks,symbols=symbols,min_margin=smallest,
                funding=funding_total,limit_event=limit_event,turnover=trades_notional,
                triggers=targets_executed)


def semi_overlay(market, targets, *, fee, borrow, cap=1.7, causal=False, no_finance=False):
    """Reconstruct V7's financed wrapper, conditional on sealed base sleeve marks and targets."""
    units,cash=1.,0.
    previous=prior_target=None
    ledger=[]
    for day,row in sorted(market.items()):
        op = row['before_open']
        days=(date.fromisoformat(day)-date.fromisoformat(previous)).days if previous else 0
        interest=max(-cash,0)*borrow*days/365.25
        cash-=interest
        before=cash+units*op
        gross=row['gross_open']
        conditions=[gross]
        if not causal:
            conditions.extend((row['gross_post_open']+cap*(op-row['after_open']),
                               row['group_gross']+cap*(op-row['after_group'])))
        maximum=cap*op/max(conditions) if max(conditions)>0 else float('inf')
        requested=targets.get(previous,units*op/before)
        if no_finance:
            requested=min(requested,1.)
        desired=min(requested,maximum)
        carried=units*op/before
        if requested>=1 and requested==prior_target and carried<=maximum and abs(carried-desired)<.02:
            desired=carried
        prior_target=requested
        delta,charge=0.,0.
        if abs(desired*before-units*op)>before*1e-13:
            sign=1. if desired*before>units*op else -1.
            # Solve post-trade equity in marked-dollar space rather than with an order-size update.
            drag=fee*gross/op
            after=(before+sign*drag*units*op)/(1+sign*drag*desired)
            change=desired*after/op-units
            delta=change
            charge=abs(delta)*gross*fee
            units=desired*after/op
            cash-=delta*op+charge
            if abs(cash)<=before*1e-13:cash=0.
        post=cash+units*row['after_open']
        value=cash+units*row['nav']
        lower=min(before,cash+units*op,post,value,cash+units*row['intraday_lower_bound'])
        if min(lower,value,post)<=0:
            return ledger,(day,'insolvent')
        ledger.append(dict(date=day,signal_date=previous,nav=value,cash=cash,units=units,fee=charge,
                           delta=delta,interest=interest,gross_close=units*row['gross_close']/value,
                           gross_post_open=units*row['gross_post_open']/post,
                           low=lower,gross_intraday_upper=units*row['session_gross_upper_notional']/lower))
        previous=day
    return ledger,None
