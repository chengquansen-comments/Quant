"""Pure source budgets with one-way risk upgrades and separately reconciled recovery."""
import datetime as dt
import math


def controller(config,signals,price_signals,ends):
    def number(value):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
            raise ValueError('INVALID_SOURCE_BUDGET_NUMBER')
        return value

    def date(value):
        if not isinstance(value,str) or dt.date.fromisoformat(value).isoformat()!=value:
            raise ValueError('INVALID_SOURCE_BUDGET_DATE')
        return value

    if not isinstance(config,dict) or config.get('recovery')!='half':raise ValueError('INVALID_SOURCE_BUDGET_POLICY')
    cuts={name:number(config.get(name+'_cut')) for name in ('credit','rates')}
    if cuts['credit'] not in (.25,.5) or cuts['rates'] not in (0.,.1,.25,.5):
        raise ValueError('INVALID_SOURCE_BUDGET_POLICY')
    if not isinstance(signals,dict) or not isinstance(price_signals,dict):raise ValueError('INVALID_SOURCE_BUDGET_SIGNALS')
    ends={date(d) for d in ends};armed=dict(credit=True,rates=True);events=[]
    state=dict(active=False,drivers=set(),entry_shares=0.,cut=0.,remaining=0.,quota=0.,batches=0,
        last_restore_week=None,last_day=None,last_shares=0.,prior_order=0.,prior_base_cover=0.,prior_extra_cover=0.,prior_source=None)

    def apply(day,price,shares,nav,pending,base_state):
        date(day);number(price);number(shares);number(nav)
        if price<=0 or shares<0 or nav<=0:raise ValueError('INVALID_SOURCE_BUDGET_ACCOUNT')
        if state['last_day'] is not None and day<=state['last_day']:raise ValueError('UNSORTED_SOURCE_BUDGET_SESSIONS')
        if not isinstance(base_state,dict) or not isinstance(base_state.get('risk'),bool) or not isinstance(base_state.get('restore_pending',False),bool):
            raise ValueError('INVALID_SOURCE_BUDGET_BASE_STATE')
        if pending is not None:
            if not isinstance(pending,dict) or not isinstance(pending.get('reason'),str) or not pending['reason']:
                raise ValueError('INVALID_SOURCE_BUDGET_PENDING')
            if number(pending.get('quantity')) < -shares-1e-9:raise ValueError('SOURCE_BUDGET_COVER_EXCEEDS_INVENTORY')
        row=signals.get(day,{})
        if not isinstance(row,dict) or not isinstance(row.get('inputs',{}),dict):raise ValueError('INVALID_SOURCE_BUDGET_SIGNAL')
        inputs=row.get('inputs',{});parts={}
        for name in ('BAMLH0A0HYM2','DFII10','DTWEXBGS'):
            part=inputs.get(name)
            if part is not None and (not isinstance(part,dict) or not isinstance(part.get('known',False),bool)):
                raise ValueError('INVALID_SOURCE_BUDGET_FEATURE')
            parts[name]=part or {}
        credit,real,dollar=(parts[n] for n in ('BAMLH0A0HYM2','DFII10','DTWEXBGS'))
        known=dict(credit=credit.get('known',False),rates=real.get('known',False) and dollar.get('known',False))
        raw=dict(credit=False,rates=False);zero=raw.copy();fast=raw.copy()
        if known['credit']:
            change=number(credit.get('change'));declines=credit.get('two_declines')
            if not isinstance(declines,bool):raise ValueError('INVALID_SOURCE_BUDGET_FEATURE')
            raw['credit']=change>=.5;zero['credit']=change<=0;fast['credit']=declines
        if known['rates']:
            r=number(real.get('change'));d=number(dollar.get('change'))
            raw['rates']=r>=.25 and d>=.02;zero['rates']=r<=0 or d<=0
            fast['rates']=number(real.get('change5'))<=0 or number(dollar.get('change5'))<=0
        price_signal=price_signals.get(day,{})
        if not isinstance(price_signal,dict) or not isinstance(price_signal.get('base_restore_allowed',False),bool):
            raise ValueError('INVALID_SOURCE_BUDGET_PRICE_GATE')
        if state['last_day'] is not None:
            change=shares-state['last_shares']
            if not math.isclose(change,state['prior_order'],rel_tol=1e-9,abs_tol=1e-8):
                raise ValueError('UNRECONCILED_SOURCE_BUDGET_SHARES')
            added=min(state['prior_extra_cover'],max(0.,-change-state['prior_base_cover']))
            if added>0:
                state['remaining']+=added
                events.append(dict(date=day,event='MACRO_COVER_FILLED',quantity=added,source=state['prior_source']))
            if change>0 and state['remaining']>0:
                offset=min(change,state['remaining']);state['remaining']-=offset
                events.append(dict(date=day,event='MACRO_INVENTORY_OFFSET',quantity=offset))
        state.update(last_day=day,last_shares=shares,prior_order=0.,prior_base_cover=0.,prior_extra_cover=0.,prior_source=None)
        for name in armed:
            if known[name] and zero[name] and not armed[name]:
                armed[name]=True;events.append(dict(date=day,event='MACRO_REARMED',source=name))
        complete=all(known.values());week=dt.date.fromisoformat(day).isocalendar()[:2]
        fired={name for name in armed if raw[name] and armed[name]};used=set();cause='RISK_ACTIVE'
        if not complete:
            if pending and pending['quantity']>0:pending=None
            events.append(dict(date=day,event='MACRO_DATA_BLOCKED_NO_NEW_SHORTS'))
        else:
            clear=all(fast[name] for name in state['drivers']);cover_due=False;cover_source=None;escalation=None
            if day in ends:
                for name in armed:
                    if raw[name] and not armed[name] and (not state['active'] or name not in state['drivers']):
                        events.append(dict(date=day,event='MACRO_REENTRY_SUPPRESSED',source=name))
                if not state['active'] and fired:
                    state.update(active=True,drivers=fired.copy(),entry_shares=shares,cut=max(cuts[n] for n in fired),
                        remaining=0.,quota=0.,batches=0,last_restore_week=None)
                    used=fired;cause='ENTER';cover_due=True
                    events.append(dict(date=day,event='MACRO_ENTER',entry_shares=shares,drivers=sorted(fired),cut=state['cut']))
                elif state['active']:
                    used=fired-state['drivers'];state['drivers'].update(used)
                    clear=all(fast[name] for name in state['drivers'])
                    target=max(cuts[n] for n in state['drivers'])
                    if target>state['cut']:
                        escalation=dict(date=day,event='MACRO_BUDGET_ESCALATE',from_cut=state['cut'],to_cut=target,
                            source=min(n for n in state['drivers'] if cuts[n]==target),drivers=sorted(state['drivers']),
                            cover_scheduled=False,target_cover=state['entry_shares']*target)
                        events.append(escalation)
                        state['cut']=target;cover_due=not clear
                    if clear:
                        state.update(active=False,quota=state['remaining']/2,batches=0,last_restore_week=None)
                        events.append(dict(date=day,event='MACRO_EXIT',unrestored=state['remaining'],drivers=sorted(state['drivers'])))
                if cover_due:
                    cover_source=min(n for n in state['drivers'] if cuts[n]==state['cut'])
                    cover=min(shares,max(0.,state['entry_shares']*state['cut']-max(0.,state['entry_shares']-shares)))
                    base_cover=max(0.,-pending['quantity']) if pending else 0.
                    if cover>base_cover:
                        if escalation is not None:escalation['cover_scheduled']=True
                        pending=dict(quantity=-cover,reason='MACRO_COVER',signal_date=day,signal_close=price)
                        state.update(prior_base_cover=base_cover,prior_extra_cover=cover-base_cover,prior_source=cover_source)
                        events.append(dict(date=day,event='MACRO_COVER',quantity=-cover,extra_quantity=cover-base_cover,
                            source=cover_source,drivers=sorted(state['drivers'])))
            if state['active']:
                if pending and pending['quantity']>0:pending=None
            elif (state['remaining']>1e-12 and day in ends and clear and not base_state['risk']
                  and not base_state.get('restore_pending',False) and price_signal.get('base_restore_allowed',False)
                  and (not pending or pending['quantity']>=0) and state['batches']<2
                  and (state['last_restore_week'] is None or week>state['last_restore_week'])):
                quantity=min(state['remaining'],state['quota'])
                if quantity>0 and (not pending or quantity>pending['quantity']):
                    pending=dict(quantity=quantity,reason='RESTORE',restore_origin='MACRO',signal_date=day,signal_close=price)
                    state.update(last_restore_week=week,batches=state['batches']+1)
                    events.append(dict(date=day,event='MACRO_RESTORE',quantity=quantity))
        for name in sorted(used):
            armed[name]=False;events.append(dict(date=day,event='MACRO_SOURCE_JOINED',source=name,cause=cause))
        state['prior_order']=pending['quantity'] if pending else 0.
        return pending

    apply.events=events
    return apply
