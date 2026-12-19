"""Small independent direction probes sharing only the frozen cash-flow simulator."""
import copy
import math
import statistics

from .alpha_account import simulate
from .decade_study import START

PROBES=('carry_rebalance','mean_reversion','relative_strength','volatility_budget','gap_reversal')


def features(days,prices):
    p={s:{r['session']:r for r in prices[s]} for s in ('SOXS','QQQ','SPY')}
    logs={s:[] for s in p};returns={s:[] for s in p};out={}
    for i,d in enumerate(days):
        for s in p:
            close=p[s][d]['close']
            if close<=0 or not math.isfinite(close):raise ValueError('INVALID_OUTER_PRICE')
            logs[s].append(math.log(close))
            if i:returns[s].append(logs[s][-1]-logs[s][-2])
        if i<21:continue
        q=logs['QQQ'][-20:];scale=statistics.stdev(q)
        prior_q_returns=returns['QQQ'][-21:-1]
        if len(prior_q_returns)!=20:raise ValueError('OUTER_GAP_HISTORY_MISSING')
        sigma=statistics.stdev(prior_q_returns)
        out[d]=dict(qqq_z20=(q[-1]-statistics.mean(q))/scale if scale>0 else 0.,
            relative20=(logs['QQQ'][-1]-logs['QQQ'][-21])-(logs['SPY'][-1]-logs['SPY'][-21]),
            soxs_vol20=statistics.stdev(returns['SOXS'][-20:])*math.sqrt(252.),
            gap_event=sigma>0 and math.log(p['QQQ'][d]['open']/p['QQQ'][days[i-1]]['close']) < -2*sigma
                and p['QQQ'][d]['close']>p['QQQ'][d]['open'])
    return out


def controller(kind,signals,ends,days,extra_execution_sessions=0):
    if kind not in PROBES or type(extra_execution_sessions) is not int or extra_execution_sessions not in (0,1):
        raise ValueError('INVALID_OUTER_PROBE_SPEC')
    calendar={d:i for i,d in enumerate(days)};weeks=set(ends);trace={};events=[]
    state=dict(last_shares=None,last_order=0.,inventory=0.,entry_index=None,queue=None,last_day=None,has_opened=False)
    def apply(day,p,q,nav,unused_pending,unused_state):
        i=calendar[day]
        if not all(math.isfinite(x) for x in (p,q,nav)) or p<=0 or q<0 or nav<=0:raise ValueError('INVALID_OUTER_ACCOUNT')
        if state['last_day'] is not None and day<=state['last_day']:raise ValueError('UNSORTED_OUTER_SESSIONS')
        change=0. if state['last_shares'] is None else q-state['last_shares']
        if state['last_shares'] is not None and not math.isclose(change,state['last_order'],rel_tol=1e-9,abs_tol=1e-8):
            raise ValueError('OUTER_FILL_NOT_RECONCILED')
        if change<0:state['inventory']+=-change
        elif change>0:state['inventory']=max(0.,state['inventory']-change)
        if state['last_shares'] is not None and state['last_shares']==0 and q>0:
            state['entry_index']=i;state['has_opened']=True
        if q==0:state['entry_index']=None
        returned=None;target=None;decision=None
        if state['queue'] is not None:
            if i>=state['queue']['due_index']:
                returned={**state['queue']['intent'],'submitted_date':day}
                state['queue']=None
        elif kind=='gap_reversal':
            s=signals[day]
            if q==0 and s['gap_event']:target=.7
            elif q>0 and state['entry_index'] is not None and i-state['entry_index']+1>=5:target=0.
        elif day in weeks:
            s=signals[day]
            if kind=='carry_rebalance':target=.7
            elif kind=='relative_strength':target=.7 if s['relative20']>0 else 0.
            elif kind=='volatility_budget':target=min(.7,.5/s['soxs_vol20']) if s['soxs_vol20']>0 else .7
            elif kind=='mean_reversion':
                if q==0:target=.7 if s['qqq_z20'] < -1.5 else 0.
                else:
                    expired=state['entry_index'] is not None and i-state['entry_index']+1>=20
                    target=0. if s['qqq_z20']>=0 or expired else .7
        if target is not None:
            quantity=target*nav/p-q;tolerance=max(1e-12,4*math.ulp(q))
            if abs(quantity)>tolerance:
                reason='RESTORE' if quantity>0 and q==0 and state['has_opened'] else 'REFILL' if quantity>0 else 'PROBE_COVER'
                decision=dict(quantity=quantity,reason=reason,signal_date=day,decision_date=day,signal_close=p,
                    probe=kind,target_exposure=target)
                if extra_execution_sessions:
                    state['queue']=dict(due_index=i+extra_execution_sessions,intent=decision)
                else:returned={**decision,'submitted_date':day}
                events.append(dict(date=day,event='PROBE_DECISION',quantity=quantity,target=target,reason=reason))
        trace[day]=dict(date=day,shares=q,nav=nav,inventory=state['inventory'],entry_index=state['entry_index'],
            target=target,decision=copy.deepcopy(decision),submitted=copy.deepcopy(returned),queue=copy.deepcopy(state['queue']))
        state.update(last_day=day,last_shares=q,last_order=returned['quantity'] if returned else 0.)
        return returned
    apply.trace=trace;apply.events=events
    return apply


def replay(bars,ends,signals,dividends,cost,kind,extra_execution_sessions=0,margin=None):
    policy=controller(kind,signals,ends,[b['date'] for b in bars],extra_execution_sessions)
    account=simulate(bars,ends,parameters={'base_target':.625},trend_risk=False,warmup_weeks=1,
        trade_start=START,borrow=cost[0],extra_slippage=cost[1],dividends=dividends,risk_control=policy,margin=margin)
    return account,policy.events,policy.trace


def assert_prefix(full,prefix,boundary):
    a,e,t=full;b,be,bt=prefix
    if [r for r in a['ledger'] if r['date']<=boundary]!=b['ledger']:
        raise ValueError('OUTER_LEDGER_PREFIX_CHANGED')
    if [f for f in a['fills'] if f['execution_date']<=boundary]!=b['fills']:
        raise ValueError('OUTER_FILL_PREFIX_CHANGED')
    if [r for r in e if r['date']<=boundary]!=be or {d:r for d,r in t.items() if d<=boundary}!=bt:
        raise ValueError('OUTER_QUEUE_OR_SIGNAL_PREFIX_CHANGED')
    last=b['ledger'][-1]['date']
    expected=bt[last]['submitted'] if b['status']=='PASS_PRICE_PROXY' and last in bt else None
    if b['pending']!=expected:raise ValueError('OUTER_SUBMITTED_PENDING_CHANGED')
