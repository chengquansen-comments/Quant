"""Duration targets, causal features, and owned-inventory SOXS short overlays."""
import copy
import math
import statistics

from .alpha_account import simulate
from .alpha_controls import controller as foundation_controller
from .ml_policy import controller as ml_controller
from .mechanism_policy import schedule
from .decade_study import START

MACRO_COLUMNS=('DFII10_change','BAMLH0A0HYM2_change','DTWEXBGS_change','T10Y2Y_change')
PRICE_COLUMNS=('episode_age','underwater_age','depth','worst_depth','recovery_fraction',
    'return1','return5','return20','vol20','gap_ma20','gap_ma60','close_location','relative_qqq20','relative_spy20')


def stabilization_bundle(days,values,original):
    indices={d:i for i,d in enumerate(days)};history=[];confirmed={}
    for i,d in enumerate(days):
        history.append(values[d])
        confirmed[d]=len(history)>=20 and i>=5 and values[d]>sum(history[-20:])/20 and values[d]>values[days[i-5]]
    episodes=[];states={}
    for source in original['episodes']:
        e=copy.deepcopy(source);e['parent_recovery_end']=e['end'];end=e.get('end_index')
        for i in range(e['start_index']+2,(end+1) if end is not None else len(days)):
            if confirmed[days[i]] and confirmed[days[i-1]]:
                end=i;break
        e.update(end=days[end] if end is not None else None,end_index=end,
                 active_sessions=end-e['start_index'] if end is not None else None)
        episodes.append(e)
        for d,row in original['states'].items():
            if row['episode_id']==e['id'] and (end is None or indices[d]<end):states[d]=copy.deepcopy(row)
    return dict(states=dict(sorted(states.items())),episodes=episodes,
        definition=dict(target='observable_stabilization',condition='Two post-trigger closes above own MA20 with positive 5-session return, or prior-high recovery'),
        audit=dict(episodes=len(episodes),closed_episodes=sum(e['end'] is not None for e in episodes),
                   left_truncated=sum(e['left_truncated'] for e in episodes),active_landmarks=len(states)))


def total_return(days,bars,dividends):
    mapping={r['session']:r['close'] for r in bars};out={};value=100.;previous=None
    for d in days:
        if previous is not None:value*=(mapping[d]+dividends.get(d,0.))/previous
        out[d]=value;previous=mapping[d]
    return out


def feature_bundle(days,soxx,prices,dividends,bundle,macro_rows):
    tr=soxx['total_return'];bars={r['session']:r for r in soxx['bars']}
    peers={s:total_return(days,prices[s],dividends[s]) for s in ('QQQ','SPY')}
    history=[];returns=[];rows={}
    for i,d in enumerate(days):
        history.append(tr[d])
        if i:returns.append(math.log(tr[d]/tr[days[i-1]]))
        s=bundle['states'].get(d)
        if s is None or s['left_truncated']:continue
        if i<60:continue
        bar=bars[d];span=bar['high']-bar['low']
        row=dict(episode_age=s['age'],underwater_age=s['underwater_age'],depth=-s['drawdown'],worst_depth=-s['worst_drawdown'],
            recovery_fraction=s['recovery_fraction'],return1=returns[-1],return5=math.log(tr[d]/tr[days[i-5]]),
            return20=math.log(tr[d]/tr[days[i-20]]),vol20=statistics.stdev(returns[-20:]),
            gap_ma20=math.log(tr[d]/(sum(history[-20:])/20)),gap_ma60=math.log(tr[d]/(sum(history[-60:])/60)),
            close_location=(bar['close']-bar['low'])/span if span else .5)
        for name,p in peers.items():row['relative_'+name.lower()+'20']=row['return20']-math.log(p[d]/p[days[i-20]])
        row.update({name:macro_rows.get(d,{}).get(name) for name in MACRO_COLUMNS})
        rows[d]=row
    return dict(rows=rows,columns={**{n:dict(group='price') for n in PRICE_COLUMNS},**{n:dict(group='macro') for n in MACRO_COLUMNS}})


def risk_stream(days,ends,bundle,predictions,source,long_horizon=20):
    if source not in ('fixed10','active_episode','age_depth','logit_price','logit_joint','tree_joint'):
        raise ValueError('UNKNOWN_DURATION_POLICY_SOURCE')
    if long_horizon not in (10,20):raise ValueError('INVALID_DURATION_LONG_HORIZON')
    weeks=set(ends);used=set();active=False;active_id=None;entered=None;out={};decisions=[]
    for i,d in enumerate(days):
        current=bundle['states'].get(d);eid=current['episode_id'] if current else None
        pred=predictions.get(d,{})
        long_probability=(1-pred['p10'] if long_horizon==10 else pred['p_over20']) if pred.get('model_available',False) else None
        if d<'2020-01-01':out[d]=False;continue
        if d in weeks:
            before=active;entered_new=False;exited=False
            if active:
                clear=eid!=active_id
                if source=='fixed10':clear=clear or i-entered>=10
                elif source!='active_episode':clear=clear or pred.get('model_available',False) and pred['p5']>=.5
                if clear:active=False;exited=True
            if not active and current and not current['left_truncated'] and eid not in used:
                enter=source in ('fixed10','active_episode') or long_probability is not None and long_probability>=.5
                if enter:
                    active=True;active_id=eid;entered=i;used.add(eid);entered_new=True
            decisions.append(dict(date=d,episode_id=eid,risk=active,changed=before!=active,
                entered_new_episode=entered_new,exited_episode=exited,
                model_available=pred.get('model_available',False),p5=pred.get('p5'),p_over20=pred.get('p_over20'),
                long_horizon=long_horizon,long_probability=long_probability))
        out[d]=active
    return out,decisions


def replay(bars,ends,price,dividends,forecasts,risk,funding_annual,slippage,cut=0.,margin=None,entry_dates=()):
    if cut not in (0.,.25,1.) or not 0<=funding_annual<.5:raise ValueError('INVALID_DURATION_ACTION')
    days=[b['date'] for b in bars];sched=schedule(days,ends,risk)
    for day in entry_dates:
        if day not in ends or day not in sched or not sched[day]['active']:raise ValueError('INVALID_DURATION_EPISODE_ENTRY')
        sched[day]['entering']=True
    gated_price={d:{**v,'base_restore_allowed':v['base_restore_allowed'] and sched[d]['new_allowed']} for d,v in price.items() if d in sched}
    foundation=foundation_controller(dict(foundation='relative70'),price,{},ends)
    core=ml_controller('cut25',forecasts,gated_price,ends,days)
    state=dict(last_q=None,last_order=0.,base_cover=0.,extra_cover=0.,remaining=0.,core_remaining=0.)
    events=[];trace={}
    def apply(day,p,q,nav,pending,base_state):
        delta=0. if state['last_q'] is None else q-state['last_q']
        if state['last_q'] is not None and not math.isclose(delta,state['last_order'],rel_tol=1e-9,abs_tol=1e-8):
            raise ValueError('DURATION_FILL_NOT_RECONCILED')
        core_offset=min(max(0.,delta),state['core_remaining'])
        offset=min(max(0.,delta-core_offset),state['remaining'])
        added=min(state['extra_cover'],max(0.,-delta-state['base_cover']))
        state['remaining']=max(0.,state['remaining']-offset)+added
        if added:events.append(dict(date=day,event='DURATION_COVER_FILLED',quantity=added))
        if offset:events.append(dict(date=day,event='DURATION_INVENTORY_OFFSET',quantity=offset))
        proposed=foundation(day,p,q,nav,pending,base_state);original=copy.deepcopy(proposed)
        base_cover=max(0.,-proposed['quantity']) if proposed else 0.;extra=0.;s=sched[day]
        if s['entering']:
            wanted=q*cut
            if wanted>base_cover:
                proposed=dict(quantity=-wanted,reason='DURATION_COVER',signal_date=day,signal_close=p)
                extra=wanted-base_cover
            events.append(dict(date=day,event='DURATION_ENTER',entry_shares=q,cut=cut))
        if s['exiting']:events.append(dict(date=day,event='DURATION_EXIT',remaining=state['remaining']))
        if not s['new_allowed'] and proposed and proposed['quantity']>0:proposed=None
        before=len(core.events);accepted=core(day,p,q,nav,proposed,base_state);fresh=core.events[before:];actual_core_offset=0.
        for e in fresh:
            if e['event']=='MACRO_INVENTORY_OFFSET':
                actual_core_offset+=e['quantity'];state['core_remaining']=max(0.,state['core_remaining']-e['quantity'])
            elif e['event']=='MACRO_COVER_FILLED':state['core_remaining']+=e['quantity']
            elif e['event']=='MACRO_ENTER':state['core_remaining']=0.
        if not math.isclose(actual_core_offset,core_offset,rel_tol=1e-9,abs_tol=1e-8):raise ValueError('DURATION_CORE_OFFSET_MISMATCH')
        events.extend(fresh)
        if not s['new_allowed'] and accepted and accepted['quantity']>0:raise ValueError('DURATION_GATE_BYPASSED')
        cover=max(0.,-accepted['quantity']) if accepted else 0.
        state.update(last_q=q,last_order=accepted['quantity'] if accepted else 0.,base_cover=base_cover,extra_cover=min(extra,max(0.,cover-base_cover)))
        trace[day]=dict(date=day,shares=q,nav=nav,submitted=copy.deepcopy(accepted),original=original,
            remaining=state['remaining'],added=added,offset=offset,core_offset=core_offset,risk=copy.deepcopy(s))
        return accepted
    account=simulate(bars,ends,parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1,trade_start=START,
        borrow=funding_annual*365.25/365,extra_slippage=slippage,dividends=dividends,risk_control=apply,margin=margin)
    return account,events,trace


def export_account(account,neutralized,funding_annual):
    result=copy.deepcopy(account)
    for row in result['ledger']:
        row['funding_proxy_charge']=row.pop('borrow_charge')
        row['company_action_neutralization']=row.pop('distribution_charge')
    result['cost_scope']=dict(model='ETF_PRICE_PATH_WITH_ANNUAL_FUNDING_PROXY',annual_short_cost=funding_annual,
        year_days=365,stock_borrow_fee=0,company_action_neutralized=neutralized,
        quantity_unit='Split-adjusted ETF proxy units, not actual Binance position quantity',real_binance_history=False)
    return result
