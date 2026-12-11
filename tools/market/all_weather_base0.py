"""AW-NG-BASE@1.0.0 BASE-0. Replays frozen baseline only and decomposes its structure."""
import argparse
from dataclasses import asdict
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market.all_weather_stage1r import capture, csv, ev, js, s, sha, years
from tools.market.all_weather_v21 import engine, metrics, pipe_a
from tools.market.all_weather_v30.core import erc

VERSION = 'AW-NG-BASE@1.0.0'
PIN = 'e56aee0e01f7821ebf1567b5612b653063c6a7a7'
ARCHIVE = 'f4628230e6bda2be2085d40ee468b433b18320ea'
FROZEN = 'ERC100-M4375@1.2.0'
SYMBOLS = s.old.ASSETS
RP = s.archive.frozen
STAGES = ('B_erc','C_caps','D_momentum','E_gold','F_rv10','G_final','H_held')
WINDOWS = (21,63,126)
ORIGINAL = f'https://github.com/chengquansen-comments/Quant/blob/{PIN}/reports/research/all-weather-next-generation'
PLANNING = '研究 · 全天候增强基金'


def frozen_protocol(out):
    js(out/'protocol.json',dict(research=VERSION,stage='BASE-0',frozen=FROZEN,archive=ARCHIVE,
        evidence=PIN,window=[s.old.START,s.old.END],initial_capital=engine.CAPITAL,
        freeze=asdict(s.old.PARAMS),risk_budget=dict(zip(SYMBOLS[:-1],RP.BUDGET,strict=True)),
        capital_caps=dict(zip(RP.GROUPS,RP.CAPS,strict=True)),costs_bps=s.FEES,assets=SYMBOLS,
        timings='month-end close; next XNYS regular open; observed adjusted total-return prices',
        future_labels_sessions=WINDOWS,main_drawdown=.15,coverage_sensitivity=[.10,.20],peak_lookback=252,
        event_grouping='No repeat until signal trigger peak recovers. Related macro clusters when previous completion and next trigger are <=126 trading sessions apart. Left/right censored excluded from complete tests.',
        recovery_weight='return to the last strictly pre-trigger ERC stock target, assessed at month-end; record before/after the stock trough and before event recovery',
        exploratory_correlations='monthly Pearson and rank, same-date and lagged descriptive evidence, no iid inference',
        counterfactuals='only same-date valid D R D matrices built from prior/current equity volatility, other volatilities, and correlation. All six permutations or Shapley average; fixed previous risk budget equals current. A five-leg equipartition is a diagnostic contrast; chronological risk budgets are identical. The capital reference is the frozen classic allocation.',
        attribution='ordered holdings accounting on observed equity return and dollar PnL, at the window followed by exact compounded reconciliation. No new strategy NAV.',
        forward_event_minimum=8,minimum_years=3,history='already seen',
        next_stage_execution_authorized=False,candidate_return_backtests=False))


def reproduce(out):
    m, base, guard, prior, arch = s.frozen()
    files = s.OUT/'all_daily_nav.csv.gz', s.FROZEN/'normalized_total_return_panel.csv.gz'
    archived_manifest = json.loads((s.ROOT/'stage1-recovery/frozen_input_receipt.json').read_text('utf-8'))
    if sha(files[1]) != prior['data_sha256']:
        raise ValueError('Frozen panel SHA256 changed')
    panel_relative=files[0].relative_to(s.ROOT.parents[2]).as_posix()
    assert sha(files[0]) == archived_manifest['files'][panel_relative]['sha256']
    prices = pd.read_csv(files[0])
    results = []
    compare = pd.read_csv(s.OUT/'comparison.csv').query("case == 'S0' and delay == 0 and window == '全期'")
    for bps in s.FEES:
        f = engine.replay(m,base,bps)
        np.testing.assert_allclose(f.nav,prices[f'S0_{bps}_0'],atol=2e-7,rtol=0.)
        assert f.date.equals(prices.date)
        spy = pd.DataFrame(dict(date=prices.date,nav=prices[f'SPY_{bps}_0']))
        row = dict(bps=bps,**metrics.risk_metrics(metrics.returns(f),m.cash_returns[m.start:],years(f.date)),
                   turnover=f.turnover.sum()/years(f.date),cost=f.cost.sum(),**capture(f,spy))
        ref = compare[compare.bps.eq(bps)].iloc[0]
        for key in ('cagr','max_drawdown','volatility','sharpe','calmar'):
            np.testing.assert_allclose(row[key],ref[key],atol=1e-10,rtol=0.)
        archived_ledger=pd.DataFrame(dict(date=prices.date,nav=prices[f'S0_{bps}_0']))
        exact=capture(archived_ledger,spy)
        for key in ('up_capture','down_capture'):
            np.testing.assert_allclose(row[key],exact[key],atol=1e-10,rtol=0.)
            row['archived_table_'+key]=float(ref[key])
            row['archived_table_gap_'+key]=row[key]-float(ref[key])
        results.append(row)
    s.prefix_tests(m,base,guard,arch)
    main = results[1]
    for key,val in dict(cagr=.074406338,max_drawdown=.157747603,volatility=.081912858,
                        sharpe=.7591165,calmar=.4716797,up_capture=.381590181123,down_capture=.2022907779281).items():
        np.testing.assert_allclose(main[key],val,atol=6e-8,rtol=0.)
    assert len(m.month_ends)==223 and len(arch)==4654
    js(out/'baseline_reproduction.json',dict(status='PASSED',strategy=FROZEN,evidence_commit=PIN,
        sessions=len(arch),monthly_targets=len(m.month_ends),cost_results=results,prefix_test=True,
        data_sha256=sha(files[1]),stage1_nav_sha256=sha(files[0]),
        previous_evidence_files=len(archived_manifest['files']),
        final_executable_month_end_target='2026-10-30',cutoff_month_end_target='2026-11-30'))
    return m,base,guard,arch,prices


def local_sensitivity(cov_old,cov,ref):
    def parts(v):
        vol = np.sqrt(np.diag(v))
        return vol,v/np.outer(vol,vol)
    old,r0 = parts(cov_old)
    now,r1 = parts(cov)
    effects = np.zeros((3,5))
    forward = np.zeros_like(effects)
    solved = {}
    for changed in itertools.product((False,True),repeat=3):
        a,b,c = changed
        vol = np.r_[now[0] if a else old[0],now[1:] if b else old[1:]]
        mat = np.outer(vol,vol)*(r1 if c else r0)
        assert np.linalg.eigvalsh(mat)[0]>0.
        solved[changed] = RP.risk_parity(mat)
    for order in itertools.permutations(range(3)):
        chosen=[False]*3
        previous=solved[tuple(chosen)]
        for j in order:
            chosen[j]=True
            target=solved[tuple(chosen)]
            d=target-previous
            effects[j]+=d/6.
            if order==(0,1,2):
                forward[j]=d
            previous=target
    np.testing.assert_allclose(effects.sum(axis=0),ref-solved[(False,False,False)],atol=1e-12)
    return effects,forward,solved[(False,False,False)]


def structures(m,base,guard,ledger):
    p=s.old.PARAMS
    month=list(m.month_ends)
    specs=s.rv.observations(m,126)
    orders=pd.read_csv(s.FROZEN/'orders_fills.csv').set_index('signal_date')
    out_weights,contributions,monthly,sens=[],[],[],[]
    refs=pd.read_csv(s.FROZEN/'frozen_monthly_target_reference.csv').set_index('date')
    market6=np.c_[m.returns,m.cash_returns]
    for index,t in enumerate(month):
        date=m.dates[t]
        weights={}
        cov=pipe_a.estimate(m.returns,t)
        full_cov=pipe_a.diagonal_shrink(np.cov(market6[t-209:t+1],rowvar=False,ddof=1))
        np.testing.assert_allclose(full_cov[:5,:5],cov,atol=1e-14,rtol=1e-9)
        ercw=RP.risk_parity(cov)
        capped=RP.cap_weights(ercw)
        momentum=np.sign(m.log_index[t-21]-m.log_index[t-210])
        w=RP.cap_weights(capped*(1+p.momentum*momentum))
        gold=s.leg.stress.transfer(w,'TLT',{'GLD':1.},p.gold_shift)
        selected=s.rv.candidates(specs[t],'relative_high_vol')
        selected[4]=selected[4] and not guard[t,4]
        rv=s.rv.tilt(gold,selected,p.rv_budget)
        final=rv*np.where(np.arange(5)==4,1.-p.dbc_cut*guard[t,4],1.)
        np.testing.assert_allclose(rv,base.targets[t],atol=1e-12)
        np.testing.assert_allclose(s.old.cash_weight(final),refs.loc[date,list(SYMBOLS)].to_numpy(dtype=float),atol=1e-11)
        trade = orders.loc[date] if date in orders.index else None
        j=t+1-m.start
        count = len(ledger)
        if trade is not None:
            assert trade.execution_date==m.dates[t+1]
            np.testing.assert_allclose(s.old.cash_weight(final),trade[['target_'+x for x in SYMBOLS]].to_numpy(dtype=float),atol=1e-11)
        held=np.full(6,np.nan)
        holdopen=held.copy()
        if j<count and trade is not None:
            row=ledger.iloc[j]
            held=np.r_[row[['w_'+x for x in SYMBOLS[:-1]]].to_numpy(dtype=float),row.cash/row.nav]
            invested=held[:-1]*row.nav/m.closes[t+1]*m.opens[t+1]
            cash_at_open=row.cash*m.bill_open[t+1]/m.bill_close[t+1]
            holdopen=np.r_[invested,cash_at_open]/(invested.sum()+cash_at_open)
            np.testing.assert_allclose(held.sum(),1.,atol=1e-12)
        elif date!=s.old.END:
            raise ValueError(f'Unexpected missing execution: {date}')
        previous=np.r_[RP.BUDGET,0.]
        active_cov=full_cov
        for stage,x in zip(STAGES,(ercw,capped,w,gold,rv,final,held),strict=True):
            if len(x)==5:
                x=s.old.cash_weight(x)
            weights[stage]=x
            marginal=active_cov@x
            var=float(x@marginal)
            risk=x*marginal/var
            sig=np.sqrt(var*252.)
            for k,name in enumerate(SYMBOLS):
                out_weights.append(dict(date=date,stage=stage,asset=name,weight=x[k],
                    previous_weight=previous[k] if stage!='B_erc' else np.nan,
                    weight_change=x[k]-previous[k] if stage!='B_erc' else np.nan,
                    execution_date=trade.execution_date if trade is not None else '',
                    open_executed_weight=holdopen[k] if stage=='H_held' else np.nan,
                    filled_shares_delta=trade['filled_delta_shares_'+name] if stage=='H_held' and name!='BIL' and trade is not None else np.nan))
                contributions.append(dict(date=date,stage=stage,asset=name,
                          budget=RP.BUDGET[k] if k<5 else 0.,capital_weight=x[k],
                          variance_share=risk[k],variance_share_gap=risk[k]-(RP.BUDGET[k] if k<5 else 0.),
                          contribution_to_annual_volatility=risk[k]*sig,portfolio_vol=sig))
            previous=x
        for sym,b in zip(SYMBOLS,np.r_[RP.BUDGET,0.],strict=True):
            out_weights.append(dict(date=date,stage='A_budget',asset=sym,risk_budget=b))
        row=dict(date=date,t=t,bench_early_state='KNOWN',dbc_protected=bool(guard[t,4]),
                momentum_SPY=momentum[0],rv10_receives_SPY=bool(selected[0]),
                **{f'{k}_SPY':q[0] for k,q in weights.items()})
        for h in (21,63,210):
            row[f'SPY_return_{h}']=m.closes[t,0]/m.closes[t-h,0]-1.
            row[f'SPY_volatility_{h}']=m.returns[t-h+1:t+1,0].std(ddof=1)*np.sqrt(252.)
        for k,sym in enumerate(SYMBOLS[1:-1],start=1):
            row['SPY_corr_'+sym]=cov[0,k]/np.sqrt(cov[0,0]*cov[k,k])
        for k,pair in enumerate(SYMBOLS[:-1]):
            for i,asset in enumerate(SYMBOLS[:-1]):
                if i>=k:
                    row[f'cov_{pair}_{asset}']=cov[k,i]
        for h in WINDOWS:
            end=t+h
            complete=end<len(m.dates)
            row[f'future_{h}_label']=m.dates[end] if complete else 'RIGHT_CENSORED'
            row[f'future_SPY_{h}']=m.closes[end,0]/m.closes[t,0]-1. if complete else np.nan
            before=ledger.nav.iloc[j-1] if j else engine.CAPITAL
            row[f'future_portfolio_{h}']=ledger.nav.iloc[j+h-1]/before-1. if complete else np.nan
        neutral=erc(cov,np.full(5,.2))
        rc_budget_alt=RP.risk_fraction(neutral,cov)
        for k,sym in enumerate(SYMBOLS[:-1]):
            sa=dict(date=date,asset=sym,current_budget=RP.BUDGET[k],prior_budget=RP.BUDGET[k],
                    equal_five_asset_budget=.20,current_erc=ercw[k],current_caps=capped[k],
                    budget_neutral_erc=neutral[k],frozen_budget_minus_equal_5=ercw[k]-neutral[k],
                    neutral_risk_contribution=rc_budget_alt[k],cap_effect=capped[k]-ercw[k])
            if index:
                adj,seq,prev=local_sensitivity(prev_cov,cov,ercw) if k==0 else (adj,seq,prev)
                cap_delta=(capped[k]-ercw[k])-(RP.cap_weights(prev)[k]-prev[k])
                sa.update(erc_delta=ercw[k]-prev[k],spy_vol_effect=adj[0,k],other_vol_effect=adj[1,k],
                          correlation_effect=adj[2,k],ordered_spy_vol=seq[0,k],ordered_other_vol=seq[1,k],
                          ordered_correlation=seq[2,k],interaction_l1=float(np.abs(adj[:,k]-seq[:,k]).sum()),
                          cap_change_effect=cap_delta,cap_delta_total=ercw[k]-prev[k]+cap_delta,
                          replay_cov_previous=prev[k],budget_temporal_effect=0.)
            sens.append(sa)
        monthly.append(row)
        prev_cov=cov
    a,b,c,d=map(pd.DataFrame,(out_weights,contributions,monthly,sens))
    for col in ('B_erc','G_final','H_held'):
        c[col+'_SPY_dev_full_mean']=c[col+'_SPY']-c[col+'_SPY'].mean()
    return a,b,c,d


def crises(m, monthly, ledger):
    paid = metrics.returns(ledger)
    x = m.closes[:,0]
    past_peak = pd.Series(x).rolling(252,min_periods=252).max().to_numpy()
    dd = 1.-x/past_peak
    entries,paths,summary=[],[],[]
    for q in (.10,.15,.20):
        active = None
        previous_end = -200
        cluster=0
        eligibility = dd>=q
        raw = np.flatnonzero(eligibility & ~np.r_[False,eligibility[:-1]])
        for t in range(m.start,len(x)+1):
            ending=t==len(x)
            if active is None:
                if ending or not eligibility[t]:
                    continue
                peak=t-251+int(np.argmax(x[t-251:t+1]))
                left=bool(t==m.start and eligibility[t-1])
                if t-previous_end>126:
                    cluster+=1
                active=(t,peak,left)
                continue
            start,peak,left=active
            if not ending and x[t]<x[peak]:
                continue
            end=t-int(ending)
            trough=start+int(np.argmin(x[start:end+1]))
            pre=monthly[monthly.t.lt(start)].iloc[-1]
            inside=monthly[monthly.t.between(start,end)].copy()
            month=inside[inside.B_erc_SPY.notna()]
            low=month.loc[month.B_erc_SPY.idxmin()] if len(month) else None
            cuts=month[month.B_erc_SPY.lt(pre.B_erc_SPY)]
            after=month[month.t.ge(trough)]
            recovered=after[after.B_erc_SPY.ge(pre.B_erc_SPY)]
            did=bool(len(recovered))
            lag=int(recovered.t.iloc[0]-trough) if did else np.nan
            strike=after[after.G_final_SPY.ge(pre.G_final_SPY)]
            recovery_after = month[month.t.eq(end)] if end in monthly.t.values else monthly[monthly.t.le(end)].tail(1)
            start_pos=max(m.start,start)-m.start
            trough_pos=trough-m.start
            end_pos=end-m.start
            win=ledger.iloc[start_pos:end_pos+1]
            rebound=ledger.iloc[trough_pos+1:end_pos+1]
            this=dict(threshold=q,event=f'{q:.0%}-{start}',cluster=cluster,trigger=m.dates[start],peak=m.dates[peak],
                      trough=m.dates[trough],recovered='' if ending else m.dates[end],end=m.dates[end],
                      left_censored=left,right_censored=ending,complete=not left and not ending,
                      peak_before_frozen_window=peak<m.start,trigger_idx=start,trough_idx=trough,end_idx=end,
                      raw_threshold_entries=int(((raw>=start)&(raw<=end)).sum())+int(left),
                      max_trough_dd=1.-x[trough]/x[peak],crisis_sessions=trough-start,recovery_sessions=end-trough,
                      pretrigger_month=pre.date,pretrigger_erc_weight=float(pre.B_erc_SPY),
                      pretrigger_final_weight=float(pre.G_final_SPY),
                      first_erc_cut='' if cuts.empty else cuts.date.iloc[0],
                      min_erc_date='' if low is None else low.date,min_erc_weight=np.nan if low is None else low.B_erc_SPY,
                      restored_erc_date=recovered.date.iloc[0] if did else '',
                      restored_erc_lag_sessions=lag,erc_still_underweight_at_completion=not did,
                      restored_final_date=strike.date.iloc[0] if len(strike) else '',
                      target_at_recovery=float(recovery_after.B_erc_SPY.iloc[-1]),
                      actual_spy_crisis=win.iloc[:trough_pos-start_pos+1].w_SPY.mean(),
                      actual_spy_recovery=rebound.w_SPY.mean(),
                      actual_spy_whole=win.w_SPY.mean(),
                      portfolio_trigger_to_trough=np.expm1(np.log1p(paid[start_pos:trough_pos+1]).sum()),
                      portfolio_recovery=np.expm1(np.log1p(paid[trough_pos+1:end_pos+1]).sum()),
                      spy_trigger_to_trough=x[trough]/x[start-1]-1.,spy_recovery=x[end]/x[trough]-1.)
            day_before=ledger.nav.iloc[trough_pos]
            for a in SYMBOLS:
                key='pnl_'+a if a!='BIL' else 'reserve_pnl'
                this['recovery_contribution_'+a]=rebound[key].sum()/day_before
            this['recovery_contribution_fees']=-rebound.cost.sum()/day_before
            assert abs(sum(this[k] for k in this if k.startswith('recovery_contribution_'))-this['portfolio_recovery'])<1e-11
            entries.append(this)
            if q==.15:
                for row in inside.itertuples():
                    paths.append(dict(event=this['event'],trigger=this['trigger'],trough=this['trough'],date=row.date,
                        trading_sessions_from_trough=row.t-trough,phase='crisis' if row.t<=trough else 'recovery',
                        pretrigger_erc=pre.B_erc_SPY,erc=row.B_erc_SPY,capped=row.C_caps_SPY,
                        moment=row.D_momentum_SPY,rv10=row.F_rv10_SPY,final=row.G_final_SPY,
                        actual=row.H_held_SPY,spy_vol_210=row.SPY_volatility_210))
            active=None
            previous_end=end
        rows=[v for v in entries if v['threshold']==q]
        full=[v for v in rows if v['complete']]
        summary.append(dict(threshold=q,raw_daily_qualifications=int(eligibility[m.start:].sum()),
                            raw_threshold_entries=int((raw>=m.start).sum())+int(eligibility[m.start-1] and eligibility[m.start]),
                            episodes=len(rows),complete=len(full),left=int(sum(v['left_censored'] for v in rows)),
                            right=int(sum(v['right_censored'] for v in rows)),
                            disjoint_complete_years=len({v['trigger'][:4] for v in full}),
                            complete_macro_clusters=len({v['cluster'] for v in full}),
                            repeated_touches_during_active=sum(max(0,v['raw_threshold_entries']-1) for v in rows),
                            qualifying_days_within_events=sum(v['end_idx']-v['trigger_idx']+1 for v in rows)))
    events=pd.DataFrame(entries)
    for _, group in events.groupby('threshold'):
        for j,row in enumerate(group.itertuples()):
            cutoff=group.trigger_idx.iloc[j+1]-1 if j+1<len(group) else len(m.dates)-1
            visible_months=monthly[monthly.t.between(row.trough_idx,cutoff)]
            restored=visible_months[visible_months.B_erc_SPY.ge(row.pretrigger_erc_weight)]
            events.loc[row.Index,'erc_recovery_followup_cutoff']=m.dates[cutoff]
            events.loc[row.Index,'erc_recovery_followup_date']=restored.date.iloc[0] if len(restored) else ''
            events.loc[row.Index,'erc_recovery_followup_lag']=restored.t.iloc[0]-row.trough_idx if len(restored) else np.nan
    return events,pd.DataFrame(paths),pd.DataFrame(summary)


def opportunity(m, f, monthly, ec, prices):
    spy_nav=prices.SPY_10_0.to_numpy()
    b=spy_nav/np.r_[engine.CAPITAL,spy_nav[:-1]]-1.
    rr=metrics.returns(f)
    before=np.r_[engine.CAPITAL,f.nav.to_numpy()[:-1]]
    early=f.t.to_numpy()
    raw_spy=m.returns[early,0]
    a=np.searchsorted(monthly.t.to_numpy(), early,side='left')-1
    slate=monthly.iloc[a].reset_index(drop=True)
    assert not (a<0).any()
    ref=np.full(len(f),RP.LEGACY[0])
    erc_w,cap,mom,gd,rv,final=[slate[k+'_SPY'].to_numpy() for k in STAGES[:-1]]
    # Every sleeve is a contribution to SPY minus the observed portfolio return.
    columns={
        'strategic_stock_underweight':(1.-ref)*raw_spy,
        'risk_parity_vs_classic':(ref-erc_w)*raw_spy,
        'capital_caps':(erc_w-cap)*raw_spy,
        'base_momentum':(cap-mom)*raw_spy,
        'fixed_gold_shift':(mom-gd)*raw_spy,
        'rv10':(gd-rv)*raw_spy,
        'dbc_protection_target':(rv-final)*raw_spy,
        'drift_and_execution':final*raw_spy-f.pnl_SPY.to_numpy()/before,
        'benchmark_opening_bridge':b-raw_spy,
        'fees':f.cost.to_numpy()/before,
    }
    for asset in SYMBOLS[1:]:
        pnl=f.reserve_pnl if asset=='BIL' else f['pnl_'+asset]
        columns['other_'+asset]=-pnl.to_numpy()/before
    z=pd.DataFrame(columns)
    np.testing.assert_allclose(z.sum(axis=1),b-rr,atol=1e-12,rtol=0.)
    dates=f.date.to_numpy()
    picks=pd.read_csv(s.FROZEN/'opportunity.csv')
    registered=[(f'Stage0_TOP{i+1}',p.start,p.end,'strongest observed 126-session gaps')
                for i,p in enumerate(picks.itertuples())]
    for e in ec.query("threshold == .15").itertuples():
        if e.end_idx>e.trough_idx:
            registered.append((e.event,m.dates[e.trough_idx+1],e.end,'crisis recovery'))
        registered.append((e.event+'-down',e.trigger,e.trough,'crisis drawdown'))
    for window,(start,end) in s.W.items():
        registered.append((window,start,end,'pre-existing stress and sample segment'))
    rows=[]
    for label,start,end,scope in registered:
        lo,hi=np.searchsorted(dates,[start,end],side='left')
        hi+=int(hi<len(dates) and dates[hi]==end)
        if hi<=lo:
            continue
        a,p=b[lo:hi],rr[lo:hi]
        g=float(np.expm1(np.log1p(a).sum())-np.expm1(np.log1p(p).sum()))
        basket=z.iloc[lo:hi]
        arithmetic=basket.sum()
        leverage=np.r_[1.,np.cumprod(1+p[:-1])]*np.r_[np.cumprod((1+a[:0:-1]))[::-1],1.]
        compound=basket.mul(leverage,axis=0).sum()
        np.testing.assert_allclose(compound.sum(),g,atol=1e-11,rtol=0.)
        observed=f.iloc[lo:hi]
        pts=slate.iloc[lo:hi]
        rows.append(dict(window=label,scope=scope,start=dates[lo],end=dates[hi-1],sessions=hi-lo,
                         spy_return=np.expm1(np.log1p(a).sum()),portfolio_return=np.expm1(np.log1p(p).sum()),
                         spy_minus_portfolio=g,actual_spy=observed.w_SPY.mean(),classic_spy=RP.LEGACY[0],
                         **{'mean_'+k:pts[k+'_SPY'].mean() for k in STAGES[:-1]},
                         **dict(arithmetic),compounding_cross_term=g-arithmetic.sum(),
                         **{'linked_'+k:v for k,v in compound.items()},
                         exact_residual=g-compound.sum()))
    result=pd.DataFrame(rows)
    top=result[result.window.eq('Stage0_TOP1')].iloc[0]
    np.testing.assert_allclose(top.actual_spy,picks.average_stock.iloc[0],atol=1e-12,rtol=0.)
    return result


def associative(monthly):
    y=monthly.copy()
    y['prev_erc']=y.B_erc_SPY.shift(1)
    y['delta_erc']=y.B_erc_SPY-y.prev_erc
    y['delta_vol']=y.SPY_volatility_210.diff()
    y['momentum_change']=y.D_momentum_SPY-y.C_caps_SPY
    y['rv10_change']=y.F_rv10_SPY-y.E_gold_SPY
    rows=[]
    for n in (21,63,210):
        z=y.dropna(subset=['delta_erc'])
        rows += [dict(window=n,condition='whole sample',n=len(z),
                      delta_erc_vol_change_pearson=z.delta_erc.corr(z.delta_vol),
                      level_erc_equity_vol_pearson=z.B_erc_SPY.corr(z[f'SPY_volatility_{n}']),
                      level_erc_equity_vol_spearman=z.B_erc_SPY.rank().corr(z[f'SPY_volatility_{n}'].rank()))]
        for key,choose in [('SPY trailing negative',z[f'SPY_return_{n}'].lt(0)),
                           ('SPY trailing nonnegative',z[f'SPY_return_{n}'].ge(0)),
                           ('negative and equity vol up',z[f'SPY_return_{n}'].lt(0)&z.delta_vol.gt(0)),
                           ('negative and equity vol up; next 63d SPY nonpositive',z[f'SPY_return_{n}'].lt(0)&z.delta_vol.gt(0)&z.future_SPY_63.le(0))]:
            a=z[choose]
            rows.append(dict(window=n,condition=key,n=len(a),erc_weight_reduced=int(a.delta_erc.lt(0).sum()),
                             erc_reduced_fraction=a.delta_erc.lt(0).mean(),mean_erc_delta=a.delta_erc.mean(),
                             mean_momentum_adjustment=a.momentum_change.mean(),mean_rv10_adjustment=a.rv10_change.mean(),
                             mean_future_spy_63=a.future_SPY_63.mean()))
    return pd.DataFrame(rows)


def archived_baselines(prices, blend_source):
    fields=['cagr','max_drawdown','volatility','daily_es95','sharpe','calmar','up_capture','down_capture',
            'archived_up_capture','archived_down_capture','total_cost','turnover',*['avg_'+a for a in SYMBOLS]]
    names={'SPY':'SPY 买入持有','60-40':'60/40 股债','B0':'经典固定全天候','ERC':'基础风险平价',
           'B3':'原 50% 经典锚＋基础动量 B3','S0':'全动态增强基线','SPY10':'固定叠加 10% SPY',
           'FIX-IEF5':'固定将 TLT 转至 IEF 5pp','FIX-BIL5':'固定减风险腿 5%，转 BIL',
           'S-CASH':'按 R2 平均 BIL 匹配的固定现金'}
    prior=pd.read_csv(s.OUT/'comparison.csv')
    prior=prior.query("delay == 0 and window == '全期' and case in @names").copy()
    assert prior.start.eq(s.old.START).all() and prior.end.eq(s.old.END).all()
    for index,row in prior.iterrows():
        measured=capture(pd.DataFrame(dict(date=prices.date,nav=prices[f'{row.case}_{row.bps}_0'])),
                         pd.DataFrame(dict(date=prices.date,nav=prices[f'SPY_{row.bps}_0'])))
        for k in ('up_capture','down_capture'):
            prior.at[index,'archived_'+k]=row[k]
            prior.at[index,k]=measured[k]
    prior['name']=prior.case.map(names)
    prior['source']=ORIGINAL+'/stage1/comparison.csv'
    prior['comparable']='identical frozen Stage 1 reporting cohort'
    extra=pd.read_csv(blend_source).query("window == 'full'").copy()
    assert set(extra.case)=={'P0-RV10','P0-RV10-ERC100'}
    extra['start'],extra['end']=s.old.START,s.old.END
    extra['name']=np.where(extra.case.eq('P0-RV10'),'50/50 固定锚＋原增强','全动态＋原 25% 动量')
    extra['turnover']=extra.annual_turnover
    extra['source']='reference/frozen_50_50_comparison.csv'
    extra['comparable']='same historical dates and nominal cost, historical archive. Capture unavailable. See frozen 50/50 protocol.'
    cols=['case','version','name','start','end','bps','source','comparable',*fields]
    result=pd.concat([prior.reindex(columns=cols),extra.reindex(columns=cols)],ignore_index=True)
    assert prior.groupby('bps').case.nunique().eq(len(names)).all()
    return result


def prior_inventory(root):
    local=root/'data/local/market_research/classic_all_weather'
    data=[
        ('risk-parity-v2_0_0_20161201_20261130','report.md','v2.0.0 / B3','动态比例、尺度与反转','63/126/210 日，50/100% 风险平价，25% 动量及三级反转','2016-12-01..2026-11-30','B0、B3、纯动态','50% 经典锚与 210 日 B3 被保留。反转无稳定增益。','全动态和反转缺跨段支持。','当前冻结账本可做来源拆解，不能重扫锚与窗口。'),
        ('risk-parity-v2_1_0','report.md','v2.1.0 / A06 A09 A14','风险估计和再平衡','滚动样本、EWMA、Ledoit–Wolf、长短尺度、经典锚和 3pp 无交易区间','2016-12-01..2026-11-30','B3、等风险、静态等暴露','更好的风险预测未稳定转化为更好的持仓收益。','时段反转、区间跨零。','只研究风险预算和协方差的局部解释。'),
        ('risk-parity-v3_0_0','equity_budget.md','v3.0.0 / E1–E7','非均等风险预算与收益风险排序','股票预算 25/40/55/70%，趋势及收益风险排名','2016-12-01..2026-11-30','B3、匹配平均股票敞口','较高股票预算提高收益和上行捕获，也提高下行捕获。','无法从收益差分离更多股票风险。','未来必须先固定实际股票敞口对照。'),
        ('risk-parity-v3_0_0','duration.md','v3.0.0 / D','债券久期与等久期对照','固定转持 IEF 与价格/利率规则，后验等久期对照','2016-12-01..2026-11-30','B3、同久期静态','既有固定久期研究已覆盖，动态研究未获得升级。','事件不足且时间依赖。','本轮只读取固定 IEF 对照。'),
        ('risk-parity-v4_0_0','report.md','v4.0.0','无预测底仓与动量反转','固定/动态配置、稳健场景、有限组合消融','2016-12-01..2026-11-30，另有早期样本','B3、Y-DJE、无增强和同风险','联立候选未替换 B3。','反转和再平衡归因重叠，场景证据依赖已见样本。','危机机制需要事件级核对。'),
        ('risk-parity-v5_0_0','conclusions.md','v5.0.0 / RSO10 RSO12','SPY 竞争基准、收益风险前沿','184 个候选及同波动 SPY＋BIL、Sortino 优化、固定股金','2008-06-02..2026-11-30','SPY、同风险股现、B3','RSO10 局部优势区间跨零，接近 SPY 收益需要更大风险。','收益改善易来自股票及黄金敞口，全部为已见历史。','本期不重复前沿优化。'),
        ('p0_rv10_blend_v1_0_0','report.md','P0-RV10@1.0.0','去 50% 经典锚消融','210 日、25% 对角收缩和动量，锚 50% vs 0%','2008-06-02..2026-11-30','同参数锚/无锚，5/10/20bp','早段和疫情全年有锚更强。全动态全期回撤较低。','全期等波动区间包含零；资产真实敞口同时改变。','禁止把同一个固定资本锚改名重做。'),
        ('p0_rv10_dynamic_tuning_v1_1_0','report.md','v1.1.0','单参数调整','协方差 126/252 邻域、收缩等 14 组','2008-06-02..2026-11-30','全动态冻结、P0-RV10','没有候选通过联合准入。','成本、留区段与风险取舍。','停止窗口和阈值搜索。'),
        ('p0_rv10_dynamic_neighbours_v1_2_0','report.md','v1.2.0 / ERC100-M4375','动量与 DBC 邻域','43.75% 基础倾斜，20/120 DBC，固定金债及 RV10','2008-06-02..2026-11-30','全动态 25% 原版','冻结 M4375 作复现锚。','分段历史权重优势不可视为独立通过。','确认冻结参数与路径。'),
        ('technical_tuning_v1_1_0','report.md','v1.1.0 / MACD Z-score RSI','择时和反转','47 组邻域；现有动量、技术反转','2008-06-02..2026-11-30','B3、P0 系列','未证明双成本稳健增量。','不升级指标搜索。','只使用现有战术模块的会计贡献。'),
        ('relative_strength_v1_0_0','report.md','RV10@1.0.0','接收资产与高波动门槛','126 日 BIL 超额排名、63 日波动前二、10pp 上限','2008-06-02..2026-11-30','P0、同敞口静态对照','资格与波动过滤影响真实资产配置。','与趋势、资本上限和 DBC 过滤交互。','逐月列 RV10 失配方向，保留原规则。'),
        ('leg_protection_v1_0_0','report.md','v1.0.0 / DBC MA','单腿保护','MA、MACD、Z-score、RSI。DBC 20/120 均线减半','2008-06-02..2026-11-30','未保护、固定资产转移','冻结 DBC 保护成为底仓已有机制。','保护与回升存在风险收益取舍。','只有原目标和实仓账本。'),
    ]
    rows=[]
    for dir,file,version,question,parameters,sample,benchmark,conclusion,failed,independent in data:
        path=local/dir/file
        if path.is_file():
            content=path.read_text(encoding='utf-8')
            if not content:
                raise ValueError(path)
        rows.append(dict(version=version,question=question,candidate=question,parameters=parameters,sample=sample,
                         benchmark=benchmark,conclusion=conclusion,limitation=failed,
                         remaining_hypothesis=independent,source=path.relative_to(root).as_posix(),
                         source_sha256=sha(path) if path.is_file() else '',
                         presence='local archive' if path.is_file() else 'no local report; upstream history registry'))
    nodes=[
        ('Stage 0','stage0/protocol.json','强基准、原机制消融，SPY 10% 静态叠加','窗口为已见，收益差须以现金、暴露和复利归因拆开'),
        ('Stage 1','stage1/stage1_index.md','固定 IEF、BIL、动态保护和金债转移的同窗反证','固定对照保留，R1/R2 拒绝'),
        ('Stage 1M','macro-risk/macro_candidate_verdicts.md','宏观模型首发可见性、固定门槛','证据不足，前瞻冻结'),
        ('Stage 1R','stage1-recovery/stage1r_index.md','恢复规则 3 个候选及利率先验预测','恢复和久期未过门槛，研究链关闭')]
    for version,source,question,failed in nodes:
        file=s.ROOT/source
        rows.append(dict(version=version,question=question,candidate=question,parameters='frozen protocol',
                         sample=s.old.START+'..'+s.old.END,benchmark='ERC100-M4375@1.2.0',
                         conclusion=failed,limitation='已见历史研究',remaining_hypothesis='底仓独立结构诊断',
                         source=ORIGINAL+'/'+source,source_sha256=sha(file),presence='pinned GitHub archive'))
    return pd.DataFrame(rows)


def frozen_event_controls(m, prices, event, attribution, comparisons):
    cohort=comparisons[comparisons.source.str.startswith('https://')].case.unique()
    dates=prices.date
    rbill=m.cash_returns[m.start:]
    windows=[(e.event,'recovery',m.dates[e.trough_idx+1],e.end) for e in
             event.query("threshold == .15 and complete").itertuples() if e.trough_idx<e.end_idx]
    windows += [(a.window,'Stage0 opportunity',a.start,a.end) for a in
                attribution[attribution.scope.eq('strongest observed 126-session gaps')].itertuples()]
    rows=[]
    for bps in s.FEES:
        returns={k:metrics.returns(prices[['date']].assign(nav=prices[f'{k}_{bps}_0'])) for k in cohort}
        shadow=returns['S0']
        for k,r in returns.items():
            x,b,match=ev.paired_state(r,shadow,rbill,years(dates))
            for name,scope,start,end in windows:
                keep=dates.between(start,end).to_numpy()
                z,w,zs,ws=[np.expm1(np.log1p(p[keep]).sum()) for p in (r,shadow,x,b)]
                rows.append(dict(window=name,scope=scope,start=start,end=end,bps=bps,case=k,
                                 raw_return=z,raw_base=w,raw_increment=z-w,matched_return=zs,
                                 matched_base=ws,matched_increment=zs-ws,full_sample_matched_vol=match['matched_vol'],
                                 full_sample_case_scale=match['k'],full_sample_base_scale=match['k_ref'],
                                 full_sample_residual_bp=match['residual_bp']))
    return pd.DataFrame(rows)


def diagnosis(out, root, prepare):
    out.mkdir(parents=True,exist_ok=True)
    frozen_protocol(out)
    if prepare:
        return
    js(out/'baseline_reproduction.json',dict(status='BLOCKED',strategy=FROZEN))
    m,base,guard,frame,prices=reproduce(out)
    print('Frozen baseline PASSED: 4654 sessions, 223 monthly targets, 5/10/20bp',flush=True)
    w,rc,month,sens=structures(m,base,guard,frame)
    csv(out/'allocation_pipeline.csv',w.sort_values(['date','stage'],kind='stable'))
    csv(out/'risk_budget_attribution.csv',rc)
    csv(out/'stock_weight_diagnostics.csv',month)
    csv(out/'covariance_sensitivity.csv',sens)
    ec,lag,counts=crises(m,month,frame)
    csv(out/'crisis_recovery_events.csv',ec)
    csv(out/'recovery_weight_lag.csv',lag)
    csv(out/'crisis_coverage.csv',counts)
    attribution=opportunity(m,frame,month,ec,prices)
    csv(out/'opportunity_cost_attribution.csv',attribution)
    assoc=associative(month)
    csv(out/'stock_weight_summary.csv',assoc)
    reference=out/'reference'
    reference.mkdir(exist_ok=True)
    path=root/'data/local/market_research/classic_all_weather/p0_rv10_blend_v1_0_0'
    names=dict(comparison='frozen_50_50_comparison.csv',protocol='frozen_50_50_protocol.json')
    for k,p in names.items():
        if not (reference/p).exists():
            suffix='.csv' if k=='comparison' else '.json'
            (reference/p).write_bytes((path/(k+suffix)).read_bytes())
    controls=archived_baselines(prices,reference/names['comparison'])
    csv(out/'existing_strong_baselines.csv',controls)
    events_control=frozen_event_controls(m,prices,ec,attribution,controls)
    csv(out/'existing_event_baseline_comparison.csv',events_control)
    if not (out/'prior_research_inventory.csv').exists() or (root/'data/local/market_research/classic_all_weather').exists():
        csv(out/'prior_research_inventory.csv',prior_inventory(root))
    only=ec.query('threshold == .15 and complete')
    main=counts[counts.threshold.eq(.15)].iloc[0]
    source=attribution.iloc[0]
    cs=only.merge(attribution[attribution.scope.eq('crisis recovery')],left_on='event',right_on='window')
    underlying=sens[sens.asset.eq('SPY')].dropna(subset=['erc_delta'])
    z=sens[sens.asset.eq('SPY')]
    hist=month[month.SPY_return_63.lt(0)]
    gate=bool(main.complete>=8 and main.disjoint_complete_years>=3 and main.complete_macro_clusters>=8)
    w_mean={k:float(month[k+'_SPY'].mean()) for k in STAGES}
    top_weights={k:float(source['mean_'+k]) for k in STAGES[:-1]}
    top_weights['H_held']=float(source.actual_spy)
    improvements={k:float(cs[k].mean()) for k in ['spy_minus_portfolio','strategic_stock_underweight',
                  'risk_parity_vs_classic','base_momentum','rv10','compounding_cross_term']}
    rebound_not_09_20=cs[~cs.trough.str[:4].isin(['2009','2020'])]
    equity_overlay=events_control.query("bps == 10 and case == 'SPY10' and scope == 'recovery'")
    book=dict(version=VERSION,scope='BASE-0',main_complete=int(main.complete),main_event_years=int(main.disjoint_complete_years),
              macro_clusters=int(main.complete_macro_clusters),main_left=int(main.left),main_right=int(main.right),
              gate=gate,crisis_timing_candidate_authorized=False,
              months=int(len(month)),covariance_change_correlation=float(assoc.iloc[0].delta_erc_vol_change_pearson),
              rolling_vol_weight_correlation=float(assoc.query("condition == 'whole sample' and window == 210").iloc[0].level_erc_equity_vol_pearson),
              after_trailing_63d_down=dict(n=len(hist),decreases=int(hist.B_erc_SPY.diff().lt(0).sum())),
              actual_after_month_open_avg=float(w_mean['H_held']),actual_daily_avg=float(frame.w_SPY.mean()),
              avg_stage_stock=w_mean,avg_budget_equal_5_difference=float(z.frozen_budget_minus_equal_5.mean()),
              avg_absolute_sensitivity={k:float(underlying[k].abs().mean()) for k in ['spy_vol_effect','other_vol_effect','correlation_effect','cap_change_effect']},
              top2009=dict(start=source.start,end=source.end,gap=float(source.spy_minus_portfolio),stage_weights=top_weights,
                  contributions={k:float(source[k]) for k in ['strategic_stock_underweight','risk_parity_vs_classic',
                      'capital_caps','base_momentum','rv10','compounding_cross_term','drift_and_execution']}),
              crisis_recovery_mean=improvements,recoveries_with_erc_not_restored=int(only.erc_still_underweight_at_completion.sum()),
              complete_with_positive_portfolio_gap=int(cs.spy_minus_portfolio.gt(0).sum()),
              complete_with_positive_rp_gap=int(cs.risk_parity_vs_classic.gt(0).sum()),
              positive_gap_excluding_2009_2020=int(rebound_not_09_20.spy_minus_portfolio.gt(0).sum()),
              recoveries_excluding_2009_2020=len(rebound_not_09_20),
              mean_gap_excluding_2009_2020=float(rebound_not_09_20.spy_minus_portfolio.mean()),
              spy10_recovery_raw_wins=int(equity_overlay.raw_increment.gt(0).sum()),
              spy10_recovery_matched_wins=int(equity_overlay.matched_increment.gt(0).sum()),
              spy10_recovery_matched_mean=float(equity_overlay.matched_increment.mean()),
              mean_recovery_cap_erc_diff=float((cs.mean_C_caps-cs.mean_B_erc).mean()),
              effects_scope='descriptive accounting on observed historical path')
    # Month-over-month sign compares consecutive original decisions.
    book['after_trailing_63d_down']['decreases']=int((month.SPY_return_63.lt(0)&month.B_erc_SPY.diff().lt(0)).sum())
    js(out/'diagnostic_summary.json',book)
    print('BASE-0 diagnostics:',json.dumps(book,ensure_ascii=False),flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--out',required=True,type=Path)
    cli.add_argument('--root',type=Path,default=s.ROOT.parents[2])
    cli.add_argument('--prepare',action='store_true')
    args=cli.parse_args()
    diagnosis(args.out,args.root,args.prepare)
