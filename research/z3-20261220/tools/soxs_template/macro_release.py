"""Pure source-specific macro exits, composed with the frozen macro account overlay."""
from .macro_controls import controller as original_controller
from .macro_signals import build_signals, series_features


def driver_signals(days,series,extra_sessions=0):
    """Current-vintage lag proxy; new fast observations share the original availability calendar."""
    original=build_signals(days,series,extra_sessions)['credit_or_rates']
    names=('BAMLH0A0HYM2','DFII10','DTWEXBGS')
    streams={name:series_features(days,series[name]['rows'],name,extra_sessions) for name in names}
    positions={name:{r['date']:i for i,r in enumerate(series[name]['rows'])} for name in names}
    result={}
    for day in days:
        known=original[day]['known'];parts={}
        for name in names:
            feature=streams[name][day]
            if not feature['known']:
                parts[name]=None;continue
            index=positions[name][feature['observation_date']]
            values=[r['value'] for r in series[name]['rows'][max(0,index-5):index+1]]
            if len(values)<6:
                parts[name]=None;known=False;continue
            parts[name]=dict(**feature,change5=values[-1]/values[-6]-1 if name=='DTWEXBGS' else values[-1]-values[-6],
                             two_declines=values[-1]<values[-2]<values[-3])
        row=dict(known=known,inputs=parts)
        if known:
            c,r,d=(parts[n] for n in names)
            row.update(credit_trigger=c['change']>=.50,
                rates_trigger=r['change']>=.25 and d['change']>=.02,
                zero=dict(credit=c['change']<=0,rates=r['change']<=0 or d['change']<=0),
                fast=dict(credit=c['two_declines'],rates=r['change5']<=0 or d['change5']<=0))
            if (row['credit_trigger'] or row['rates_trigger']) != original[day]['trigger']:
                raise ValueError('ORIGINAL_MACRO_ENTRY_CHANGED')
        result[day]=row
    return result


def controller(config,signals,price_signals,ends):
    if config['release'] not in ('driver_zero','driver_fast') or config['cut']!=.5:
        raise ValueError('INVALID_RELEASE_VARIANT')
    feed={};base=original_controller(config,feed,price_signals,ends)
    state=dict(active=False,drivers=set())
    def apply(day,price,shares,nav,pending,base_state):
        signal=signals.get(day,{})
        known=signal.get('known',False)
        fired={name for name in ('credit','rates') if known and signal[name+'_trigger']}
        if known and day in ends:
            if not state['active']:
                if fired:state['drivers']=fired
            else:state['drivers'].update(fired)
        release=signal.get('zero' if config['release']=='driver_zero' else 'fast',{})
        clear=known and all(release.get(name,False) for name in state['drivers'])
        trigger=(not clear if state['active'] else bool(fired) and day in ends) if known else False
        feed[day]=dict(known=known,trigger=trigger,clear=clear)
        before=len(base.events)
        intent=base(day,price,shares,nav,pending,base_state)
        for event in base.events[before:]:
            if event['event']=='MACRO_ENTER':
                state['active']=True;event['drivers']=sorted(state['drivers'])
            elif event['event']=='MACRO_EXIT':
                state['active']=False;event['drivers']=sorted(state['drivers'])
        return intent
    apply.events=base.events
    return apply
