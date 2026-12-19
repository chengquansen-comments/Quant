"""Own-account component transfer and fixed new mechanisms; old policies stay intact."""
import copy
import math

from .alpha_account import simulate
from .alpha_controls import controller as foundation_controller
from .ml_policy import controller as ml_controller
from .decade_study import START
from .expanded_probes import price_features, replay as target_replay


def market_features(days, prices, dividends):
    result = price_features(days, prices)
    bars = {s:{r['session']:r for r in rows} for s,rows in prices.items()}
    total = {s:[] for s in bars}; overnight=[]; intraday=[]; q=[]
    for i,d in enumerate(days):
        qq = bars['QQQ'][d]; q.append(qq['close'])
        intraday.append(math.log(qq['close']/qq['open']))
        if i:
            overnight.append(math.log(qq['open']/bars['QQQ'][days[i-1]]['close']))
            for s in bars:
                total[s].append(math.log((bars[s][d]['close']+dividends.get(s,{}).get(d,0.))/bars[s][days[i-1]]['close']))
        if d not in result: continue
        result[d].update(qqq_return5=math.log(q[-1]/q[-6]),qqq_up_day=qq['close']>qq['open'],
            qqq_above120=q[-1]>sum(q[-120:])/120 if len(q)>=120 else None,
            overnight20=sum(overnight[-20:]),intraday20=sum(intraday[-20:]),
            total20={s:sum(r[-20:]) for s,r in total.items() if len(r)>=20})
    return result


def independent_targets(kind, component, days, ends, price, macro):
    stream={}; held=False; entry=None; weeks=set(ends)
    for i,d in enumerate(days):
        if d not in price: continue
        p=price[d]; m=macro.get(d,{}); a=b=None; missing=[]
        if kind=='trend_pullback':
            a=p['qqq_above120']; b=p['qqq_return5']<0 and p['qqq_up_day']
            if a is None and component!='b': missing=['QQQ_MA120']
            elif d in weeks and d>=START:
                if held:
                    if (component!='b' and not a) or p['qqq_return5']>=0 or i-entry+1>=20: held=False
                elif b and (a or component=='b'):
                    held=True; entry=i+1
            target=.7 if held else 0.
        elif kind=='overnight_intraday':
            a=p['overnight20']<0; b=p['intraday20']>0
            target=.35 if (a if component=='a' else a and b) else .7
        elif kind=='growth_inflation':
            needed=('INDPRO_change',) if component=='a' else ('CPIAUCSL_percentile',) if component=='b' else ('INDPRO_change','CPIAUCSL_percentile')
            missing=[n for n in needed if m.get(n) is None]
            if not missing:
                if component!='b': a=m['INDPRO_change']<0
                if component!='a': b=m['CPIAUCSL_percentile']>=.75
            target=.35 if (a if component=='a' else b if component=='b' else a and b) else .7
        elif kind=='cross_asset':
            required=('HYG','LQD') if component=='a' else ('TLT','GLD','SPY') if component=='b' else ('HYG','LQD','TLT','GLD','SPY')
            missing=[s for s in required if s not in p['total20']]
            if not missing:
                if component!='b': a=p['total20']['HYG']<p['total20']['LQD']
                if component!='a': b=p['qqq_return20']<0 and max(p['total20']['TLT'],p['total20']['GLD'])>p['total20']['SPY']
            target=.35 if (a if component=='a' else b if component=='b' else a and b) else .7
        else: raise ValueError('UNKNOWN_MECHANISM')
        stream[d]=dict(target=None if missing else target,status='DATA_HOLD' if missing else 'KNOWN',missing=missing,condition_a=a,condition_b=b)
    return stream


def schedule(days, ends, raw):
    result={}; active=False; release=None; week=-1
    for d in days:
        if d not in raw: continue
        if d in ends: week+=1
        known=raw[d] is not None; entering=False; exiting=False
        if known and d in ends:
            entering=bool(raw[d]) and not active; exiting=not raw[d] and active
            active=bool(raw[d])
            if exiting: release=week
        result[d]=dict(known=known,active=active,entering=entering,exiting=exiting,
            new_allowed=known and not active,refill_allowed=known and not active and (release is None or week>release))
    return result


def current_replay(bars, ends, original_price, dividends, forecasts, cost, *, mode='disabled', risk=None,
                   symmetric=False, margin=None):
    if mode not in ('disabled','gate','cut25_no_restore','cut25_half','cut25_half_delay_refill'):
        raise ValueError('UNKNOWN_TRANSFER_MODE')
    days=[b['date'] for b in bars]; weeks=set(ends)
    sched=schedule(days,ends,risk or {d:False for d in original_price})
    ml_prices={d:{**v,'base_restore_allowed':v['base_restore_allowed'] and (mode=='disabled' or sched[d]['new_allowed'])} for d,v in original_price.items() if d in sched}
    foundation=foundation_controller(dict(foundation='relative70'),original_price,{},ends)
    core=ml_controller('cut25',forecasts,ml_prices,ends,days)
    state=dict(last_q=None,last_order=0.,base_cover=0.,own_cover=0.,remaining=0.,quota=0.,batches=0,
        pending_restore=False,last_restore_day=None,core_remaining=0.,core_active=False)
    events=[]; trace={}
    def apply(day,p,q,nav,pending,base_state):
        delta=0. if state['last_q'] is None else q-state['last_q']
        if state['last_q'] is not None and not math.isclose(delta,state['last_order'],rel_tol=1e-9,abs_tol=1e-8):
            raise ValueError('TRANSFER_ACTUAL_FILL_MISMATCH')
        core_offset=min(max(0.,delta),state['core_remaining'])
        own_offset=min(max(0.,delta-core_offset),state['remaining'])
        added=min(state['own_cover'],max(0.,-delta-state['base_cover']))
        state['remaining']=max(0.,state['remaining']-own_offset)+added
        if added: events.append(dict(date=day,event='COMPONENT_COVER_FILLED',quantity=added))
        if own_offset: events.append(dict(date=day,event='COMPONENT_INVENTORY_OFFSET',quantity=own_offset))
        if state['pending_restore'] and own_offset>0:
            state['batches']+=1; state['last_restore_day']=day
            events.append(dict(date=day,event='COMPONENT_RESTORE_FILLED',quantity=own_offset))
        state['pending_restore']=False
        proposed=foundation(day,p,q,nav,pending,base_state)
        original=copy.deepcopy(proposed)
        base_cover=max(0.,-proposed['quantity']) if proposed else 0.
        extra_cover=0.; explicit_restore=False; s=sched[day]
        if symmetric and day in weeks and not state['core_active'] and not base_state['risk'] and not base_state.get('restore_pending',False) and original_price[day]['base_restore_allowed']:
            if proposed is None or proposed['reason']=='REFILL':
                qty=.7*nav/p-q
                if qty<0: proposed=dict(quantity=qty,reason='SYMMETRIC_REBALANCE_COVER',signal_date=day,signal_close=p)
        if mode!='disabled':
            if s['entering']:
                state.update(quota=0.,batches=0)
                if mode!='gate':
                    desired=.25*q
                    if desired>base_cover:
                        proposed=dict(quantity=-desired,reason='COMPONENT_COVER',signal_date=day,signal_close=p)
                        extra_cover=desired-base_cover
                events.append(dict(date=day,event='COMPONENT_ENTER',actual_shares=q))
            if s['exiting']:
                state.update(quota=state['remaining']/2,batches=0,last_restore_day=None)
                events.append(dict(date=day,event='COMPONENT_EXIT',remaining=state['remaining']))
            if not s['new_allowed'] and proposed and proposed['quantity']>0: proposed=None
            if mode=='cut25_half_delay_refill' and not s['refill_allowed'] and proposed and proposed['quantity']>0 and proposed['reason']=='REFILL':
                proposed=None; events.append(dict(date=day,event='COMPONENT_REFILL_WAIT'))
            restore=(mode in ('cut25_half','cut25_half_delay_refill') and s['new_allowed'] and day in weeks
                and state['remaining']>1e-12 and state['batches']<2 and not state['core_active'] and state['core_remaining']<=1e-12
                and not base_state['risk'] and not base_state.get('restore_pending',False) and original_price[day]['base_restore_allowed']
                and (proposed is None or proposed['reason']=='REFILL' and proposed['quantity']>=0))
            if restore:
                qty=min(state['remaining'],state['quota'])
                if qty>0 and (proposed is None or qty>proposed['quantity']):
                    proposed=dict(quantity=qty,reason='RESTORE',restore_origin='COMPONENT',signal_date=day,signal_close=p)
                    explicit_restore=True
        before=len(core.events); accepted=core(day,p,q,nav,proposed,base_state); fresh=core.events[before:]
        offsets=0.
        for e in fresh:
            if e['event']=='MACRO_INVENTORY_OFFSET':
                offsets+=e['quantity']; state['core_remaining']=max(0.,state['core_remaining']-e['quantity'])
            elif e['event']=='MACRO_COVER_FILLED': state['core_remaining']+=e['quantity']
            elif e['event']=='MACRO_ENTER': state.update(core_active=True,core_remaining=0.)
            elif e['event']=='MACRO_EXIT': state['core_active']=False
        if not math.isclose(offsets,core_offset,rel_tol=1e-9,abs_tol=1e-8): raise ValueError('TRANSFER_CORE_INVENTORY_NOT_RECONCILED')
        events.extend(fresh)
        if mode!='disabled' and not s['new_allowed'] and accepted and accepted['quantity']>0:
            raise ValueError('TRANSFER_RISK_GATE_BYPASSED')
        accepted_cover=max(0.,-accepted['quantity']) if accepted else 0.
        state.update(base_cover=base_cover,own_cover=min(extra_cover,max(0.,accepted_cover-base_cover)),last_q=q,
            last_order=accepted['quantity'] if accepted else 0.,
            pending_restore=bool(explicit_restore and accepted and accepted.get('restore_origin')=='COMPONENT'))
        trace[day]=dict(date=day,shares=q,nav=nav,original=original,proposed=copy.deepcopy(proposed),
            submitted=copy.deepcopy(accepted),component_remaining=state['remaining'],core_remaining=state['core_remaining'],
            component_added=added,component_offset=own_offset,core_offset=core_offset,batches=state['batches'],risk=copy.deepcopy(s))
        return accepted
    account=simulate(bars,ends,parameters={'base_target':.7},shock_trigger=.15,shock_cut=.1,trade_start=START,
        borrow=cost[0],extra_slippage=cost[1],dividends=dividends,risk_control=apply,margin=margin)
    return account,events,trace


def pure_one_sided(bars,ends,dividends,cost,margin=None):
    return simulate(bars,ends,parameters={'base_target':.7},trend_risk=False,warmup_weeks=1,trade_start=START,
                    borrow=cost[0],extra_slippage=cost[1],dividends=dividends,margin=margin)
