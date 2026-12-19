"""Pure cash-flow-aware research account; historical engines remain unchanged."""
import datetime as dt
import math

from . import engine
from .research import decider


def simulate(bars,ends,parameters=None,*,borrow=0.,extra_slippage=0.,trade_start=None,
             trend_risk=True,warmup_weeks=8,shock_trigger=None,shock_cut=.1,
             risk_control=None,dividends=None,cash_rate=0.,margin=None,extended_restore=True):
    if not (0<=borrow<=1 and 0<=extra_slippage<1 and 0<=cash_rate<=1):raise ValueError('INVALID_COST')
    decide=decider(parameters or {});rules={**engine.RULES,**(parameters or {})}
    cash=rules['initial_equity'];shares=0.;state=engine.initial_state();weekly=[]
    pending=None;previous=None;ledger=[];fills=[];last_shock=-5
    for index,bar in enumerate(bars):
        day=bar['date'];price=bar['close'];fee=charge=distribution=interest=0.
        if not all(math.isfinite(bar[k]) and bar[k]>0 for k in ('open','high','low','close')):raise ValueError('INVALID_BAR')
        if not bar['low']<=min(bar['open'],price)<=max(bar['open'],price)<=bar['high']:raise ValueError('INVALID_OHLC')
        if previous:
            gap=(dt.date.fromisoformat(day)-dt.date.fromisoformat(previous['date'])).days
            if gap<=0:raise ValueError('UNSORTED_BARS')
            charge=shares*previous['close']*borrow*gap/365.25
            # Hypothetical eligible cash excludes 150% of the previous short notional.
            interest=max(0.,cash-1.5*shares*previous['close'])*cash_rate*gap/365.25
            distribution=shares*(dividends or {}).get(day,0.)
            cash+=interest-charge-distribution
        def fail(event,mark):
            ledger.append(dict(date=day,cash=cash,short_shares=shares,close=mark,source_close=price,
                nav=cash-shares*mark,exposure=None,fee=fee,borrow_charge=charge,
                distribution_charge=distribution,cash_interest=interest,event=event))
            return dict(status='INSOLVENT' if 'EQUITY' in event else 'MARGIN_STRESS_FAILED',ledger=ledger,fills=fills,pending=None)
        open_nav=cash-shares*bar['open']
        if open_nav<=0:return fail('OPEN_EQUITY_NONPOSITIVE',bar['open'])
        if margin is not None and open_nav<=margin*shares*bar['open']:return fail('OPEN_MARGIN_STRESS',bar['open'])
        if pending:
            qty=pending['quantity']
            if qty < -shares-1e-9:raise ValueError('COVER_EXCEEDS_INVENTORY')
            restoration=pending['reason']=='RESTORE' or (extended_restore and pending['reason']=='REGIME_RESTORE')
            slip=extra_slippage+(rules['restore_slippage'] if restoration else 0.)
            execution=bar['open']*(1-slip if qty>0 else 1+slip)
            fee=abs(qty)*execution*rules['fee_rate'];cash+=qty*execution-fee;shares=max(0.,shares+qty)
            fills.append({**pending,'execution_date':day,'execution_price':execution,'fee':fee});pending=None
        nav=cash-shares*price;low_nav=cash-shares*bar['high']
        if cash-shares*bar['open']<=0:return fail('OPEN_EQUITY_NONPOSITIVE',bar['open'])
        if low_nav<=0:return fail('INTRADAY_EQUITY_ZERO',cash/shares)
        if margin is not None and low_nav<=margin*shares*bar['high']:return fail('INTRADAY_MARGIN_STRESS',bar['high'])
        if day in ends:
            weekly.append(price)
            if len(weekly)>=warmup_weeks and (trade_start is None or day>=trade_start):
                if trend_risk:intent=decide(weekly,shares,nav,state)
                else:
                    qty=max(0.,rules['base_target']*nav/price-shares)
                    intent=dict(quantity=qty,reason='REFILL' if qty else 'HOLD',signal_close=price,state=state)
                state=intent['state']
                if intent['quantity']!=0:pending={**{k:v for k,v in intent.items() if k!='state'},'signal_date':day}
        if (shares>0 and previous and shock_trigger is not None and index-last_shock>=5
                and price/previous['close']-1>=shock_trigger-1e-12):
            qty=-shares*shock_cut
            if not pending or qty<pending['quantity']:pending=dict(quantity=qty,reason='DAILY_SHOCK_PROTECTION',signal_close=price,signal_date=day)
            last_shock=index
        if risk_control is not None and (trade_start is None or day>=trade_start):pending=risk_control(day,price,shares,nav,pending,state)
        ledger.append(dict(date=day,cash=cash,short_shares=shares,close=price,nav=nav,
            exposure=shares*price/nav,fee=fee,borrow_charge=charge,intraday_low_nav=low_nav,
            distribution_charge=distribution,cash_interest=interest))
        previous=bar
    return dict(status='PASS_PRICE_PROXY',ledger=ledger,fills=fills,pending=pending)


def adjusted_dividends(actions,symbol,end):
    splits=[r for k in ('forward_splits','reverse_splits') for r in actions.get(k,[]) if r['symbol']==symbol and r['ex_date']<=end]
    values={}
    for row in actions.get('cash_dividends',[]):
        if row['symbol']!=symbol or row['ex_date']>end:continue
        rate=float(row['rate'])
        if not math.isfinite(rate) or rate<0:raise ValueError('INVALID_DISTRIBUTION')
        factor=math.prod(float(s['old_rate'])/float(s['new_rate']) for s in splits if s['ex_date']>row['ex_date'])
        values[row['ex_date']]=values.get(row['ex_date'],0.)+rate*factor
    return values
