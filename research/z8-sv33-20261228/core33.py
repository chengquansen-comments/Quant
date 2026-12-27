"""SV33 signal-only reducer. No account data access or trade execution."""
from datetime import date

def relative_gate(config,prices,ends,policy):
    # Only the gate path of the former multi-purpose controller is enabled.
    assert config['foundation']=='relative70' and config.get('family')is None
    goal=exit_week=restore=None
    active=was_risk=False
    clear=quota=0
    def apply(day,price,qty,nav,order,state):
        nonlocal goal,exit_week,restore,active,was_risk,clear,quota
        opts=policy(day)
        if state['risk'] and not was_risk:restore=max(0.,state.get('entry_shares',qty))
        was_risk=state['risk']
        if order and order['reason']=='RESTORE' and restore is not None:
            room=restore-max(0.,qty)
            order=dict(order,quantity=min(room,order['quantity'])) if room>0 else None
            restore=None
        week=date.fromisoformat(day).isocalendar()[:2]
        weak=prices[day]['relative_weak']
        if weak is None:
            clear=0;exit_week=week
            return None if order and order['quantity']>0 else order
        if weak:
            if not active:
                active=True;goal=qty;clear=0;quota=0.;exit_week=None
            return None if order and order['quantity']>0 else order
        if active:
            active=False;exit_week=week;clear=0;quota=max(0.,goal-qty)
            if not quota:goal=None
        if goal is None:return order
        if order and order['reason']=='RESTORE':order=None
        if state['risk'] or day not in ends:return order
        if exit_week and week>exit_week:clear+=1
        rest=max(0.,goal-qty)
        if not rest:goal=None
        elif clear>=(0 if 'immediate'in opts else 2) and 'noRegimeRestore'not in opts:
            change=min(rest,quota)
            if change>0 and (not order or 0<=order['quantity']<change):
                return dict(quantity=change,reason='REGIME_RESTORE',signal_close=price,signal_date=day)
        return order
    return apply

def risk_flags(row,on_week,opts):
    if row is None or 'noML'in opts:return False,True
    gain=row['cut_gain'];floor=row.get('threshold')
    reset=floor is None or gain<=0
    if floor is None or not on_week or gain<=floor:return False,reset
    if 'gainOnly'in opts:return True,reset
    cutoff=.10
    for tag,bound in [('floor02',.02),('floor04',.04),('floor07',.07),('floor13',.13)]:
        if tag in opts:cutoff=bound
    return row['tail_loss']>=cutoff,reset

def risk_adapter(inventory,mode,signals,price,ends,days,policy,trace):
    assert mode=='cut25'
    weeks=set(ends)
    allowed={d:{'base_restore_allowed':q['base_restore_allowed'] and d in weeks}for d,q in price.items()}
    feed={};events=[]
    base=inventory(dict(action='cut25_half',source='ML'),feed,allowed,set(days))
    calendar={d:i for i,d in enumerate(days)}
    expiry=None;reset=True
    def apply(d,p,q,nav,order,state):
        nonlocal expiry,reset
        row=signals.get(d);flags=policy(d)
        if row is not None:
            if row.get('fit_before',d)>d:raise ValueError('future model')
            trigger,reset=risk_flags(row,d in weeks,flags)
        else:trigger=False
        if 'noML' in flags:trigger=False;reset=True
        clear=expiry is None or calendar[d]>=expiry
        feed[d]=dict(known=True,trigger=trigger if expiry is None else not clear,clear=clear,reset=reset)
        before=len(base.events)
        value=base(d,p,q,nav,order,state)
        del feed[d]
        for x in base.events[before:]:
            if x['event']=='MACRO_ENTER':expiry=calendar[d]+20
            if x['event']=='MACRO_EXIT':expiry=None
            events.append(x)
            trace.append((d,x['event']))
        return value
    apply.events=events
    return apply

def decisions(symbol,signals,policy):
    assert symbol=='SMH'
    result={};state=month=None
    weak=False;cold=0
    for d,bars in signals.items():
        r=bars[symbol];opts=policy(d)
        bull=r['bull'];above=r['above200'];prior=state
        if bull and r['relative']<0:weak=True
        elif month!=d[:7]and r['relative']>=0:weak=False
        month=d[:7]
        previous=None if r['flip']else state
        age=0 if r['flip']else cold
        defense=.90 if bull else .50
        deep=r['dd']>=(.20 if bull else .40)
        if (previous=='TOP'and above)or ('noTop'not in opts and r['top']):
            state,target,size='TOP','SPY',.90
        elif not above and r['dd']<.15:
            state,target,size='CASH',None,0.
        elif not above and deep and 'noShallow'not in opts and r['dd252']<.30:
            state,target,size='SHALLOW_DEEP',symbol,defense
        elif not above and not deep and ('noAbove20'in opts or not r['above20']):
            state,target,size='DEFENSE',symbol,defense
        else:
            state='DEEP' if not above and deep else ('ATTACK' if r['dd']>=.15 else 'NORMAL')
            target='SOXL' if state!='NORMAL' or bull else symbol
            size=.99 if target=='SOXL'else .50
            if target=='SOXL' and bull and weak and 'noWeak'not in opts:
                state,target,size=('RELATIVE',symbol,.99)if above else ('RELATIVE_CASH',None,0.)
            elif state in ('NORMAL','ATTACK') and age and (
                 ('noAge'not in opts and not bull and age==1)or ('noSlope'not in opts and not r['rising20'])):
                state,target,size=('WAIT',symbol,defense)if previous in ('DEFENSE','SHALLOW_DEEP','WAIT')else ('WAIT_CASH',None,0.)
        if 'noSahm'not in opts and r['sahm']is not None and r['sahm']>=.5 and not above and not r['above50']:
            state,target,size='SAHM',None,0.
        elif target=='SOXL' and 'noBubble'not in opts and r['bubble']:
            state,target,size=('BUBBLE',symbol,.5)if above and r['above50']else ('BUBBLE',None,0.)
        cold=0 if target=='SOXL'else min(2,age+1)
        tolerance=.20 if state==prior=='NORMAL'else .05
        if target==symbol:target,size,tolerance='SOXS',-size/3,tolerance/3
        result[d]=state,target,size,tolerance
    return result

