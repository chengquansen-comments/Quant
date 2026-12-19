"""Pure short-tail risk overlay using the replay's own observable account state."""
import copy
import math

from .alpha_account import simulate
from .alpha_controls import controller as price_controller
from .breadth_controls import controller as inventory_controller

START='2016-10-14'
ENTRY_PROBABILITY=.25
RESET_PROBABILITY=.10
HOLD_SESSIONS=20
STATE_COLUMNS=('state_exposure','state_drawdown','state_base_risk','state_base_restore_pending',
    'state_relative_weak','state_tail_active','state_tail_inventory_fraction',
    'state_base_intent_fraction','state_tail_armed','state_tail_sessions_remaining')


def controller(provider,price_signals,ends,days,*,branch=None):
    if not callable(provider):raise ValueError('INVALID_TAIL_STATE_PROVIDER')
    if len(days)!=len(set(days)) or list(days)!=sorted(days):raise ValueError('INVALID_TAIL_STATE_CALENDAR')
    weeks=set(ends);calendar={d:i for i,d in enumerate(days)};feed={};events=[];contexts={};predictions={}
    if branch is not None:
        if (not isinstance(branch,dict) or branch.get('date') not in weeks or branch.get('date') not in calendar
            or branch.get('action') not in ('hold','cut25')):raise ValueError('INVALID_TAIL_STATE_BRANCH')
        branch=dict(branch)
    restore_prices={d:{**r,'base_restore_allowed':r['base_restore_allowed'] and d in weeks} for d,r in price_signals.items()}
    base=inventory_controller(dict(action='cut25_half',source='SHORT_TAIL'),feed,restore_prices,set(days))
    state=dict(expiry=None,armed=True,remaining=0.,last_shares=None,prior_base_cover=0.,prior_extra_cover=0.,
        peak=20000.,last_probability=None)

    def apply(day,p,q,nav,pending,base_state):
        index=calendar[day]
        if not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in (p,q,nav)) or p<=0 or q<0 or nav<=0:
            raise ValueError('INVALID_TAIL_STATE_ACCOUNT')
        state['peak']=max(state['peak'],nav)
        change=0. if state['last_shares'] is None else q-state['last_shares']
        added=min(state['prior_extra_cover'],max(0.,-change-state['prior_base_cover']))
        available=max(0.,state['remaining']-max(0.,change))+added
        active=state['expiry'] is not None;expired=active and index>=state['expiry']
        remaining_sessions=max(0,state['expiry']-index) if active else 0
        features=dict(zip(STATE_COLUMNS,(q*p/nav,nav/state['peak']-1.,float(base_state['risk']),
            float(base_state.get('restore_pending',False)),float(price_signals[day].get('relative_weak',False)),
            float(active),available*p/nav,(pending['quantity']*p/nav if pending else 0.),float(state['armed']),
            remaining_sessions/HOLD_SESSIONS)))
        context=dict(date=day,nav=nav,shares=q,price=p,peak=state['peak'],base_state=copy.deepcopy(base_state),
            base_pending=copy.deepcopy(pending),state_features=features,tail_active=active,tail_armed=state['armed'],
            tail_expiry=state['expiry'],tail_inventory=available,cut_applicable=not active and q>0)
        contexts[day]=context
        probability=provider(day,copy.deepcopy(context)) if day in weeks else state['last_probability']
        if day in weeks:
            if probability is not None and (isinstance(probability,bool) or not isinstance(probability,(int,float))
                or not math.isfinite(probability) or not 0<=probability<=1):raise ValueError('INVALID_TAIL_STATE_PROBABILITY')
            state['last_probability']=probability
        reset=probability is None or probability<=RESET_PROBABILITY
        raw=day in weeks and q>0 and probability is not None and probability>=ENTRY_PROBABILITY
        branch_mode=branch is not None and day>=branch['date']
        if branch_mode:
            raw=day==branch['date'] and branch['action']=='cut25' and context['cut_applicable']
            if raw:reset=True
        feed[day]=dict(known=True,trigger=raw if not active else not expired,
            clear=not active or expired,reset=reset)
        if reset:state['armed']=True
        before=len(base.events);intent=base(day,p,q,nav,pending,base_state)
        fresh=base.events[before:];state.update(prior_base_cover=0.,prior_extra_cover=0.)
        entered=False
        for event in fresh:
            kind=event['event']
            if kind=='MACRO_ENTER':
                state.update(expiry=index+HOLD_SESSIONS,armed=False,remaining=0.);entered=True
            elif kind=='MACRO_EXIT':state['expiry']=None
            elif kind=='MACRO_COVER_FILLED':state['remaining']+=event['quantity']
            elif kind=='MACRO_INVENTORY_OFFSET':state['remaining']=max(0.,state['remaining']-event['quantity'])
            elif kind=='MACRO_COVER':
                state.update(prior_extra_cover=event['extra_quantity'],
                    prior_base_cover=-event['quantity']-event['extra_quantity'])
        events.extend(fresh)
        if day in weeks:
            predictions[day]=dict(probability=probability,trigger=raw,reset=reset,entered=entered,
                active_before=active,armed_before=context['tail_armed'],cut_applicable=context['cut_applicable'],
                branch_action=branch['action'] if branch_mode else None,intent=copy.deepcopy(intent))
        state['last_shares']=q
        return intent

    apply.events=events;apply.contexts=contexts;apply.predictions=predictions
    return apply


def replay(bars,ends,price,dividends,provider,cost,*,branch=None,margin=None):
    """Compose original price controls and the explicit new overlay; never reset the account."""
    foundation=price_controller(dict(foundation='relative70'),price,{},ends)
    overlay=controller(provider,price,ends,[b['date'] for b in bars],branch=branch)
    def apply(day,p,q,nav,pending,state):
        return overlay(day,p,q,nav,foundation(day,p,q,nav,pending,state),state)
    account=simulate(bars,ends,parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1,trade_start=START,
        borrow=cost[0],extra_slippage=cost[1],dividends=dividends,risk_control=apply,margin=margin)
    return account,overlay.events,overlay.contexts,overlay.predictions
