"""Pure one-source breadth actions with reconciled inventory and independent rearming."""
import datetime as dt
import math

from .macro_controls import controller as inventory_controller


def controller(config,signals,price_signals,ends):
    policies={'gate':(0.,'none'),'cut25_none':(.25,'none'),'cut25_half':(.25,'half')}
    if not isinstance(config,dict) or config.get('action') not in policies:
        raise ValueError('INVALID_BREADTH_ACTION')
    cut,recovery=policies[config['action']];source=config.get('source')
    if ((source is not None and (not isinstance(source,str) or not source))
        or isinstance(config.get('cut'),bool) or config.get('cut',cut)!=cut
        or config.get('recovery',recovery)!=recovery or isinstance(config.get('wait'),bool) or config.get('wait',0)!=0):
        raise ValueError('INVALID_BREADTH_POLICY')
    if not isinstance(signals,dict) or not isinstance(price_signals,dict):raise ValueError('INVALID_BREADTH_SIGNALS')

    def date(day):
        if not isinstance(day,str) or dt.date.fromisoformat(day).isoformat()!=day:raise ValueError('INVALID_BREADTH_DATE')
        return day

    def number(value):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
            raise ValueError('INVALID_BREADTH_NUMBER')
        return value

    if not isinstance(ends,(set,frozenset,list,tuple)):raise ValueError('INVALID_BREADTH_CALENDAR')
    ends={date(day) for day in ends};feed={};events=[]
    base=inventory_controller(dict(cut=cut,recovery=recovery,wait=0),feed,price_signals,ends)
    state=dict(active=False,armed=True,last_day=None,last_shares=0.,last_order=0.)

    def apply(day,price,shares,nav,pending,base_state):
        date(day);number(price);number(shares);number(nav)
        if price<=0 or shares<0 or nav<=0:raise ValueError('INVALID_BREADTH_ACCOUNT')
        if state['last_day'] is not None and day<=state['last_day']:raise ValueError('UNSORTED_BREADTH_SESSIONS')
        if not isinstance(base_state,dict) or not isinstance(base_state.get('risk'),bool) or not isinstance(base_state.get('restore_pending',False),bool):
            raise ValueError('INVALID_BREADTH_BASE_STATE')
        if pending is not None:
            if not isinstance(pending,dict) or not isinstance(pending.get('reason'),str) or not pending['reason']:
                raise ValueError('INVALID_BREADTH_PENDING')
            if number(pending.get('quantity')) < -shares-1e-9:raise ValueError('BREADTH_COVER_EXCEEDS_INVENTORY')
        signal=signals.get(day,{})
        if not isinstance(signal,dict):raise ValueError('INVALID_BREADTH_SIGNAL')
        for key in ('known','trigger','clear','reset'):
            default=None if signal.get('known',False) and key!='known' else False
            if not isinstance(signal.get(key,default),bool):raise ValueError('INVALID_BREADTH_SIGNAL_FLAG')
        price_signal=price_signals.get(day,{})
        if not isinstance(price_signal,dict) or not isinstance(price_signal.get('base_restore_allowed',False),bool):
            raise ValueError('INVALID_BREADTH_PRICE_GATE')
        if state['last_day'] is not None and not math.isclose(shares-state['last_shares'],state['last_order'],rel_tol=1e-9,abs_tol=1e-8):
            raise ValueError('UNRECONCILED_BREADTH_SHARES')
        known=signal.get('known',False);audit=[]
        if known and signal.get('reset',False) and not state['armed']:
            state['armed']=True;audit.append(dict(date=day,event='MACRO_REARMED'))
        if (known and day in ends and not state['active'] and signal.get('trigger',False) and not state['armed']):
            audit.append(dict(date=day,event='MACRO_REENTRY_SUPPRESSED'))
        clear=known and signal.get('clear',False)
        trigger=(not clear if state['active'] else signal.get('trigger',False) and state['armed']) if known else False
        feed[day]=dict(known=known,trigger=trigger,clear=clear)
        before=len(base.events);intent=base(day,price,shares,nav,pending,base_state)
        fresh=base.events[before:]
        for event in fresh:
            if event['event']=='MACRO_ENTER':state.update(active=True,armed=False)
            elif event['event']=='MACRO_EXIT':state['active']=False
        for event in audit+fresh:
            events.append({**event,'source':source} if source is not None else event)
        state.update(last_day=day,last_shares=shares,last_order=intent['quantity'] if intent else 0.)
        return intent

    apply.events=events
    return apply
