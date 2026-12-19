"""Pure per-source entry gates; frozen fast exits and inventory controls are reused."""
import math

from .macro_release import controller as release_controller


def controller(config,signals,price_signals,ends):
    if (config.get('source') not in ('credit','rates','both') or config.get('rearm') not in ('level','reset')
        or config.get('cut')!=.5 or config.get('release')!='driver_fast'
        or config.get('recovery')!='half' or config.get('wait')!=0):
        raise ValueError('INVALID_MACRO_REARM_POLICY')
    selected=('credit','rates') if config['source']=='both' else (config['source'],)
    feed={};base=release_controller(config,feed,price_signals,ends)
    armed={name:True for name in selected};state=dict(active=False,drivers=set());events=[]

    def value(feature,key):
        number=feature.get(key)
        if isinstance(number,bool) or not isinstance(number,(int,float)) or not math.isfinite(number):
            raise ValueError('INVALID_MACRO_REARM_FEATURE')
        return number

    def apply(day,price,shares,nav,pending,base_state):
        inputs=signals.get(day,{}).get('inputs',{})
        credit=inputs.get('BAMLH0A0HYM2') or {};real=inputs.get('DFII10') or {};dollar=inputs.get('DTWEXBGS') or {}
        known={name:False for name in ('credit','rates')};raw={name:False for name in known}
        zero={name:False for name in known};fast={name:False for name in known}
        if 'credit' in selected and credit.get('known',False):
            change=value(credit,'change');declines=credit.get('two_declines')
            if not isinstance(declines,bool):raise ValueError('INVALID_MACRO_REARM_FEATURE')
            known['credit']=True;raw['credit']=change>=.50;zero['credit']=change<=0;fast['credit']=declines
        if 'rates' in selected and real.get('known',False) and dollar.get('known',False):
            rate_change=value(real,'change');dollar_change=value(dollar,'change')
            known['rates']=True;raw['rates']=rate_change>=.25 and dollar_change>=.02
            zero['rates']=rate_change<=0 or dollar_change<=0
            fast['rates']=value(real,'change5')<=0 or value(dollar,'change5')<=0
        complete=all(known[name] for name in selected);audit=[]
        if config['rearm']=='reset':
            for name in selected:
                if known[name] and zero[name] and not armed[name]:
                    armed[name]=True;audit.append(dict(date=day,event='MACRO_REARMED',source=name))
        fired={name for name in selected if raw[name] and (config['rearm']=='level' or armed[name])}
        if config['rearm']=='reset' and complete and day in ends:
            suppressed={name for name in selected if raw[name] and not armed[name]
                        and (not state['active'] or name not in state['drivers'])}
            for name in sorted(suppressed):audit.append(dict(date=day,event='MACRO_REENTRY_SUPPRESSED',source=name))
        feed[day]=dict(known=complete,credit_trigger='credit' in fired,rates_trigger='rates' in fired,
                       zero=zero,fast=fast)
        joined=fired-state['drivers'] if state['active'] and complete and day in ends else set()
        before=len(base.events)
        intent=base(day,price,shares,nav,pending,base_state)
        fresh=base.events[before:];used=joined;cause='RISK_ACTIVE'
        if joined:state['drivers'].update(joined)
        for event in fresh:
            if event['event']=='MACRO_ENTER':
                state.update(active=True,drivers=set(event['drivers']));used=state['drivers'].copy();cause='ENTER'
            elif event['event']=='MACRO_EXIT':
                state.update(active=False,drivers=set(event['drivers']))
        events.extend(audit);events.extend(fresh)
        for name in sorted(used):
            if config['rearm']=='reset':armed[name]=False
            events.append(dict(date=day,event='MACRO_SOURCE_JOINED',source=name,cause=cause))
        return intent

    apply.events=events
    return apply
