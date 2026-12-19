"""Recovery supervision from executed incremental cut inventory, with shared full prefixes."""
import collections
import copy
import datetime as dt
import math

from .alpha_account import simulate
from .alpha_controls import controller as price_controller
from .ml_labels import START,HORIZON,_action_intent,_replay as reference_replay,_summary
from .strict_search import COSTS,MAIN

EPS=1e-12


def _eligible(base_state,price_signal,pending,remaining):
    return (remaining>EPS and not base_state['risk'] and not base_state.get('restore_pending',False)
            and price_signal['base_restore_allowed'] and (not pending or pending['quantity']>=0))


def _actual_inventory(fills,entry,base_cover):
    remaining=extra=0.;history=[]
    for fill in fills:
        quantity=fill['quantity'];added=offset=0.
        if fill['signal_date']==entry and quantity<0:
            added=max(0.,-quantity-base_cover);extra+=added;remaining+=added
        elif quantity>0 and remaining>0:
            offset=min(remaining,quantity);remaining-=offset
        if added or offset:
            history.append(dict(date=fill['execution_date'],reason=fill['reason'],added=added,
                offset=offset,remaining=remaining))
    return extra,remaining,history


def _rollout(bars,ends,price,dividends,cost,start,entry,gate_end,decision=None,mode='discover',quota=None):
    foundation=price_controller(dict(foundation='relative70'),price,{},ends)
    state=dict(last_day=None,last_shares=0.,last_order=0.,remaining=0.,entry_shares=0.,
               base_cover=0.,planned_extra=0.,entry_context=None,first_eligible=None,attempt=None)
    intents={}
    def apply(day,p,q,nav,pending,base_state):
        pending=foundation(day,p,q,nav,pending,base_state)
        if state['last_day'] is not None:
            if not math.isclose(q-state['last_shares'],state['last_order'],rel_tol=1e-9,abs_tol=1e-8):
                raise ValueError('ML_RECOVERY_UNRECONCILED_SHARES')
            # In this simulator the reconciled frozen order is the actual fill quantity.
            if state['last_day']==entry and state['last_order']<0:
                state['remaining']+=min(state['planned_extra'],max(0.,-state['last_order']-state['base_cover']))
            elif state['last_order']>0:
                state['remaining']=max(0.,state['remaining']-state['last_order'])
        if day==entry:
            state['entry_context']=dict(nav=nav,shares=q,exposure=q*p/nav,base_state=copy.deepcopy(base_state),
                base_restore_allowed=price[day]['base_restore_allowed'],base_pending=copy.deepcopy(pending))
            state['entry_shares']=q;state['base_cover']=max(0.,-pending['quantity']) if pending else 0.
            pending=_action_intent('cut25',day,p,q,pending)
            cover=max(0.,-pending['quantity']) if pending else 0.
            state['planned_extra']=max(0.,cover-state['base_cover'])
        elif entry<day<gate_end:
            pending=_action_intent('gate',day,p,q,pending)
        if day>=gate_end and day in ends and _eligible(base_state,price[day],pending,state['remaining']):
            if state['first_eligible'] is None:
                state['first_eligible']=dict(date=day,context=dict(nav=nav,shares=q,exposure=q*p/nav,
                    remaining=state['remaining'],entry_shares=state['entry_shares'],
                    inventory_fraction=state['remaining']/state['entry_shares'],
                    inventory_nav_fraction=state['remaining']*p/nav,base_state=copy.deepcopy(base_state),
                    base_restore_allowed=price[day]['base_restore_allowed'],base_pending=copy.deepcopy(pending)))
            later=(decision is not None and day>decision and
                   dt.date.fromisoformat(day).isocalendar()[:2]>dt.date.fromisoformat(decision).isocalendar()[:2])
            due=(mode=='restore_now' and day==decision) or (mode=='wait_one_week' and later)
            if due and state['attempt'] is None:
                quantity=min(quota,state['remaining']);original=pending['quantity'] if pending else 0.
                state['attempt']=dict(date=day,quota=quota,remaining=state['remaining'],quantity=quantity,
                    base_quantity=original,extra_quantity=max(0.,quantity-original))
                if quantity>0 and (not pending or quantity>pending['quantity']):
                    pending=dict(quantity=quantity,reason='RESTORE',restore_origin='ML_RECOVERY_LABEL',
                        restore_entry_date=entry,signal_date=day,signal_close=p)
        intents[day]=copy.deepcopy(pending)
        state.update(last_day=day,last_shares=q,last_order=pending['quantity'] if pending else 0.)
        return pending
    account=simulate(bars,ends,parameters={'base_target':.7,'initial_equity':20000.},trade_start=start,
        borrow=cost[0],extra_slippage=cost[1],shock_trigger=.15,shock_cut=.1,
        dividends=dividends,risk_control=apply)
    extra,remaining,history=_actual_inventory(account['fills'],entry,state['base_cover'])
    if account['status']=='PASS_PRICE_PROXY' and not math.isclose(remaining,state['remaining'],rel_tol=1e-9,abs_tol=1e-8):
        raise ValueError('ML_RECOVERY_FIFO_INVENTORY_MISMATCH')
    state.update(actual_extra=extra,ending_remaining=remaining,inventory_history=history)
    return account,state,intents


def build_recovery_labels(bars,ends,price,dividends,cost=COSTS[MAIN],*,start=START):
    """One first eligible recovery decision per executed entry experiment, grouped by date."""
    def date(value):
        if not isinstance(value,str) or dt.date.fromisoformat(value).isoformat()!=value:
            raise ValueError('INVALID_ML_RECOVERY_DATE')
        return value
    def number(value):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
            raise ValueError('INVALID_ML_RECOVERY_NUMBER')
        return value
    date(start)
    if not isinstance(bars,list) or not bars or not isinstance(price,dict) or not isinstance(dividends,dict):
        raise ValueError('INVALID_ML_RECOVERY_INPUTS')
    if not isinstance(cost,(list,tuple)) or len(cost)!=2 or not 0<=number(cost[0])<=1 or not 0<=number(cost[1])<1:
        raise ValueError('INVALID_ML_RECOVERY_COST')
    days=[]
    for bar in bars:
        if not isinstance(bar,dict):raise ValueError('INVALID_ML_RECOVERY_BAR')
        day=date(bar.get('date'));days.append(day)
        o,h,l,c=(number(bar.get(k)) for k in ('open','high','low','close'))
        if not 0<l<=min(o,c)<=max(o,c)<=h:raise ValueError('INVALID_ML_RECOVERY_OHLC')
        if day>=start and (not isinstance(price.get(day),dict) or
                any(not isinstance(price[day].get(k),bool) for k in ('relative_weak','base_restore_allowed'))):
            raise ValueError('MISSING_ML_RECOVERY_PRICE_SIGNAL')
    if days!=sorted(set(days)):raise ValueError('UNSORTED_ML_RECOVERY_BARS')
    if not isinstance(ends,(set,frozenset,list,tuple)):raise ValueError('INVALID_ML_RECOVERY_CALENDAR')
    ends={date(d) for d in ends}
    for day,value in dividends.items():
        date(day)
        if number(value)<0:raise ValueError('INVALID_ML_RECOVERY_DISTRIBUTION')
    reference,contexts,_,_=reference_replay(bars,ends,price,dividends,cost,start)
    bar_map={b['date']:b for b in bars};positions={d:i for i,d in enumerate(days)}
    rows=[];excluded=[];checks=0;complete_weeks=0
    for index,entry in enumerate(days):
        if entry in ends:complete_weeks+=1
        if entry<start or entry not in ends:continue
        if complete_weeks<8:excluded.append(dict(entry_date=entry,reason='STRATEGY_WARMUP'));continue
        if index+HORIZON>=len(days):excluded.append(dict(entry_date=entry,reason='INCOMPLETE_CUT_WINDOW'));continue
        if entry not in contexts:excluded.append(dict(entry_date=entry,reason='REFERENCE_UNAVAILABLE'));continue
        gate_end=days[index+HORIZON]
        discovered,discovery,_=_rollout(bars,ends,price,dividends,cost,start,entry,gate_end)
        reference_prefix=[r for r in reference['ledger'] if r['date']<=entry]
        reference_fills=[f for f in reference['fills'] if f['execution_date']<=entry]
        if ([r for r in discovered['ledger'] if r['date']<=entry]!=reference_prefix
            or [f for f in discovered['fills'] if f['execution_date']<=entry]!=reference_fills
            or discovery['entry_context']!=contexts[entry]):raise ValueError('ML_RECOVERY_ENTRY_PREFIX_CHANGED')
        checks+=1
        if discovery['actual_extra']<=EPS:
            excluded.append(dict(entry_date=entry,reason='NO_EXECUTED_EXTRA_CUT',status=discovered['status'],
                failure_date=None if discovered['status']=='PASS_PRICE_PROXY' else discovered['ledger'][-1]['date'],
                failure_event=None if discovered['status']=='PASS_PRICE_PROXY' else discovered['ledger'][-1].get('event')));continue
        eligible=discovery['first_eligible']
        if eligible is None:
            excluded.append(dict(entry_date=entry,reason='NO_ELIGIBLE_RECOVERY_STATE',status=discovered['status'],
                failure_date=None if discovered['status']=='PASS_PRICE_PROXY' else discovered['ledger'][-1]['date'],
                failure_event=None if discovered['status']=='PASS_PRICE_PROXY' else discovered['ledger'][-1].get('event'),
                actual_extra=discovery['actual_extra'],ending_remaining=discovery['ending_remaining']));continue
        decision=eligible['date'];u=positions[decision]
        if u+HORIZON>=len(days):
            excluded.append(dict(entry_date=entry,decision_date=decision,reason='INCOMPLETE_RECOVERY_WINDOW'));continue
        label_end=days[u+HORIZON];origin=eligible['context'];quota=origin['remaining']/2
        row=dict(entry_date=entry,gate_end=gate_end,decision_date=decision,label_end=label_end,
            information_start=entry,context=copy.deepcopy(origin),frozen_quota=quota,actual_extra_cut=discovery['actual_extra'])
        before=[r for r in discovered['ledger'] if r['date']<=decision]
        before_fills=[f for f in discovered['fills'] if f['execution_date']<=decision]
        for mode in ('restore_now','wait_one_week'):
            account,state,intents=_rollout(bars[:u+HORIZON+1],ends,price,dividends,cost,start,
                entry,gate_end,decision,mode,quota)
            if ([r for r in account['ledger'] if r['date']<=decision]!=before
                or [f for f in account['fills'] if f['execution_date']<=decision]!=before_fills
                or state['first_eligible']!=eligible):raise ValueError('ML_RECOVERY_SHARED_PREFIX_CHANGED')
            checks+=1
            result=_summary(account,decision,label_end,origin,bar_map,intents[decision],account['pending'],[])
            result.update(recovery_attempt=copy.deepcopy(state['attempt']),remaining_at_end=state['ending_remaining'],
                actual_extra_cut=state['actual_extra'],inventory_history=state['inventory_history'],
                actual_recovery_fills=[copy.deepcopy(f) for f in account['fills'] if f.get('restore_origin')=='ML_RECOVERY_LABEL'])
            row[mode]=result
        now,wait=row['restore_now'],row['wait_one_week']
        row['gain']=now['log_return']-wait['log_return'] if now['alive'] and wait['alive'] else None
        row['return_gain']=now['return']-wait['return'] if now['alive'] and wait['alive'] else None
        row['tail_gain']=now['min_nav_ratio']-wait['min_nav_ratio']
        rows.append(row)
    rows.sort(key=lambda r:(r['decision_date'],r['entry_date']))
    groups=collections.Counter(r['decision_date'] for r in rows)
    for row in rows:row['date_group_weight']=1/groups[row['decision_date']]
    return dict(rows=rows,audit=dict(start=start,initial_equity=20000.,cost=list(cost),horizon_sessions=HORIZON,
        rows=len(rows),decision_date_groups=len(groups),max_rows_per_decision_date=max(groups.values(),default=0),
        shared_prefix_checks=checks,excluded_entries=excluded,
        failed_branches={mode:sum(not r[mode]['alive'] for r in rows) for mode in ('restore_now','wait_one_week')},
        gain_definition='RESTORE_NOW_LOG_GROWTH_MINUS_WAIT_ONE_WEEK; NONE_ON_EITHER_FAILURE',
        release_boundary='T_PLUS_20_CLOSE_CAN_BE_FIRST_ELIGIBLE_FULL_WEEK; NEXT_OPEN_EXECUTION',
        inventory_definition='ONLY_EXECUTED_ENTRY_COVER_ABOVE_BASE_COVER; ALL_POSITIVE_FILLS_CONSUME_FIFO',
        inventory_fraction_definition='REMAINING_SHARES_DIVIDED_BY_ENTRY_SHARES',
        grouping='KEEP_EACH_DECISION_DATE_TOGETHER; TOTAL_DATE_WEIGHT_ONE',
        interpretation='SIMULATED_CONDITIONAL_INVENTORY_SUPERVISION; NOT_INDEPENDENT_SAMPLES_OR_CAUSAL_ALPHA'))
