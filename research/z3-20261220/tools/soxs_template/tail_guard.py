"""Pure conditional exposure protection; original controls remain untouched."""
import datetime as dt

from .alpha_controls import controller as foundation_controller,risks


def controller(config,signals,cal,ends):
    foundation=foundation_controller(dict(foundation=config['foundation']),signals,cal,ends)
    state=dict(active=False,clear=0,goal=None,exit_week=None,quota=0.,last_restore_week=None)
    events=[]
    def apply(day,price,shares,nav,pending,base_state):
        pending=foundation(day,price,shares,nav,pending,base_state)
        signal=signals[day];week=dt.date.fromisoformat(day).isocalendar()[:2]
        bearish=True if config['signal']=='always' else risks(signal,cal,shares*price/nav)[config['signal']]
        if bearish:
            if not state['active']:
                state.update(goal=None,quota=0.,last_restore_week=None)
            state['active']=True;state['clear']=0
        elif state['active']:
            state['clear']+=1
            if state['clear']>=max(1,config['clear_days']):
                state['active']=False;state['exit_week']=week;state['last_restore_week']=None
                state['quota']=max(0.,(state['goal'] or shares)-shares)/2
                events.append(dict(date=day,event='TAIL_RELEASE'))
        protected=state['active']
        if protected:
            allowed=config['cap']*nav/price-shares
            intended=pending['quantity'] if pending else 0.
            if intended>allowed:
                if allowed<0:
                    if state['goal'] is None:
                        state['goal']=shares;events.append(dict(date=day,event='TAIL_INVENTORY_CAPTURE',shares=shares))
                    reason='TAIL_COVER'
                else:
                    reason=pending['reason'] if pending else 'REFILL'
                pending=dict(quantity=allowed,reason=reason,signal_date=day,signal_close=price) if allowed else None
                events.append(dict(date=day,event='TAIL_COVER' if allowed<0 else 'TAIL_ADD_CLIPPED',quantity=allowed))
        elif state['goal'] is not None:
            deficit=max(0.,state['goal']-shares)
            if deficit<=1e-12 or config['recovery']=='none':state['goal']=None
            else:
                if pending and pending['reason'] in ('RESTORE','REGIME_RESTORE'):pending=None
                allowed=(not base_state['risk'] and not base_state.get('restore_pending',False)
                    and day in ends and signal['repair'] and
                    (config['foundation']!='relative70' or signal['base_restore_allowed']))
                if config['recovery']=='half' and state['last_restore_week'] is not None:
                    allowed=allowed and week>state['last_restore_week'] and week>state['exit_week']
                if allowed and (not pending or pending['quantity']>=0):
                    qty=deficit if config['recovery']=='full' else min(deficit,state['quota'])
                    if qty>0 and (not pending or qty>pending['quantity']):
                        pending=dict(quantity=qty,reason='RESTORE',restore_origin='TAIL',signal_date=day,signal_close=price)
                        state['last_restore_week']=week
                        events.append(dict(date=day,event='TAIL_RESTORE',quantity=qty))
        return pending
    apply.events=events
    return apply
