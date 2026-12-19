"""Pure weekly macro overlay; compose it after the original price controls."""
import datetime as dt
import math


def controller(config,macro_signals,price_signals,ends):
    """Consume every session in order; prior frozen intent fills before the next call."""
    cut=0. if config.get('action')=='gate' else config['cut']
    recovery=config['recovery'];wait=config['wait']
    if cut not in (0.,.1,.25,.5) or recovery not in ('none','full','half') or wait not in (0,1):
        raise ValueError('INVALID_MACRO_POLICY')
    state=dict(active=False,entry_shares=0.,remaining=0.,quota=0.,batches=0,
               clear_anchor=None,last_restore_week=None,last_day=None,last_shares=0.,
               prior_base_cover=0.,prior_extra_cover=0.)
    events=[]

    def apply(day,price,shares,nav,pending,base_state):
        if (not all(math.isfinite(v) for v in (price,shares,nav)) or price<=0 or shares<0 or nav<=0):
            raise ValueError('INVALID_MACRO_ACCOUNT')
        if state['last_day'] is not None and day<=state['last_day']:
            raise ValueError('UNSORTED_MACRO_SESSIONS')
        if pending and (not math.isfinite(pending['quantity']) or pending['quantity'] < -shares-1e-9):
            raise ValueError('INVALID_MACRO_PENDING')
        week=dt.date.fromisoformat(day).isocalendar()[:2]
        if state['last_day'] is not None:
            change=shares-state['last_shares']
            # Original covers consume their share first; only the incremental fill belongs to macro.
            added=min(state['prior_extra_cover'],max(0.,-change-state['prior_base_cover']))
            if added>0:
                state['remaining']+=added
                events.append(dict(date=day,event='MACRO_COVER_FILLED',quantity=added))
            if change>0 and state['remaining']>0:
                offset=min(change,state['remaining']);state['remaining']-=offset
                events.append(dict(date=day,event='MACRO_INVENTORY_OFFSET',quantity=offset))
        state.update(last_day=day,last_shares=shares,prior_base_cover=0.,prior_extra_cover=0.)
        signal=macro_signals.get(day,{})
        known=signal.get('known',False)
        clear=known and signal.get('clear',False)
        if not clear:state['clear_anchor']=None
        if not known:
            if pending and pending['quantity']>0:pending=None
            events.append(dict(date=day,event='MACRO_DATA_BLOCKED_NO_NEW_SHORTS'))
            return pending

        if day in ends:
            if signal.get('trigger',False):
                if not state['active']:
                    state.update(active=True,entry_shares=shares,remaining=0.,quota=0.,batches=0,
                                 clear_anchor=None,last_restore_week=None)
                    events.append(dict(date=day,event='MACRO_ENTER',entry_shares=shares))
                    base_cover=max(0.,-pending['quantity']) if pending else 0.
                    cover=shares*cut
                    if cover>base_cover:
                        pending=dict(quantity=-cover,reason='MACRO_COVER',signal_date=day,signal_close=price)
                        state.update(prior_base_cover=base_cover,prior_extra_cover=cover-base_cover)
                        events.append(dict(date=day,event='MACRO_COVER',quantity=-cover,
                                           extra_quantity=cover-base_cover))
            elif state['active'] and clear:
                ready=wait==0 or (state['clear_anchor'] is not None and week>state['clear_anchor'])
                if ready:
                    state.update(active=False,quota=state['remaining']/2,batches=0,last_restore_week=None)
                    events.append(dict(date=day,event='MACRO_EXIT',unrestored=state['remaining']))
                else:state['clear_anchor']=week

        if state['active']:
            if pending and pending['quantity']>0:pending=None
        elif state['remaining']>1e-12 and recovery!='none' and day in ends and clear:
            allowed=(not base_state['risk'] and not base_state.get('restore_pending',False)
                     and price_signals.get(day,{}).get('base_restore_allowed',False)
                     and (not pending or pending['quantity']>=0))
            if recovery=='half':
                allowed=allowed and state['batches']<2 and (
                    state['last_restore_week'] is None or week>state['last_restore_week'])
            if allowed:
                qty=state['remaining'] if recovery=='full' else min(state['remaining'],state['quota'])
                if qty>0 and (not pending or qty>pending['quantity']):
                    pending=dict(quantity=qty,reason='RESTORE',restore_origin='MACRO',
                                 signal_date=day,signal_close=price)
                    state.update(last_restore_week=week,batches=state['batches']+1)
                    events.append(dict(date=day,event='MACRO_RESTORE',quantity=qty))
        return pending

    apply.events=events
    return apply
