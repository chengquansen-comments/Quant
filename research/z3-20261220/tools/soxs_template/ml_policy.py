"""Twenty-session interventions with original portfolio and recovery constraints."""
import datetime as dt
import math
from .breadth_controls import controller as inventory_controller
from .ml_models import RISK_FLOOR


def controller(action,forecasts,price_signals,ends,days,*,restore_decider=None):
    if action not in ('gate','cut25'):raise ValueError('INVALID_ML_ACTION')
    weeks=set(ends);calendar={d:i for i,d in enumerate(days)};feed={};events=[]
    # Every session permits the known expiry; entries and extra restores still need a real week end.
    restore_prices={d:{**v,'base_restore_allowed':v['base_restore_allowed'] and d in weeks} for d,v in price_signals.items()}
    base=inventory_controller(dict(action='gate' if action=='gate' else 'cut25_half',source='ML'),feed,restore_prices,set(days))
    state=dict(expiry=None,last_prediction=None,remaining=0.,last_shares=None,postpone_week=None)
    def apply(day,p,q,nav,pending,base_state):
        index=calendar[day];row=forecasts.get(day)
        if row is not None:
            for name in ('gate_gain','cut_gain','tail_loss'):
                value=row.get(name)
                if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
                    raise ValueError('INVALID_ML_FORECAST')
            value=row.get('threshold')
            if value is not None and (isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0):
                raise ValueError('INVALID_ML_THRESHOLD')
            if row.get('fit_before',day)>day:raise ValueError('FUTURE_ML_MODEL')
            state['last_prediction']=row
        latest=state['last_prediction']
        gain=latest['gate_gain' if action=='gate' else 'cut_gain'] if latest else None
        threshold=latest.get('threshold') if latest else None
        raw=(day in weeks and row is not None and threshold is not None and gain>threshold and latest['tail_loss']>=RISK_FLOOR)
        active=state['expiry'] is not None
        expired=active and index>=state['expiry']
        feed[day]=dict(known=True,trigger=raw if not active else not expired,
            clear=not active or expired,reset=not latest or threshold is None or gain<=0)
        if restore_decider is not None:
            remaining=max(0.,state['remaining']-max(0.,q-(state['last_shares'] if state['last_shares'] is not None else q)))
            allowed=restore_prices.get(day,{}).get('base_restore_allowed',False)
            can_restore=(not active or expired) and allowed and not base_state['risk'] and not base_state.get('restore_pending',False) and remaining>1e-12 and (not pending or pending['quantity']>=0)
            if can_restore:
                decision=restore_decider(day,p,q,nav,remaining)
                if not isinstance(decision,bool):raise ValueError('INVALID_ML_RESTORE_DECISION')
                week=dt.date.fromisoformat(day).isocalendar()[:2]
                if state['postpone_week'] is None and not decision:
                    state['postpone_week']=week;restore_prices[day]['base_restore_allowed']=False
                elif state['postpone_week'] is not None and week<=state['postpone_week']:
                    restore_prices[day]['base_restore_allowed']=False
        before=len(base.events);intent=base(day,p,q,nav,pending,base_state)
        fresh=base.events[before:]
        for event in fresh:
            if event['event']=='MACRO_ENTER':state.update(expiry=index+20,remaining=0.,postpone_week=None)
            elif event['event']=='MACRO_EXIT':state['expiry']=None
            elif event['event']=='MACRO_COVER_FILLED':state['remaining']+=event['quantity']
            elif event['event']=='MACRO_INVENTORY_OFFSET':state['remaining']=max(0.,state['remaining']-event['quantity'])
            elif event['event']=='MACRO_RESTORE':state['postpone_week']=None
        events.extend(fresh);state['last_shares']=q
        return intent
    apply.events=events
    return apply
