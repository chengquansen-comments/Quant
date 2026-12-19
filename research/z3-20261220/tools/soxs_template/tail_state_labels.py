"""Five-session tail labels from each policy's own complete account prefix."""
import copy
import datetime as dt
import math

from .ml_labels import START, _summary
from .tail_state_policy import replay

HORIZON=5
TAIL_LOSS=.10
RUIN_LOG=math.log(1e-6)


def build_rows(bars,ends,price,dividends,provider,cost,anchors,*,source=None):
    """Keep actual states; freeze out new tail entries only inside each future label branch."""
    def date(value):
        if not isinstance(value,str) or dt.date.fromisoformat(value).isoformat()!=value:
            raise ValueError('INVALID_TAIL_LABEL_DATE')
        return value
    def number(value):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
            raise ValueError('INVALID_TAIL_LABEL_NUMBER')
        return value
    if not isinstance(bars,list) or not bars or not isinstance(price,dict) or not isinstance(dividends,dict) or not callable(provider):
        raise ValueError('INVALID_TAIL_LABEL_INPUT')
    if not isinstance(cost,(tuple,list)) or len(cost)!=2 or not 0<=number(cost[0])<=1 or not 0<=number(cost[1])<1:
        raise ValueError('INVALID_TAIL_LABEL_COST')
    days=[]
    for bar in bars:
        if not isinstance(bar,dict):raise ValueError('INVALID_TAIL_LABEL_BAR')
        day=date(bar.get('date'));days.append(day)
        o,h,l,c=(number(bar.get(k)) for k in ('open','high','low','close'))
        if not 0<l<=min(o,c)<=max(o,c)<=h:raise ValueError('INVALID_TAIL_LABEL_OHLC')
        signal=price.get(day,{})
        if day>=START and (not isinstance(signal,dict) or any(not isinstance(signal.get(k),bool) for k in ('relative_weak','base_restore_allowed'))):
            raise ValueError('MISSING_TAIL_LABEL_PRICE_SIGNAL')
    if days!=sorted(set(days)):raise ValueError('UNSORTED_TAIL_LABEL_BARS')
    if not isinstance(ends,(set,frozenset,list,tuple)) or not isinstance(anchors,(set,frozenset,list,tuple)):
        raise ValueError('INVALID_TAIL_LABEL_CALENDAR')
    ends={date(d) for d in ends};anchors=[date(d) for d in anchors]
    if len(anchors)!=len(set(anchors)):raise ValueError('DUPLICATE_TAIL_LABEL_ANCHOR')
    positions={d:i for i,d in enumerate(days)}
    if any(d not in positions or d not in ends for d in anchors):raise ValueError('INVALID_TAIL_LABEL_ANCHOR')
    for day,value in dividends.items():
        date(day)
        if number(value)<0:raise ValueError('INVALID_TAIL_LABEL_DISTRIBUTION')
    if source is None:source=replay(bars,ends,price,dividends,provider,cost)
    if not isinstance(source,(tuple,list)) or len(source)!=4:raise ValueError('INVALID_TAIL_LABEL_SOURCE')
    original,original_events,contexts,_=source
    bar_map={r['date']:r for r in bars};rows={};excluded=[];checks=0
    for day in sorted(anchors):
        index=positions[day]
        if day<START:
            excluded.append(dict(date=day,reason='BEFORE_STRATEGY_START'));continue
        if index+HORIZON>=len(days):
            excluded.append(dict(date=day,reason='INCOMPLETE_FIVE_SESSION_FUTURE'));continue
        if day not in contexts:
            excluded.append(dict(date=day,reason='SOURCE_ACCOUNT_UNAVAILABLE',status=original['status'],
                source_last_date=original['ledger'][-1]['date']));continue
        origin=contexts[day];label_end=days[index+HORIZON]
        prefix=[r for r in original['ledger'] if r['date']<=day]
        prefix_fills=[f for f in original['fills'] if f['execution_date']<=day]
        prefix_events=[e for e in original_events if e['date']<day]
        result=dict(date=day,label_end=label_end,horizon_sessions=HORIZON,context=copy.deepcopy(origin),
            state_features=copy.deepcopy(origin['state_features']),cut_applicable=origin['cut_applicable'])
        for action in ('hold','cut25'):
            account,events,branch_context,branch_predictions=replay(bars[:index+HORIZON+1],ends,price,dividends,provider,cost,
                branch=dict(date=day,action=action))
            if ([r for r in account['ledger'] if r['date']<=day]!=prefix
                or [f for f in account['fills'] if f['execution_date']<=day]!=prefix_fills
                or [e for e in events if e['date']<day]!=prefix_events or branch_context.get(day)!=origin):
                raise ValueError('TAIL_LABEL_OWN_ACCOUNT_PREFIX_CHANGED')
            checks+=1
            # A failed opening check must not erase the previously frozen cut intent.
            intent=branch_predictions[day]['intent']
            summary=_summary(account,day,label_end,origin,bar_map,intent,account['pending'],[])
            summary['blocked_positive_intents_tracked']=False
            result[action]=summary
        hold,cut=result['hold'],result['cut25']
        result['tail_loss']=max(0.,1-hold['min_nav_ratio'])
        result['tail_event']=bool(hold['failed'] or result['tail_loss']>=TAIL_LOSS)
        result['cut_tail_gain']=cut['min_nav_ratio']-hold['min_nav_ratio']
        result['cut_log_gain']=cut['log_return']-hold['log_return'] if cut['alive'] and hold['alive'] else None
        result['training_cut_log_gain']=(cut['log_return'] if cut['alive'] else RUIN_LOG)-(hold['log_return'] if hold['alive'] else RUIN_LOG)
        result['cut_saves_hold_failure']=hold['failed'] and cut['alive']
        rows[day]=result
    return dict(rows=rows,excluded=excluded,audit=dict(start=START,horizon_sessions=HORIZON,tail_loss_threshold=TAIL_LOSS,
        cost=list(cost),decision_rows=len(rows),shared_prefix_checks=checks,source_status=original['status'],
        source_last_date=original['ledger'][-1]['date'],positive_tail_events=sum(r['tail_event'] for r in rows.values()),
        active_episode_labels=sum(r['context']['tail_active'] for r in rows.values()),
        inapplicable_cut_labels=sum(not r['cut_applicable'] for r in rows.values()),
        failed_branches={a:sum(r[a]['failed'] for r in rows.values()) for a in ('hold','cut25')},
        payoff_log_floor=RUIN_LOG,raw_failed_payoffs_are_none=True,
        state_definition='ACTUAL_SOURCE_POLICY_PRE_ACTION_ACCOUNT_AND_OVERLAY_STATE; NO_REFERENCE_STATE_TRANSPLANT',
        continuation='NO_NEW_TAIL_ENTRY_AFTER_ANCHOR; EXISTING_EPISODE_INVENTORY_AND_ORIGINAL_PRICE_CONTROLS_CONTINUE',
        terminal='FIFTH_FUTURE_SESSION_CLOSE; NO_TERMINAL_LIQUIDATION',
        interpretation='CONDITIONAL_COUNTERFACTUAL_SUPERVISION_FROM_OWN_STATES; NOT_CAUSAL_ALPHA_OR_ADDITIVE_STRATEGY_RETURNS'))
