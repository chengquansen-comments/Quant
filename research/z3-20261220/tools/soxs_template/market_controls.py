"""Deterministic market-risk, recovery and finite rebound-inventory controls."""
import datetime as dt
import math


def macro_proxy(rows, days, maximum_age):
    """Date-vintage proxy only: deliberately NOT historical first-observed PIT."""
    events=[]
    for row in rows:
        if row['quality']!='PASS' or row['value'] is None or not math.isfinite(row['value']):continue
        observation=dt.datetime.fromtimestamp(row['observation_time']/1000,dt.timezone.utc).date().isoformat()
        start,end=row['vintage_start'],row['vintage_end']
        if not start or not end:continue
        events.append((max(start,observation),observation,start,end,row['collected_at'],row['value']))
    events.sort();active={};index=0;values={}
    for day in days:
        known=(dt.date.fromisoformat(day)-dt.timedelta(days=1)).isoformat()
        while index<len(events) and events[index][0]<=known:
            event=events[index];old=active.get(event[1])
            if old is None or (event[2],event[4])>(old[2],old[4]):active[event[1]]=event
            index+=1
        active={obs:e for obs,e in active.items() if e[3]>=known}
        if not active:values[day]=None;continue
        latest=max(active)
        age=(dt.date.fromisoformat(known)-dt.date.fromisoformat(latest)).days
        values[day]=active[latest][5] if age<=maximum_age else None
    return values


def build_signals(days, qqq, spy, rates, nfci):
    signals={};q_history=[];s_history=[];macro_stress=[]
    for i,day in enumerate(days):
        q,s=qqq[day],spy[day];q_history.append(q);s_history.append(s)
        rate=rates.get(day);prior=rates.get(days[i-63]) if i>=63 else None;n=nfci.get(day)
        macro=None if rate is None or prior is None or n is None else n>0 or rate-prior>=.5
        macro_stress.append(macro)
        if i<199:continue
        q_bear=q<sum(q_history[-200:])/200
        s_bear=s<sum(s_history[-200:])/200
        broad=q_bear and s_bear
        relative=q/qqq[days[i-20]]-s/spy[days[i-20]]<=-.03 and q<sum(q_history[-50:])/50
        drawdown=min(q/max(q_history[-126:])-1,s/max(s_history[-126:])-1)
        stable=(q>=max(q_history[-5:]) and q>sum(q_history[-20:])/20
                and s>sum(s_history[-20:])/20)
        signals[day]=dict(qqq_bear=q_bear,spy_bear=s_bear,broad_bear=broad,relative_weak=relative,
            macro=macro,price_or_macro=None if macro is None else broad or macro,
            price_and_macro=None if macro is None else broad and macro,
            market_drawdown=drawdown,market_stable=stable)
    return signals


def controller(policy,signals,week_ends):
    state=dict(active=False,goal=None,exit_week=None,clear_weeks=0,quota=0.,peak=20000.,
               nav_history=[],index=0,last_q=0.,attack_remaining=0.,attack_deadline=None,
               armed=False,latched=False,last_attack=-20,last_base_risk=False,base_restore_goal=None)
    events=[]
    def apply(day,price,shares,nav,pending,base_state):
        signal=signals[day];risk=signal[policy['signal']]
        index=state['index'];state['index']+=1
        if shares<state['last_q']:
            state['attack_remaining']=max(0.,state['attack_remaining']-(state['last_q']-shares))
        state['last_q']=shares
        if base_state['risk'] and not state['last_base_risk']:
            state['base_restore_goal']=max(0.,base_state.get('entry_shares',shares)-state['attack_remaining'])
        state['last_base_risk']=base_state['risk']
        if pending and pending['reason']=='RESTORE' and state['base_restore_goal'] is not None:
            allowed=max(0.,state['base_restore_goal']-max(0.,shares-state['attack_remaining']))
            old_qty=pending['quantity']
            pending={**pending,'quantity':min(old_qty,allowed)} if allowed>0 else None
            if allowed<old_qty:events.append(dict(date=day,event='BASE_RESTORE_CLIPPED_TEMP_INVENTORY',excluded=old_qty-allowed))
            state['base_restore_goal']=None
        state['peak']=max(state['peak'],nav)
        state['nav_history'].append(nav)
        week=dt.date.fromisoformat(day).isocalendar()[:2]
        if risk is None:
            state.update(clear_weeks=0,exit_week=week)
            if pending and pending['quantity']>0:pending=None
            if state['attack_deadline'] is not None and index>=state['attack_deadline']:
                qty=-min(shares,state['attack_remaining'])
                if qty<0 and (not pending or qty<pending['quantity']):
                    pending=dict(quantity=qty,reason='ATTACK_EXPIRY',signal_close=price,signal_date=day)
                state['attack_deadline']=None
            events.append(dict(date=day,event='DATA_BLOCKED_NO_NEW_SHORTS'))
            return pending
        account_dd=nav/state['peak']-1
        observed_dd=signal['market_drawdown'] if policy.get('attack')=='market' else account_dd
        threshold=-.15 if policy.get('attack')=='market' else -.20
        if observed_dd>-.10:state['latched']=False
        if observed_dd<=threshold and not state['latched']:state['armed']=True
        if risk:
            if not state['active']:
                core=max(0.,shares-state['attack_remaining'])
                state.update(active=True,goal=core,clear_weeks=0,exit_week=None,quota=0.)
                events.append(dict(date=day,event='REGIME_ENTER',entry_core_shares=core))
            if pending and pending['quantity']>0:pending=None
            if policy['action']=='cover' and day in week_ends and shares>0:
                qty=-.1*shares
                if not pending or qty<pending['quantity']:
                    pending=dict(quantity=qty,reason='REGIME_RISK_COVER',signal_close=price,signal_date=day)
        else:
            if state['active']:
                deficit=max(0.,state['goal']-max(0.,shares-state['attack_remaining']))
                state.update(active=False,exit_week=week,clear_weeks=0,
                             quota=deficit*policy['step'])
                events.append(dict(date=day,event='REGIME_EXIT',unrestored=deficit))
                if deficit==0:state['goal']=None
            if state['goal'] is not None and pending and pending['reason']=='RESTORE':pending=None
            if state['goal'] is not None and not base_state['risk'] and state['attack_remaining']<=1e-9 and day in week_ends:
                if state['exit_week'] is not None and week>state['exit_week']:state['clear_weeks']+=1
                ready=state['clear_weeks']>=policy['wait']
                deficit=max(0.,state['goal']-shares)
                if deficit==0 or policy['step']==0:state['goal']=None
                elif ready and (not pending or pending['quantity']>=0):
                    qty=min(deficit,state['quota'])
                    if qty>0 and (not pending or qty>pending['quantity']):
                        pending=dict(quantity=qty,reason='REGIME_RESTORE',signal_close=price,signal_date=day)
        # Temporary attack inventory expires after 20 trading sessions; prior covers consume it first.
        if state['attack_deadline'] is not None and index>=state['attack_deadline']:
            qty=-min(shares,state['attack_remaining'])
            if qty<0 and (not pending or qty<pending['quantity']):
                pending=dict(quantity=qty,reason='ATTACK_EXPIRY',signal_close=price,signal_date=day)
            state['attack_deadline']=None
        can_attack=(policy.get('attack') and not risk and not base_state['risk'] and not base_state.get('restore_pending',False)
                    and (not pending or pending['reason']!='RESTORE') and state['goal'] is None
                    and state['armed'] and not state['latched'] and index-state['last_attack']>=20
                    and (not pending or pending['quantity']>=0) and state['attack_remaining']<=1e-9)
        navs=state['nav_history']
        stable=signal['market_stable'] if policy.get('attack')=='market' else (
            len(navs)>=10 and nav>=max(navs[-5:]) and nav>=1.05*min(navs[-10:]))
        if can_attack and stable:
            qty=max(0.,policy['target']*nav/price-shares)
            if qty>0 and (not pending or qty>pending['quantity']):
                pending=dict(quantity=qty,reason=policy['attack'].upper()+'_REBOUND_ATTACK',signal_close=price,signal_date=day)
                state.update(attack_remaining=qty,attack_deadline=index+20,last_attack=index,armed=False,latched=True)
                events.append(dict(date=day,event=pending['reason'],quantity=qty,target=policy['target']))
        if pending and pending['reason'] in ('REGIME_RISK_COVER','REGIME_RESTORE','ATTACK_EXPIRY'):
            events.append(dict(date=day,event=pending['reason'],quantity=pending['quantity']))
        return pending
    apply.events=events
    return apply
