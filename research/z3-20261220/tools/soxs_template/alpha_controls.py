"""Past-only semiconductor features and independent light-cut/recovery policies."""
import datetime as dt
import math
import statistics

import numpy as np

from .market_controls import build_signals,controller as previous_controller


def features(days,prices,ends):
    q={r['session']:r['close'] for r in prices['QQQ']};spy={r['session']:r['close'] for r in prices['SPY']}
    common=build_signals(days,q,spy,{},{});semi=[r['close'] for r in prices['SOXX']];soxs=[r['close'] for r in prices['SOXS']]
    changes=[0.]+[math.log(semi[i]/semi[i-1]) for i in range(1,len(days))]
    last_weak=False;exit_week=None;clear_weeks=0;result={}
    for i,day in enumerate(days):
        if i<199:continue
        week=dt.date.fromisoformat(day).isocalendar()[:2];weak=common[day]['relative_weak']
        if weak:exit_week=None;clear_weeks=0
        elif last_weak:exit_week=week;clear_weeks=0
        if not weak and exit_week is not None and week>exit_week and day in ends:clear_weeks+=1
        last_weak=weak
        lognet=sum(changes[i-19:i+1]);travel=sum(abs(v) for v in changes[i-19:i+1])
        result[day]={**common[day],
            'sector_relative':semi[i]/semi[i-20]-q[day]/q[days[i-20]],
            'negative_efficiency':lognet/travel if travel else 0.,
            'volatility':statistics.stdev(changes[i-19:i+1]),
            'below50':semi[i]<sum(semi[i-49:i+1])/50,
            'repair':semi[i]>=max(semi[i-4:i+1]) and semi[i]>sum(semi[i-19:i+1])/20
                and semi[i]/semi[i-5]>=q[day]/q[days[i-5]],
            'base_restore_allowed':not weak and (exit_week is None or clear_weeks>=2),
            'soxs_return':soxs[i]/soxs[i-1]-1}
    return result


def calibrate(signals,start,end='2020-12-31'):
    rows=[v for d,v in signals.items() if start<=d<=end]
    if len(rows)<100:raise ValueError('INSUFFICIENT_TRAINING')
    return dict(sector_relative=min(-.01,float(np.quantile([r['sector_relative'] for r in rows],.2))),
        negative_efficiency=min(-.1,float(np.quantile([r['negative_efficiency'] for r in rows],.2))),
        volatility=float(np.quantile([r['volatility'] for r in rows],.75)),
        soxs_shock=max(.15,float(np.quantile([r['soxs_return'] for r in rows],.95))),
        training_start=start,training_end=end,training_rows=len(rows),pressure_budget=.35)


def risks(signal,cal,exposure):
    relative=signal['sector_relative']<=cal['sector_relative'] and signal['below50']
    trend=signal['negative_efficiency']<=cal['negative_efficiency'] and signal['volatility']>=cal['volatility']
    shock=max(cal['soxs_shock'],3*signal['volatility']*math.sqrt(5))
    return dict(relative=relative,trend=trend,pressure=exposure*shock>=cal['pressure_budget'],joint=relative and trend)


def controller(config,signals,cal,ends):
    foundation=previous_controller(dict(signal='relative_weak',action='gate',wait=2,step=1.),signals,ends) if config['foundation']=='relative70' else None
    state=dict(active=False,goal=None,exit_week=None,quota=0.,last_restore_week=None)
    events=[]
    def apply(day,price,shares,nav,pending,base_state):
        if foundation:pending=foundation(day,price,shares,nav,pending,base_state)
        if config.get('family') is None:return pending
        signal=signals[day];risk=risks(signal,cal,shares*price/nav)[config['family']]
        week=dt.date.fromisoformat(day).isocalendar()[:2]
        if risk:
            if not state['active']:
                state.update(active=True,goal=shares,exit_week=None,quota=0.,last_restore_week=None)
                events.append(dict(date=day,event='LIGHT_ENTER',entry_shares=shares))
                qty=-shares*config['cut']
                if qty<0 and (not pending or qty<pending['quantity']):
                    pending=dict(quantity=qty,reason='LIGHT_COVER',signal_date=day,signal_close=price)
                    events.append(dict(date=day,event='LIGHT_COVER',quantity=qty))
            if pending and pending['quantity']>0:pending=None
        else:
            if state['active']:
                state.update(active=False,exit_week=week,quota=max(0.,state['goal']-shares)/2)
                events.append(dict(date=day,event='LIGHT_EXIT'))
            if state['goal'] is not None:
                deficit=max(0.,state['goal']-shares)
                if deficit<=1e-12 or config['recovery']=='none':state['goal']=None
                else:
                    if pending and pending['reason'] in ('RESTORE','REGIME_RESTORE'):pending=None
                    allowed=(not base_state['risk'] and signal['repair'] and day in ends
                        and (not foundation or signal['base_restore_allowed']))
                    if config['recovery']=='staged' and state['last_restore_week'] is not None:
                        allowed=allowed and week>state['last_restore_week'] and week>state['exit_week']
                    if allowed and (not pending or pending['quantity']>=0):
                        qty=deficit if config['recovery']=='fast' else min(deficit,state['quota'])
                        if qty>0 and (not pending or qty>pending['quantity']):
                            pending=dict(quantity=qty,reason='RESTORE',restore_origin='LIGHT',signal_date=day,signal_close=price)
                            state['last_restore_week']=week
                            events.append(dict(date=day,event='LIGHT_RESTORE',quantity=qty))
        return pending
    apply.events=events
    apply.foundation_events=foundation.events if foundation else []
    return apply
