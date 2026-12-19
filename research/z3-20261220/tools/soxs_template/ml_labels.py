"""Simulated action-value labels from shared reference prefixes, never trading signals."""
import copy
import datetime as dt
import math

from .alpha_account import simulate
from .alpha_controls import controller as price_controller
from .strict_search import COSTS,MAIN

START='2016-10-14'
HORIZON=20


def _action_intent(action,day,price,shares,pending):
    if action=='cut25':
        cover=shares*.25
        if cover>0 and (not pending or -cover<pending['quantity']):
            pending=dict(quantity=-cover,reason='ML_LABEL_COVER',signal_date=day,signal_close=price)
    return None if pending and pending['quantity']>0 else pending


def _replay(bars,ends,price,dividends,cost,start,decision=None,action='hold'):
    foundation=price_controller(dict(foundation='relative70'),price,{},ends)
    contexts={};intents={};blocked=[]
    def apply(day,p,q,nav,pending,state):
        pending=foundation(day,p,q,nav,pending,state)
        if decision is None or day==decision:
            contexts[day]=dict(nav=nav,shares=q,exposure=q*p/nav,base_state=copy.deepcopy(state),
                base_restore_allowed=price[day]['base_restore_allowed'],base_pending=copy.deepcopy(pending))
        if decision is not None and day>=decision:
            if pending and pending['quantity']>0:blocked.append(copy.deepcopy(pending))
            pending=_action_intent(action if day==decision else 'gate',day,p,q,pending)
        intents[day]=copy.deepcopy(pending)
        return pending
    account=simulate(bars,ends,parameters={'base_target':.7,'initial_equity':20000.},trade_start=start,
        borrow=cost[0],extra_slippage=cost[1],shock_trigger=.15,shock_cut=.1,
        dividends=dividends,risk_control=apply)
    return account,contexts,intents,blocked


def _summary(account,decision,label_end,origin,bar_map,signal_intent,pending,blocked):
    ledger=account['ledger'];future=[r for r in ledger if decision<r['date']<=label_end]
    if not future:raise ValueError('EMPTY_ML_LABEL_FUTURE')
    terminal=future[-1];alive=terminal['date']==label_end and 'event' not in terminal
    failure=None if alive else terminal.get('event')
    start_nav=origin['nav'];fills=[f for f in account['fills'] if decision<f['execution_date']<=label_end]
    fills_by_day={f['execution_date']:f for f in fills};before=[];after=[];high=[];previous=None
    for row in ledger:
        if row['date']>label_end:break
        if row['date']>decision:
            opening=bar_map[row['date']]['open']
            cash=previous['cash']+(row['cash_interest']-row['borrow_charge']-row['distribution_charge'])
            before.append(cash-previous['short_shares']*opening)
            if 'event' not in row or row['date'] in fills_by_day:
                after.append(row['cash']-row['short_shares']*opening)
            if 'intraday_low_nav' in row:high.append(row['intraday_low_nav'])
            elif row.get('event','').startswith('INTRADAY_'):high.append(row['nav'])
        previous=row
    observed=terminal['nav']/start_nav-1
    return dict(alive=alive,failed=not alive,status='PASS_PRICE_PROXY' if alive else account['status'],
        failure_date=None if alive else terminal['date'],failure_event=failure,
        terminal_date=terminal['date'],terminal_nav=terminal['nav'],terminal_shares=terminal['short_shares'],start_nav=start_nav,
        **{'return':observed if alive else None,'log_return':math.log(terminal['nav'])-math.log(start_nav) if alive else None},
        observed_return=observed,min_open_before_ratio=min(before)/start_nav,
        min_open_after_ratio=min(after)/start_nav if after else None,
        min_day_high_ratio=min(high)/start_nav if high else None,
        min_nav_ratio=min(before+after+high)/start_nav,
        tail_scope='PRE_FILL_OPEN_POST_FILL_OPEN_AND_DAY_HIGH_CHECKS; NOT_CONTINUOUS_INTRADAY_MDD',
        fee=sum(r['fee'] for r in future),borrow_charge=sum(r['borrow_charge'] for r in future),
        distribution_charge=sum(r['distribution_charge'] for r in future),
        cash_interest=sum(r['cash_interest'] for r in future),fills=copy.deepcopy(fills),
        signal_intent=copy.deepcopy(signal_intent),pending_at_horizon=copy.deepcopy(pending) if alive else None,
        blocked_positive_intents=blocked,prefix_checked_through=decision)


def build_labels(bars,ends,price,dividends,cost=COSTS[MAIN],*,start=START):
    """One row per full week with 20 future sessions; each action keeps its own future state."""
    def date(day):
        if not isinstance(day,str) or dt.date.fromisoformat(day).isoformat()!=day:raise ValueError('INVALID_ML_LABEL_DATE')
        return day
    def number(value):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
            raise ValueError('INVALID_ML_LABEL_NUMBER')
        return value
    date(start)
    if not isinstance(bars,list) or not bars or not isinstance(price,dict) or not isinstance(dividends,dict):
        raise ValueError('INVALID_ML_LABEL_INPUTS')
    if not isinstance(cost,(tuple,list)) or len(cost)!=2 or not 0<=number(cost[0])<=1 or not 0<=number(cost[1])<1:
        raise ValueError('INVALID_ML_LABEL_COST')
    days=[]
    for bar in bars:
        if not isinstance(bar,dict):raise ValueError('INVALID_ML_LABEL_BAR')
        day=date(bar.get('date'));days.append(day)
        o,h,l,c=(number(bar.get(k)) for k in ('open','high','low','close'))
        if not 0<l<=min(o,c)<=max(o,c)<=h:raise ValueError('INVALID_ML_LABEL_OHLC')
        if day>=start:
            signal=price.get(day,{})
            if not isinstance(signal,dict) or any(not isinstance(signal.get(k),bool) for k in ('relative_weak','base_restore_allowed')):
                raise ValueError('MISSING_ML_LABEL_PRICE_SIGNAL')
    if days!=sorted(set(days)):raise ValueError('UNSORTED_ML_LABEL_BARS')
    if not isinstance(ends,(set,frozenset,list,tuple)):raise ValueError('INVALID_ML_LABEL_CALENDAR')
    ends={date(d) for d in ends}
    for day,value in dividends.items():
        date(day)
        if number(value)<0:raise ValueError('INVALID_ML_LABEL_DISTRIBUTION')
    reference,contexts,reference_intents,_=_replay(bars,ends,price,dividends,cost,start)
    bar_map={r['date']:r for r in bars}
    rows={};excluded=[];unavailable=[];warmup=[];prefix_checks=0;completed_weeks=0
    for index,day in enumerate(days):
        if day in ends:completed_weeks+=1
        if day<start or day not in ends:continue
        if completed_weeks<8:warmup.append(day);continue
        if index+HORIZON>=len(days):excluded.append(day);continue
        if day not in contexts:unavailable.append(day);continue
        label_end=days[index+HORIZON];origin=contexts[day]
        hold=_summary(reference,day,label_end,origin,bar_map,reference_intents[day],
                      reference_intents.get(label_end),[])
        result=dict(label_end=label_end,horizon_sessions=HORIZON,context=copy.deepcopy(origin),hold=hold)
        prefix=[r for r in reference['ledger'] if r['date']<=day]
        prefix_fills=[f for f in reference['fills'] if f['execution_date']<=day]
        for action in ('gate','cut25'):
            account,ctx,intents,blocked=_replay(bars[:index+HORIZON+1],ends,price,dividends,cost,start,day,action)
            if ([r for r in account['ledger'] if r['date']<=day]!=prefix
                or [f for f in account['fills'] if f['execution_date']<=day]!=prefix_fills
                or ctx.get(day)!=origin):raise ValueError('ML_LABEL_REFERENCE_PREFIX_CHANGED')
            prefix_checks+=1
            summary=_summary(account,day,label_end,origin,bar_map,intents[day],account['pending'],blocked)
            result[action]=summary
            key='cut' if action=='cut25' else 'gate'
            result[key+'_gain']=(summary['log_return']-hold['log_return']) if summary['alive'] and hold['alive'] else None
            result[key+'_return_gain']=(summary['return']-hold['return']) if summary['alive'] and hold['alive'] else None
            result[key+'_tail_gain']=summary['min_nav_ratio']-hold['min_nav_ratio']
            result[key+'_saves_reference_failure']=not hold['alive'] and summary['alive']
        result['tail_risk']=hold['min_nav_ratio'];rows[day]=result
    return dict(rows=rows,audit=dict(start=start,horizon_sessions=HORIZON,initial_equity=20000.,cost=list(cost),
        decision_rows=len(rows),prefix_ledger_and_fills_checks=prefix_checks,
        insufficient_future_dates=excluded,insufficient_strategy_warmup_dates=warmup,
        reference_unavailable_decision_dates=unavailable,
        reference_status=reference['status'],reference_last_date=reference['ledger'][-1]['date'],
        failed_branches={name:sum(not r[name]['alive'] for r in rows.values()) for name in ('hold','gate','cut25')},
        action_window='DECISION_CLOSE_THROUGH_20TH_FUTURE_SESSION_CLOSE; NEXT_OPEN_EXECUTION; NO_TERMINAL_LIQUIDATION',
        gain_definition='BRANCH_LOG_NAV_GROWTH_MINUS_HOLD; NONE_WHEN_EITHER_BRANCH_FAILS',
        context_role='REFERENCE_STATE_FOR_LABEL_AUDIT_ONLY; CLOSED_LOOP_MODEL_STATE_MUST_BE_REPLAYED',
        interpretation='SIMULATED_SUPERVISION_PROXY; NOT_CAUSAL_ALPHA; LABEL_GAINS_CANNOT_BE_ADDED_AS_STRATEGY_RETURN'))
