"""TIME-0: frozen decision-clock checks and read-only state/target snapshots."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd

from tools.market.all_weather_stage1r import BASELINE, capture, csv, js, s, sha, years
from tools.market.all_weather_v21 import engine, metrics, pipe_a

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'reports/research/all-weather-decision-timescale'
R1='e56aee0e01f7821ebf1567b5612b653063c6a7a7'
BASE0='74c87553eb82c3f0ee76da07819216d2618554c5'
ROLL_ARCHIVE='888e83cae897e2bb8efe148959afad45898294e7'
VERSION='AW-NG-TIME@1.0.0'
ASSETS=s.old.ASSETS
MOMETS=(1,5,10,21,63)
KEYS=('ERC','MOM','RV10','DBC')
P=s.old.PARAMS
RP=s.archive.frozen
BAND=.01
EPS=1e-10


def period(date):
    year=int(date[:4])
    return '2008-2015' if year<=2015 else '2016-2020' if year<=2020 else '2021-2026'


def protocol(out):
    js(out/'protocol.json',dict(version=VERSION,stage='TIME-0',research_chain='all-weather-decision-timescale',
         baseline=BASELINE,baseline_evidence=R1,base0_evidence=BASE0,roll0_archival_state=ROLL_ARCHIVE,
         history=[s.old.START,s.old.END],historical_class='already seen',assets=ASSETS,
         frozen_parameters=asdict(P),risk_budget=dict(zip(ASSETS[:-1],RP.BUDGET,strict=True)),
         caps=dict(zip(RP.GROUPS,RP.CAPS,strict=True)),baseline_reproduction=[5,10,20],
         exchanges='XNYS single calendar; final true week-end regular session as fixed weekly observation',
         availability='frozen adjusted panel through each regular close; no future closes in observation; next open when official engine has a pending target',
         daily_scope='point-in-time unchanged formulas, local target vectors only, no order, return or candidate NAV',
         states='MOM sign; RV10 source eligibility and post-DBC-filter; DBC daily guard; ERC target is continuous and has no binary trade state',
         state_spells='Each observed flip starts a new state spell. Compare future observed states at 1/5/10/21/63 sessions, record continuous duration and censoring. Spells can overlap across assets.',
         delay='A pre-month-end state spell is missed if it ends on/before the month-end close. Reversion means state returns to pre-flip before or at that close. Group weeks/months as support, no iid inference.',
         calendar_band=BAND,band_purpose='One percentage point reporting band only, never used as a trading threshold.',
         counterfactual='Compare latest full month-end target and its frozen pre-protection book with current DBC sizing only; independent and sequential input substitutions only. No portfolio path.',
         same_day_attribution_order=KEYS,actual_turnover='Frozen engine gross equity trades plus BIL funding turnover where charged, and dollar costs',
         no_new_candidate_backtests=True,no_new_data=True,production_unchanged=True))


def exact_ledger(out):
    m,base,guard,_,f0=s.frozen()
    s.prefix_tests(m,base,guard,f0)
    archive=pd.read_csv(s.OUT/'all_daily_nav.csv.gz')
    receipt=json.loads((s.ROOT/'stage1-recovery/frozen_input_receipt.json').read_text('utf-8'))
    p=s.OUT/'all_daily_nav.csv.gz'
    assert sha(p)==receipt['files'][p.relative_to(ROOT).as_posix()]['sha256']
    verified=[]
    for bps in s.FEES:
        f=f0 if bps==10 else engine.replay(m,base,bps)
        assert f.date.equals(archive.date)
        gap=float(np.max(np.abs(f.nav-archive[f'S0_{bps}_0'])))
        assert gap<2e-7
        spy=pd.DataFrame(dict(date=f.date,nav=archive[f'SPY_{bps}_0']))
        z=metrics.risk_metrics(metrics.returns(f),m.cash_returns[m.start:],years(f.date))
        verified.append(dict(bps=bps,max_nav_error_usd=gap,**z,**capture(f,spy),
                             actual_gross_turnover=f.turnover.sum()/years(f.date),cost_usd=f.cost.sum()))
    assert len(f0)==4654 and len(m.month_ends)==223
    assert round(verified[1]['up_capture'],9)==round(.381590181123,9)
    js(out/'baseline_reproduction.json',dict(status='PASSED',sessions=4654,targets=223,
         frozen_basis=BASELINE,nav_sha256=sha(p),rates=verified,prefix_state_test=True))
    return m,base,guard,f0


def observations(m,t,dbc):
    c=pipe_a.estimate(m.returns,t)
    erc=RP.cap_weights(RP.risk_parity(c))
    mom=np.sign(m.log_index[t-21]-m.log_index[t-210])
    ex=s.rv.cash_excess(m,t,126)
    vol=m.returns[t-62:t+1].std(axis=0,ddof=1)*np.sqrt(252.)
    rv=(s.rv.ranks(ex)<=2)&(s.rv.ranks(vol)<=2)&(ex>0.)
    return (erc,mom,rv,dbc),ex,vol


def read_target(inputs):
    erc,mom,rv,dbc=inputs
    tilt=RP.cap_weights(erc*(1.+P.momentum*mom))
    gold=s.leg.stress.transfer(tilt,'TLT',{'GLD':1.},P.gold_shift)
    mask=rv.copy()
    mask[4]=mask[4] and not dbc
    tactical=s.rv.tilt(gold,mask,P.rv_budget)
    overlay=tactical.copy()
    if dbc:
        overlay[4]*=1.-P.dbc_cut
    target=s.old.cash_weight(overlay)
    assert np.isclose(target.sum(),1.) and target.min()>-EPS
    return target,tactical,mask


def one_module_state(anchor,now):
    frozen=read_target(anchor)[0]
    work=list(anchor)
    ordered=[]
    independent=[]
    previous=frozen
    for i in range(len(work)):
        test=list(anchor)
        test[i]=now[i]
        independent.append(read_target(test)[0]-frozen)
        work[i]=now[i]
        t=read_target(work)[0]
        ordered.append(t-previous)
        previous=t
    np.testing.assert_allclose(np.sum(ordered,axis=0),previous-frozen,atol=1e-12)
    return np.array(ordered),np.array(independent)


def calendar_for(m):
    cal=xc.get_calendar('XNYS',start=m.dates[m.start-1],end='2026-12-15')
    a=pd.DataFrame(dict(day=cal.sessions.strftime('%Y-%m-%d'),session=cal.sessions))
    a['week']=a.session.dt.to_period('W-FRI')
    a['week_close']=a.day.eq(a.groupby('week').day.transform('last'))
    keep=a.set_index('day').loc[m.dates[m.start-1:]]
    assert keep.index.is_unique
    return cal,set(keep.index[keep.week_close])


def snapshot(m,base,guard):
    days=np.arange(m.start-1,len(m.dates))
    close=set(m.month_ends)
    cal,weeks=calendar_for(m)
    daily={}
    mixes=[]
    w=[]
    states=[]
    layers=[]
    current_month=None
    original_signal=[]
    month_changes=[]
    ref=pd.read_csv(s.FROZEN/'frozen_monthly_target_reference.csv').set_index('date')
    for t in days:
        a=m.dates[t]
        now,ex,vol=observations(m,t,bool(guard[t,4]))
        target,premonth,filtered=read_target(now)
        if t in close:
            if current_month is not None:
                oa=daily[current_month]
                old=read_target(oa)[0]
                om, oi=one_module_state(oa,now)
                gap=target-old
                for j,asset in enumerate(ASSETS):
                    u=om[:,j]
                    month_changes.append(dict(date=a,previous_month_end=m.dates[current_month],asset=asset,
                        net_month_end_target_delta=gap[j],gross_inputs_L1=np.abs(u).sum(),
                        same_day_cancelled_L1=np.abs(u).sum()-abs(gap[j]),
                        opposed=bool(np.any(u>EPS)&np.any(u<-EPS)),
                        **{f'ordered_{k}':u[i] for i,k in enumerate(KEYS)}))
            current_month=t
            np.testing.assert_allclose(premonth,base.targets[t],atol=1e-12)
            np.testing.assert_allclose(target,ref.loc[a,list(ASSETS)].to_numpy(float),atol=2e-11)
        assert current_month is not None
        daily[t]=now
        anchor=daily[current_month]
        month_target, pre_guard_anchor, _=read_target(anchor)
        sizing_only=pre_guard_anchor.copy()
        if now[-1]:
            sizing_only[4]*=1.-P.dbc_cut
        awake_guard=s.old.cash_weight(sizing_only)
        eday=a in weeks
        ordinal=m.dates[current_month]
        ordered,isolated=one_module_state(anchor,now)
        net=target-month_target
        nonl=net-isolated.sum(axis=0)
        old=target if not original_signal else mixes[-1]
        for j,symbol in enumerate(ASSETS):
            w.append(dict(date=a,t=t,anchor_month_end=ordinal,session_from_anchor=t-current_month,
                          asset=symbol,weekly_observation=eday,month_end=t in close,period=period(a),
                          fresh_target=target[j],fixed_last_month_target=month_target[j],fixed_with_daily_guard_reference=awake_guard[j],
                          intramonth_residual_vs_guard=target[j]-awake_guard[j],
                          deviation_vs_fixed_month=net[j],
                          yesterday_snapshot_change=target[j]-old[j]))
            if j<5:
                states.extend([
                    dict(date=a,t=t,asset=symbol,channel='MOM',state=int(now[1][j]),weekly=eday,month_end=t in close,
                         signed_indicator=m.log_index[t-21,j]-m.log_index[t-210,j]),
                    dict(date=a,t=t,asset=symbol,channel='RV10_raw',state=int(now[2][j]),weekly=eday,month_end=t in close,
                         signed_indicator=ex[j],volatility63=vol[j]),
                    dict(date=a,t=t,asset=symbol,channel='RV10_eligible',state=int(filtered[j]),weekly=eday,month_end=t in close,
                         signed_indicator=ex[j],volatility63=vol[j])])
        states.append(dict(date=a,t=t,asset='DBC',channel='DBC_protection',state=int(now[-1]),weekly=eday,month_end=t in close))
        for j,asset in enumerate(ASSETS):
            u=ordered[:,j]
            gross=float(np.abs(u).sum())
            layers.append(dict(date=a,t=t,asset=asset,period=period(a),month_end=t in close,
                               fixed_gold_instruction=P.gold_shift,
                               **{f'ordered_{k}':u[i] for i,k in enumerate(KEYS)},
                               **{f'isolated_{k}':isolated[i,j] for i,k in enumerate(KEYS)},
                               gross_ordered_delta=gross,net_target_delta=net[j],
                               cancelled_gross=gross-abs(net[j]),
                               opposite_directions=bool(np.any(u>EPS)&np.any(u<-EPS)),
                               all_active_aligned=bool((np.sum(abs(u)>EPS)>1) and not (np.any(u>EPS)&np.any(u<-EPS))),
                               interaction_residual=nonl[j]))
        original_signal.append(dict(date=a,t=t,official_shadow_date=m.dates[current_month],
                             exchange_regular_close_utc=cal.session_close(a).isoformat(),
                             next_official_regular_open_utc=cal.session_open(m.dates[t+1]).isoformat()
                                if t+1<len(m.dates) else '',
                             decision_eligible_month_end=t in close,weekly_observation=eday,
                             causal_row=True))
        mixes.append(target)
    return map(pd.DataFrame,(w,states,layers,original_signal,month_changes))


def verify_prefix(m,w):
    from dataclasses import replace
    results=[]
    for date in ('2009-03-12','2018-02-06','2022-06-14','2025-04-09'):
        t=m.dates.index(date)
        part=replace(m,dates=m.dates[:t+1],opens=m.opens[:t+1],closes=m.closes[:t+1],
                     log_index=m.log_index[:t+1],returns=m.returns[:t+1],bill_open=m.bill_open[:t+1],
                     bill_close=m.bill_close[:t+1],cash_returns=m.cash_returns[:t+1])
        state=s.tuning.protections(part.log_index,P.dbc_ma)[t,4]
        vec=read_target(observations(part,t,bool(state))[0])[0]
        saved=w[w.date.eq(date)].fresh_target.to_numpy()
        error=float(np.abs(vec-saved).max())
        np.testing.assert_allclose(vec,saved,rtol=0.,atol=1e-12)
        results.append(dict(date=date,prefix_rows=t+1,max_weight_error=error,passed=True))
    return results


def signal_events(states,w):
    result=[]
    diag=[]
    for (channel,asset),a in states.groupby(['channel','asset'],sort=False):
        a=a.sort_values('t').reset_index(drop=True)
        x=a.state.to_numpy()
        t=a.t.to_numpy()
        n=len(a)
        m=a.month_end.to_numpy()
        week=a.weekly.to_numpy()
        m_ix=np.flatnonzero(m)
        fseq=np.flatnonzero(np.r_[False,x[:-1]!=x[1:]])
        ds=w[w.asset.eq(asset)].sort_values('t')
        assert len(ds)==n
        for i,start in enumerate(fseq):
            end=int(fseq[i+1]) if i+1<len(fseq) else n
            upcoming=m_ix[m_ix>=start]
            decision=int(upcoming[0]) if len(upcoming) else None
            weekly=np.flatnonzero(week[start:end])
            if decision is not None and week[decision] and decision<end:
                assert len(weekly)>0
            observed_week_offset=int(weekly[0]) if len(weekly) else None
            lag=decision-int(start) if decision is not None else None
            observed_decision=bool(decision is not None and decision<end)
            right=bool(end==n)
            old=int(x[start-1])
            drift=ds.intramonth_residual_vs_guard.iloc[start]
            item=dict(channel=channel,asset=asset,flip_date=a.date.iloc[start],period=period(a.date.iloc[start]),
                      t=int(t[start]),from_state=old,to_state=int(x[start]),
                      first_diverged_from_frozen_monthly_state=bool(x[start]!=x[np.flatnonzero(m[:start+1])[-1]]),
                      session_length=int(end-start),right_censored=right,
                      short_noise_le5_sessions=(end-start<=5) if not right else None,
                      is_intramonth=not bool(m[start]),next_month_end=a.date.iloc[decision] if decision is not None else '',
                      planned_sessions_to_month_end=lag,seen_at_month_end=observed_decision if decision is not None else None,
                      reverted_to_preflip_before_month_end=bool(np.any(x[start+1:decision+1]==old))
                         if decision is not None else None,
                      expires_before_month_end=bool(end<=decision) if decision is not None else None,
                      seen_at_week_close_timestamp=a.date.iloc[start+observed_week_offset]
                         if observed_week_offset is not None else '',
                      sessions_to_first_eligible_week_close=observed_week_offset,
                      seen_at_week_close_strictly_before_month_end=bool(observed_week_offset is not None and observed_week_offset<lag)
                         if lag is not None else None,
                      guard_adjusted_fresh_target_deviation_start=drift)
            for h in MOMETS:
                known=start+h<n
                item[f'available_{h}']=known
                item[f'same_state_at_{h}']=bool(x[start+h]==x[start]) if known else None
                item[f'unbroken_state_through_{h}']=bool(start+h<end) if known else None
            result.append(item)
        switch_months={a.date.iloc[i][:7] for i in fseq}
        diag.append(dict(channel=channel,asset=asset,observed_days=n,original_switches=len(fseq),months_with_switches=len(switch_months),
                         last_date=a.date.iloc[-1],weekly_observations=int(week.sum())))
    return pd.DataFrame(result),pd.DataFrame(diag)


def persistence(events):
    rows=[]
    for (channel,asset),g in events.groupby(['channel','asset'],sort=False):
        groups=[('all',g)]+list(g.groupby('period',sort=False))
        for win,h in groups:
            for horizon in MOMETS:
                eligible=h[h[f'available_{horizon}'].eq(True)]
                k=h[h.is_intramonth & h.seen_at_month_end.notna()]
                rows.append(dict(channel=channel,asset=asset,period=win,horizon_sessions=horizon,
                                 state_spells=len(h),available_spells=len(eligible),
                                 event_months=h.flip_date.str[:7].nunique(),
                                 supported_years=h.flip_date.str[:4].nunique(),
                                 endpoint_state_unchanged=eligible[f'same_state_at_{horizon}'].eq(True).mean(),
                                 continuously_unchanged=eligible[f'unbroken_state_through_{horizon}'].eq(True).mean(),
                                 median_observed_duration=h.loc[~h.right_censored,'session_length'].median(),
                                 comparable_intramonth_events=len(k),reverted_before_refresh=k.reverted_to_preflip_before_month_end.eq(True).mean(),
                                 expired_before_refresh=k.expires_before_month_end.eq(True).mean(),
                                 seen_by_week_close=k.seen_at_week_close_timestamp.ne('').mean(),
                                 seen_at_week_close_before_month_end=k.seen_at_week_close_strictly_before_month_end.eq(True).mean(),
                                 median_planned_wait=k.planned_sessions_to_month_end.median(),
                                 median_effective_wait=k.loc[k.seen_at_month_end.eq(True),'planned_sessions_to_month_end'].median()))
    return pd.DataFrame(rows)


def deviation_episodes(w):
    rows=[]
    for asset,g in w.groupby('asset',sort=False):
        g=g.sort_values('t').reset_index(drop=True)
        for kind,col in [('frozen_month','deviation_vs_fixed_month'),('daily_guard_common','intramonth_residual_vs_guard')]:
            v=g[col].to_numpy()
            active=np.select([v>=BAND,v<=-BAND],[1,-1],default=0)
            changes=np.flatnonzero(np.r_[True,active[1:]!=active[:-1],True])
            for a,b in zip(changes[:-1],changes[1:],strict=True):
                if not active[a]:
                    continue
                q=g.iloc[a:b]
                rows.append(dict(asset=asset,comparison=kind,start=q.date.iloc[0],end=q.date.iloc[-1],
                                 period=period(q.date.iloc[0]),direction=int(active[a]),days=b-a,
                                 max_abs_deviation=float(np.max(abs(v[a:b]))),
                                 weekly_confirmed=int(q.weekly_observation.sum()),right_censored=b==len(g)))
    return pd.DataFrame(rows)


def turnover(m,f0,w,layers,clocks):
    old=pd.read_csv(s.FROZEN/'orders_fills.csv')
    z=old.merge(clocks.drop(columns='causal_row'),left_on='signal_date',right_on='date',validate='one_to_one')
    z=z.merge(f0[['date','turnover','trade_notional','cost','cash','nav']],
              left_on='execution_date',right_on='date',suffixes=('','_held'),validate='one_to_one')
    np.testing.assert_allclose(z.notional_total,z.trade_notional,atol=1e-7,rtol=0.)
    np.testing.assert_allclose(z.fee_total,z.cost,atol=1e-8,rtol=0.)
    flag=z.notional_total.gt(EPS)
    for q in z.itertuples():
        assert m.dates[q.t+1]==q.execution_date
    risk_total=z[['open_notional_'+a for a in ASSETS[:-1]]].abs().sum(axis=1)
    z['gross_trade_risk_legs']=risk_total
    z['gross_trade_BIL_funding']=z.notional_total-risk_total
    before=f0.set_index('t')
    qty=[]
    for row in z.itertuples():
        desired=np.array([getattr(row,'target_'+k) for k in ASSETS])
        if row.t in before.index:
            pre=before.loc[row.t]
            held=np.r_[pre[['w_'+k for k in ASSETS[:-1]]].to_numpy(float),pre.cash/pre.nav]
        else:
            held=np.array([0.,0.,0.,0.,0.,1.])
        qty.append(np.abs(desired-held).sum())
    z['actual_signal_close_target_minus_held_L1']=qty
    z['gross_fill_pct_minus_close_L1']=z.turnover-z.actual_signal_close_target_minus_held_L1
    z['positive_actual_fill']=flag
    z['period']=z.execution_date.map(period)
    timeline=w.pivot(index='date',columns='asset',values='fresh_target')
    weekly=set(clocks.date[clocks.weekly_observation])
    timeline_daily=timeline.diff().abs().sum(axis=1)
    timeline_week=timeline.loc[timeline.index.isin(weekly)].diff().abs().sum(axis=1)
    rows=[]
    for name in ['all','2008-2015','2016-2020','2021-2026']:
        zz=z if name=='all' else z[z.period.eq(name)]
        # The published annual ratio comes from 2008-06-02 through 2026-11-30.
        window=f0 if name=='all' else f0[f0.date.map(period).eq(name)]
        annual=years(window.date)
        labels=timeline_daily.index.map(period)
        vl=timeline_daily if name=='all' else timeline_daily[labels==name]
        wl=timeline_week if name=='all' else timeline_week[timeline_week.index.map(period)==name]
        for kind,g in [('all',zz),*list(zz.groupby('event',sort=True))]:
            traded=g[g.positive_actual_fill]
            rows.append(dict(period=name,event=kind,signal_cycles=len(g),positive_fills=len(traded),
                             actual_turnover_annual=traded.turnover.sum()/annual,accrued_cost_usd=traded.cost.sum(),
                             actual_notional_usd=traded.notional_total.sum(),
                             risk_leg_notional_usd=traded.gross_trade_risk_legs.sum(),cash_funding_notional_usd=traded.gross_trade_BIL_funding.sum(),
                             observed_target_close_gap_L1=traded.actual_signal_close_target_minus_held_L1.mean(),
                             mean_actual_fill_L1=traded.turnover.mean(),
                             diagnostic_adjacent_daily_target_L1=sum(vl) if kind=='all' else None,
                             diagnostic_adjacent_weekly_target_L1=sum(wl) if kind=='all' else None,
                             unique_next_open=True))
    reversal=[]
    for a in ASSETS:
        diff=timeline[a].diff().to_numpy()
        for win in ['all','2008-2015','2016-2020','2021-2026']:
            mask=np.ones(len(diff),dtype=bool) if win=='all' else np.array(timeline.index.map(period)==win)
            large=np.abs(diff)>=BAND
            nxt=np.r_[diff[1:],np.nan]
            reversal.append(dict(asset=a,period=win,pct_band=BAND,snapshot_changes_in_band=int((large&mask).sum()),
                                 next_session_opposite_sign=int(np.sum(large&mask&(diff*nxt<0))),
                                 next_session_opposite_and_in_band=int(np.sum(large&mask&(np.abs(nxt)>=BAND)&(diff*nxt<0)))))
    report=pd.DataFrame(rows)
    check=report.query("period == 'all' and event == 'all'").iloc[0]
    np.testing.assert_allclose(check.actual_turnover_annual,f0.turnover.sum()/years(f0.date),rtol=0.,atol=1e-12)
    return report,z,pd.DataFrame(reversal)


def conflict_summary(layers):
    a=layers[~layers.month_end].copy()
    grouped=a.groupby(['date','period']).agg(gross=('gross_ordered_delta','sum'),
                 net=('net_target_delta',lambda x:abs(x).sum()),same_day_offset=('cancelled_gross','sum'),
                 opposing_legs=('opposite_directions','sum'),interaction=('interaction_residual',lambda x:abs(x).sum())).reset_index()
    rows=[]
    for name,z in [('all',grouped),*list(grouped.groupby('period',sort=False))]:
        rows.append(dict(period=name,dates=len(z),dates_with_opposition=int(z.opposing_legs.gt(0).sum()),
                         chronological_intra_day_L1_gross=z.gross.sum(),
                         target_L1_net=z.net.sum(),fraction_cancelled=float(z.same_day_offset.sum()/z.gross.sum()),
                         avg_absolute_isolation_interaction=z.interaction.mean()))
    return pd.DataFrame(rows),grouped


def clocks(out):
    risk='收盘确认，下一 XNYS 常规开盘；一次合并目标'
    stages=[
     ('ERC','XNYS日总回报','210日协方差+25%对角收缩、正权重ERC与资本上限','月末重算','月末有效ERC资本权重保留','月末参与完整目标',
      risk,'在公式阶段应用组上限，开盘成交受可用资金限制','tools/market/all_weather_p0_dynamic_tuning.py:58'),
     ('MOM','XNYS日总回报','日-210至日-21方向，乘1+0.4375*sign，再配平及上限','原系统仅月末算','月末方向冻结','月末进入净目标',
      risk,'资本上限二次校验','tools/market/all_weather_p0_dynamic_tuning.py:72'),
     ('GOLD','前序资本权重','按限制从TLT向GLD转移最多5pp','固定规则在月末流水线中计算','不含方向状态','月末，实转受上限与现有TLT权重约束',
      risk,'不足时裁到可用资金/容量','tools/market/all_weather_p0_dynamic_tuning.py:76'),
     ('RV10','XNYS日总回报及BIL','126日超BIL、63日实现波动，要求两类排名前二且超额为正','原系统只在月末计算排名','月末筛入，DBC当天保护会挡掉DBC资格','月末从非接收腿至接收腿最多10pp',
      risk,'分配受资金及组上限约束','tools/market/all_weather_relative_strength.py:42'),
     ('DBC','XNYS日总回报','日观察SMA20/120，平手沿用上一实际状态','日且月末都观察','日均线翻转','月末以月末目标打折；月中只在状态翻转时按当时持仓和月末参考调整DBC',
      '下一常规开盘。与月末重合按完整合并账本；月中不重新求解所有资产。',
      '恢复受商品上限及当时可用现金约束','tools/market/all_weather_leg_protection.py:55'),
     ('BIL','XNYS日账本中BIL调整价','跨夜和日内分别计息，持仓交易按扣费后剩余规模','计息每日；没有预测信号','现金状态随资金和成交实时更新','月末变化及DBC调整的资金差；不设独立择时目标',
      '开盘按股票等风险腿成交的净资金改变BIL；卖后买、资金不足缩放',
      '每个开盘验目标、资金非负、每日账本守恒。BIL资金变动成本计入总交易额。','tools/market/all_weather_v21/engine.py:114')]
    csv(out/'decision_clock_matrix.csv',pd.DataFrame(stages,columns=['module','input_frequency','formula','calculation_frequency',
         'state_frequency','target_frequency','execution_frequency','risk_check_frequency','source']))


def prior(out):
    a=ROOT/'data/local/market_research/classic_all_weather'
    f=s.ROOT
    rows=[
     ('v2.1 A',a/'risk-parity-v2_1_0/pipeline_a.md','协方差和资本锚','风险窗口估计机制对照；不等于新观察时钟','部分重叠'),
     ('v2.1 B',a/'risk-parity-v2_1_0/pipeline_b.md','压力与减仓延时','波动、降仓和同敞口比较；不是同一原信号提早更新','部分重叠'),
     ('v2.1 D',a/'risk-parity-v2_1_0/pipeline_d.md','周期、阈值及无交易区间','固定月末、跨月、偏离触发与风险恢复的独立路径，普通再平衡已覆盖','已覆盖'),
     ('v2.1 E',a/'risk-parity-v2_1_0/pipeline_e.md','月频与周频反转','周频达到最近月度目标/反转执行；没有全部信号周频重算','部分重叠'),
     ('v3 风险预算',a/'risk-parity-v3_0_0/equity_budget.md','股票倾斜与趋势','日/周频交易不是其研究对象，仍是月度组目标','参照'),
     ('v3 久期',a/'risk-parity-v3_0_0/duration.md','固定和动态久期','同久期反证作用于债券暴露，不更换信号时钟','参照'),
     ('v4 C',a/'risk-parity-v4_0_0/pipeline_c.md','部分/阈值/周/月反转与再平衡','C03周末读取最新月度战略目标，周反转需同频对照','部分重叠'),
     ('v4 集成',a/'risk-parity-v4_0_0/report.md','合并与冲突','原研究已预定交易统一净额，交互已有反证','已覆盖'),
     ('v5 竞争基准',a/'risk-parity-v5_0_0/report.md','净额、部分再平衡、静态买入与月度调仓','月中反转恢复旧目标；实际下单同订单篮子净额结算','已覆盖'),
     ('v5 动量与反转',a/'risk-parity-v5_0_0/conclusions.md','交易成本与回撤','增强显著性与同风险对照不通过；未替代冻结版本','参照'),
     ('P0 策略',a/'p0_rv10_dynamic_neighbours_v1_2_0/report.md','基础动量和DBC保护','月度目标中动量及DBC日保护已存在','已覆盖'),
     ('Stage 0 对时',f/'stage0/protocol.json','月末目标和延迟成交','目标延迟两次开盘；在晚一开盘前重算份额','已有时钟对照'),
     ('Stage 0 否定记录',f/'rejected_hypotheses.md','已看频率/延时假设','简单提高频率独立优势不足；R7曾登记为后续问题','部分重叠'),
     ('Stage 1',f/'stage1/stage1_index.md','两级保护、原生事件、固定金债','已有跨日保护和冻结份额的延迟反证','已有保护反证'),
     ('Stage 1M',f/'macro-risk/macro_prediction_protocol.json','宏观首发和额外日延迟','宏观观测独立，不能当作股票或金债执行时钟','已冻结'),
     ('Stage 1R',f/'stage1-recovery/stage1r_index.md','恢复和两种一日延迟','A冻结份额、B移后按可见价重算，未重开异步机制','已有执行延迟对照'),
     ('BASE-0',ROOT/'reports/research/all-weather-base-architecture/evidence_index.md','底仓公式及恢复顺周期','月末权重阶段、价格冲击与风险估计的慢速恢复；未重算月内候选收益','月频审计证据'),
     ('I0/ROLL-0',ROOT/'reports/research/all-weather-commodity-roll/evidence_index.md','工具选择/展期','大类工具机制和原生期货时钟均阻塞，本轮资产池不变','范围外，保留关闭')]
    ans=[]
    for name,path,topic,difference,decision in rows:
        if not path.is_file():
            raise FileNotFoundError(path)
        assert path.read_text('utf-8-sig').strip()
        ans.append(dict(version=name,topic=topic,scope_difference=difference,coverage=decision,
                        source=path.relative_to(ROOT).as_posix(),sha256=sha(path)))
    csv(out/'prior_research_inventory.csv',ans)


def run(out):
    protocol(out)
    clocks(out)
    prior(out)
    m,base,g,f0=exact_ledger(out)
    print('Frozen baseline: 4654 sessions, 223 targets, 5/10/20bp. Computing original-signal snapshots.',flush=True)
    w,states,layers,cal,monthly=snapshot(m,base,g)
    js(out/'prefix_validation.json',dict(rolling_origin_checks=verify_prefix(m,w),frozen_prefix_valid=True,
         latest_snapshot=m.dates[-1],last_complete_week_observation=cal.loc[cal.weekly_observation,'date'].iloc[-1]))
    event,cover=signal_events(states,w)
    persist=persistence(event)
    rounds=deviation_episodes(w)
    t,journal,rev=turnover(m,f0,w,layers,cal)
    conflicts,conflict_daily=conflict_summary(layers)
    for name,value in [
        ('observation_clock.csv',cal),('signal_state_diagnostics.csv',states),('signal_spells.csv',event),
        ('signal_event_counts.csv',cover),('signal_persistence.csv',persist),('intramonth_target_deviation.csv',w),
        ('target_deviation_spells.csv',rounds),('module_conflict_diagnostics.csv',layers),
        ('module_conflict_summary.csv',conflicts),('month_end_target_conflicts.csv',monthly),
        ('turnover_diagnostics.csv',t),('frozen_execution_audit.csv',journal),('snapshot_direction_reversals.csv',rev)]:
        csv(out/name,value)
    q=w[~w.month_end].copy()
    metrics_assets={}
    for a,c in q.groupby('asset'):
        ares=c.intramonth_residual_vs_guard.abs()
        z=rounds.query("asset == @a and comparison == 'daily_guard_common'")
        metrics_assets[a]=dict(avg_abs_guard_adjusted_gap=float(ares.mean()),p95_abs_guard_adjusted_gap=float(ares.quantile(.95)),
                               in_reporting_band_day_share=float(ares.ge(BAND).mean()),
                               avg_abs_frozen_calendar_gap=float(c.deviation_vs_fixed_month.abs().mean()),band_spells=len(z),
                               median_band_spell_length=float(z.days.median()) if len(z) else None,
                               band_spells_at_least_5days=int(z.days.ge(5).sum()),band_months=int(z.start.str[:7].nunique()))
    main=t.query("period == 'all'")
    def count(sid):
        return int(main.loc[main.event.eq(sid),'positive_fills'].sum())
    channel={}
    for k,a in event.groupby('channel'):
        z=a.query('is_intramonth').loc[lambda g:g.seen_at_month_end.notna()]
        each={}
        for h in MOMETS:
            x=z[z[f'available_{h}'].eq(True)]
            each[str(h)]=dict(comparable=len(x),continuous_persistence=x[f'unbroken_state_through_{h}'].eq(True).mean(),
                              endpoint_same=x[f'same_state_at_{h}'].eq(True).mean())
        channel[k]=dict(total_flips=len(a),comparable_intramonth_flips=len(z),months=z.flip_date.str[:7].nunique(),
                         expires_before_month_end=z.expires_before_month_end.eq(True).mean(),
                         reverted_before_month_end=z.reverted_to_preflip_before_month_end.eq(True).mean(),
                         weekly_seen=z.seen_at_week_close_timestamp.ne('').mean(),
                         weekly_seen_before_month_end=z.seen_at_week_close_strictly_before_month_end.eq(True).mean(),
                         median_observation_days_to_month_end=z.planned_sessions_to_month_end.median(),
                         median_wait_for_still_active_state=z.loc[z.seen_at_month_end.eq(True),'planned_sessions_to_month_end'].median(),
                         long_spells_each_window=dict(z[z.session_length.gt(21)].groupby('period').size()),
                         horizons=each)
    clock_effect={}
    for k in KEYS:
        x=layers[~layers.month_end][f'isolated_{k}'].abs()
        flow=x.groupby(q.date).sum()
        clock_effect[k]=dict(avg_isolate_day_L1=float(flow.mean()),days_isolated_L1_over_2pp=int(flow.ge(.02).sum()),
                             months_isolated_L1_over_2pp=int(flow[flow.ge(.02)].index.str[:7].nunique()))
    y=conflicts.iloc[0]
    allz=main[main.event.eq('all')].iloc[0]
    summary=dict(version=VERSION,stage='TIME-0',baseline=BASELINE,decision='NO_MAIN_CANDIDATE',
      main_candidate=None,next_task=None,time1_execution_authorized=False,
      history=[s.old.START,s.old.END],baseline_daily=4654,monthly_targets=223,clock_snapshot_dates=len(cal),pure_week_observations=int(cal.weekly_observation.sum()),
      active_dates=len(q)//len(ASSETS),prior_sources=18,independent_state_persistence=channel,
      asset_deviation=metrics_assets,local_weight_effects=clock_effect,
      clock_conflict=dict(non_month_end_dates=int(y.dates),dates_with_opposing_effects=int(y.dates_with_opposition),
                          target_only_cancelled_ratio=float(y.fraction_cancelled),month_ends_with_opposition=int(monthly.groupby('date').opposed.any().sum()),
                          month_end_observations=int(monthly.date.nunique())),
      official_execution=dict(total=count('all'),month_end=count('月末'),intramonth_dbc=count('DBC状态翻转'),
                         gross_turnover_annual=float(allz.actual_turnover_annual),cost=float(allz.accrued_cost_usd),
                         next_open_only=True,same_close_netted_already=True),
      new_candidate_backtests=False,new_external_market_data=False,production_changed=False)
    js(out/'diagnostic_summary.json',summary)
    print('TIME-0 complete, no candidate returns simulated.',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=OUT)
    run(p.parse_args().out)
