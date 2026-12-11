"""Independent recovery diagnostics for the frozen R2 entry state."""
from dataclasses import replace
import numpy as np
import pandas as pd

from tools.market.all_weather_stage1r import (
    BASELINE, PIN, REC, capture, csv, ev, js, load_audited, md, metrics, s, years,
)
from tools.market.all_weather_v21 import engine

VERSION = 'R2-RECOVERY@1.0.0'
NEW = ('R-RELEASE','R-TREND','R-TIME')
HIST = ('S0','R2-SYNC','S-CASH','S-CASH-WF','S-RISK','FIX-BIL5','S-DD-NATIVE','S-VOL-NATIVE')
MODES = ('regular','A_frozen_shares','B_resized_shares')
WINDOWS = s.W | {'2025调整及恢复':('2025-01-01','2025-12-31')}


def stage(entry, qualifier, n):
    level = stress = calm = 0
    last = -100
    out = []
    for t,(risk,can) in enumerate(zip(entry,qualifier,strict=True)):
        stress = stress+1 if risk==1 else 0
        calm = calm+1 if risk==0 and can==1 and level else 0
        if (level==0 and stress>=2) or (level==1 and stress>=5):
            level += 1
            calm = 0
        elif level and calm>=n and t-last>=5:
            level -= 1
            calm = 0
            last = t
        out.append(level)
    return np.array(out,dtype='int8')


def operational_delay(m, spec, bps):
    """Queue the original target for the second open. At the prior close resize only shares."""
    rate = bps/10000.
    previous = cash = engine.CAPITAL
    shares = weights = np.zeros(len(m.symbols))
    nav = np.empty(len(m.dates)-m.start)
    last = m.start-1
    target = spec.targets[last]
    queue = {}
    frame, orders = [], []
    for i,t in enumerate(range(m.start,len(m.dates))):
        close_idx = t-1
        desired = (spec.policy(engine.Context(m,close_idx,target,weights,nav[:i],last))
                   if spec.policy else spec.targets.get(close_idx))
        if desired is not None:
            engine.verify_target(desired,0.)
            queue[t+1] = (close_idx, desired.copy())
        packet = queue.pop(t,None)
        o,c = m.opens[t],m.closes[t]
        reserve_pnl = cash*(m.bill_open[t]/m.bill_close[t-1]-1.)
        cash += reserve_pnl
        pnl = shares*(o-m.closes[t-1])
        volume = cost = 0.
        signal = ''
        if packet is not None:
            t0,orig = packet
            signal = m.dates[t0]
            quantity = previous*orig/m.closes[close_idx]
            new,cash,volume,cost = engine.fill(shares,cash,quantity,o,rate,rate,False)
            orders.append(dict(case=spec.case,bps=bps,delay=1,signal_date=signal,execution_date=m.dates[t],
                               transaction=bool(volume>1e-8),cost=cost,notional=volume,
                               **dict(zip(['target_'+a for a in s.old.ASSETS],s.old.cash_weight(orig),strict=True)),
                               **dict(zip(['shares_delta_'+a for a in m.symbols],new-shares,strict=True))))
            shares = new
        intraday = cash*(m.bill_close[t]/m.bill_open[t]-1.)
        cash += intraday
        reserve_pnl += intraday
        pnl += shares*(c-o)
        cur = float(cash+shares@c)
        assert cur>0 and cash>=0 and abs(cur-previous-(pnl.sum()+reserve_pnl-cost))<1e-7
        weights = shares*c/cur
        frame.append(dict(date=m.dates[t],t=t,nav=cur,cash=cash,turnover=volume/previous,cost=cost,
                          reserve_pnl=reserve_pnl,signal_date=signal,w_BIL=cash/cur,
                          **dict(zip(['w_'+a for a in m.symbols],weights,strict=True)),
                          **dict(zip(['pnl_'+a for a in m.symbols],pnl,strict=True))))
        nav[i] = previous = cur
        if t in spec.targets:
            target,last = spec.targets[t],t
    return pd.DataFrame(frame),orders


def replay(m, spec, bps, mode='regular', audit=False):
    if mode=='B_resized_shares':
        return operational_delay(m,spec,bps)
    return s.replay(m,spec,bps,delay=int(mode=='A_frozen_shares'),audit=audit)


def effect(a,b,left,right):
    return float(np.expm1(np.log1p(a[left:right]).sum())-np.expm1(np.log1p(b[left:right]).sum()))


def cycle_detail(m, f, b, o, levels, entry, qual, features, name, mode):
    dates = {d:i for i,d in enumerate(m.dates)}
    l = pd.DataFrame(o)
    old_labels = l.assign(case='R2-SYNC',bps=10,delay=0)
    cycles = ev.audit_cycles(f,b,old_labels,levels)
    l = l[l.transaction].copy()
    l['level'] = l.signal_date.map(lambda v: levels[dates[v]])
    l['change'] = l.level.diff().fillna(l.level)
    l = l[l.change.ne(0)]
    l['case'],l['execution_mode'] = name,mode
    f0, b0 = metrics.returns(f),metrics.returns(b)
    diag, attribution = [], []
    for row in cycles.itertuples():
        start = dates[row.start]
        if row.right_censored:
            attribution.append(dict(case=name,execution_mode=mode,start=row.start,
                                    right_censored=True,last_observation=f.date.iloc[-1]))
            continue
        nadir,end = [dates[getattr(row,k)] for k in ('trough','complete')]
        ls = l[l.execution_date.between(row.start,row.complete)]
        protect = ls[ls.change.gt(0)]
        recover = ls[ls.change.lt(0)]
        first_sig = dates[protect.signal_date.iloc[0]]
        qualify = first_sig
        while qualify>0 and entry[qualify-1]==1:
            qualify -= 1
        earliest = next((t for t in range(first_sig+1,end+1) if qual[t]==1 and entry[t]==0),None)
        lag = dict(risk_still_active=0,vol_not_restored=0,weak_legs=0,
                   continuous_confirmation=0,staged_interval=0,execution_delay=0,retrigger=0,unknown=0,trend_wait=0)
        exec_wait = set()
        for r in recover.itertuples():
            exec_wait.update(range(dates[r.signal_date]+1,dates[r.execution_date]+1))
        last_signal = -100
        relax = False
        for t in range(nadir+1,end+1):
            if t in exec_wait:
                cause = 'execution_delay'
                last_signal = t-1 if mode=='regular' else t-2
            elif entry[t]==-1 or qual[t]==-1:
                cause = 'unknown'
            elif entry[t]==1:
                cause = 'retrigger' if relax else 'risk_still_active'
            elif name in ('R2-SYNC','R-BASE') and features.vol.iloc[t]>=1.05:
                cause = 'vol_not_restored'
            elif features.weak.iloc[t]>=3 and name!='R-TIME':
                cause = 'weak_legs'
            elif name=='R-TREND' and qual[t]==0:
                cause = 'trend_wait'
            elif t-last_signal<5:
                cause = 'staged_interval'
            else:
                cause = 'continuous_confirmation'
            relax = relax or entry[t]==0
            lag[cause] += 1
        a,z,v = start-m.start,end-m.start+1,nadir-m.start+1
        excess = f.w_BIL.iloc[a:z].to_numpy() - b.w_BIL.iloc[a:z].to_numpy()
        parts = {}
        for key,r in [('strategy',f0),('baseline',b0)]:
            pre = np.expm1(np.log1p(r[a:v]).sum())
            post = np.expm1(np.log1p(r[v:z]).sum())
            whole = np.expm1(np.log1p(r[a:z]).sum())
            assert abs((1+pre)*(1+post)-1-whole)<1e-12
            parts.update({key+'_pre_net':pre,key+'_post_net':post,key+'_complete_net':whole})
        second = protect[protect.level==2]
        reentry = protect[protect.execution_date.gt(recover.execution_date.iloc[0])]
        j = dates[row.first_recovery]-m.start
        next5 = f0[j:j+5]
        diag.append(dict(case=name,execution_mode=mode,start=row.start,trough=row.trough,complete=row.complete,
                         first_risk_qualifies=m.dates[qualify],first_protection_signal=protect.signal_date.iloc[0],
                         first_protection_execution=row.start,second_protection_signal=second.signal_date.iloc[0] if len(second) else '',
                         second_protection_execution=second.execution_date.iloc[0] if len(second) else '',
                         first_restore_qualification=m.dates[earliest] if earliest is not None else '',
                         first_restore_signal=recover.signal_date.iloc[0],first_restore_execution=row.first_recovery,
                         final_restore_signal=recover.signal_date.iloc[-1],restore_gap_sessions=end-nadir,
                         extra_cash_days=int((excess>0).sum()),excess_bill_weight_days=float(excess.sum()),
                         excess_bill_dollar_days=float((f.cash.iloc[a:z]-b.cash.iloc[a:z]).sum()),fee_delta=row.fee_delta,
                         repeated_reductions=len(reentry),post_restore_five_sessions=len(next5),
                         post_restore_five_session_net=np.expm1(np.log1p(next5).sum()),**lag))
        attribution.append(dict(case=name,execution_mode=mode,**row._asdict(),**parts,
                                paired_log_difference=float((np.log1p(f0[a:z])-np.log1p(b0[a:z])).sum()),
                                extra_turnover=float(f.turnover.iloc[a:z].sum()-b.turnover.iloc[a:z].sum())))
    cycles.insert(0,'case',name)
    cycles.insert(1,'execution_mode',mode)
    return cycles,diag,attribution,l


def oracle(m, base, levels, cycles, f, b):
    f0,b0 = metrics.returns(f),metrics.returns(b)
    scale = np.ones(len(m.dates))
    rows = []
    for c in cycles.loc[~cycles.right_censored].itertuples():
        start,trough,end = (m.dates.index(getattr(c,k)) for k in ('start','trough','complete'))
        cf = levels.copy()
        cf[trough:end] = 0
        z,_ = replay(m,s.overlay(m,base,cf,scale,'ORACLE'),10)
        r = metrics.returns(z)
        a,q = start-m.start,end-m.start+1
        np.testing.assert_allclose(r[:trough-m.start+1],f0[:trough-m.start+1],atol=1e-12,rtol=0.)
        net = effect(r,b0,a,q)
        rows.append(dict(start=c.start,trough=c.trough,original_complete=c.complete,ideal_fill=m.dates[trough+1],
                         original_net_increment=c.net_increment,ideal_net_increment=net,
                         improvement=net-c.net_increment,ideal_minus_original=effect(r,f0,a,q),
                         ideal_fee_delta=z.cost.iloc[a:q].sum()-f.cost.iloc[a:q].sum(),hindsight_only=True))
    return pd.DataFrame(rows)


def matched_controls(m, fixed, f, bps, mode, points, grid):
    aim = f.w_BIL.mean()
    lo,hi = .70,1.
    # Strictly match actual BIL position. Three initial fixed replays plus
    # secant/bisection with actual executable residual. No return objective.
    left = replay(m,fixed(lo,'cash_fit'),bps,mode)[0].w_BIL.mean()
    right = grid[0].w_BIL.mean()
    x = hi
    for _ in range(8):
        x = np.clip(lo + (aim-left)*(hi-lo)/(right-left),lo,hi)
        if x==lo or x==hi:
            break
        value = replay(m,fixed(x,'cash_fit'),bps,mode)[0].w_BIL.mean()
        if abs(value-aim)<1e-7:
            break
        if value>aim:
            lo,left=x,value
        else:
            hi,right=x,value
    target = {}
    for year in sorted(f.date.str[:4].unique()):
        before = f.date.str[:4].lt(year)
        if before.any():
            exposures = np.array([z.w_BIL[before].mean() for z in grid])
            order = np.argsort(exposures)
            target[year] = float(np.interp(f.w_BIL[before].mean(),exposures[order],points[order]))
    wf = s.scale_monthly(m,{t:target.get(m.dates[t][:4],1.) for t in m.month_ends})
    return float(x),wf,target


def annual_rows(m, f, frames, name, bps, mode, references, spy, risk_type='Raw'):
    raw = metrics.returns(f)
    cash = m.cash_returns[m.start:]
    result = []
    for window,(a,b) in WINDOWS.items():
        ok = f.date.between(a,b).to_numpy()
        date = f.date[ok]
        n = years(date)
        r, bil = raw[ok],cash[ok]
        stat = metrics.risk_metrics(r,bil,n)
        cap = capture(f,spy) if window=='全期' else {}
        w = {f'avg_{a}':f.loc[ok,'w_'+a].mean() for a in s.old.ASSETS}
        for ref in references:
            base = frames[ref]
            y = metrics.returns(base)[ok]
            v = metrics.risk_metrics(y,bil,n)
            _,_,eq = ev.paired_state(r,y,bil,n)
            refcap = capture(base,spy) if window=='全期' else {}
            result.append(dict(case=name,reference=ref,bps=bps,mode=mode,window=window,risk_type=risk_type,
                version=VERSION if name.startswith('R-') else s.VERSION,
                start=date.iloc[0],end=date.iloc[-1],sessions=len(r),**stat,**cap,**w,**eq,
                ref_cagr=v['cagr'],raw_cagr_delta=stat['cagr']-v['cagr'],
                dd_improvement=v['max_drawdown']-stat['max_drawdown'],
                es_improvement=1.-stat['daily_es95']/v['daily_es95'],
                up_capture_delta=cap.get('up_capture',np.nan)-refcap.get('up_capture',np.nan),
                turnover=f.loc[ok,'turnover'].sum()/n,cost=f.loc[ok,'cost'].sum(),
                bill_residual=w['avg_BIL']-base.loc[ok,'w_BIL'].mean()))
    return result


def common_risk(m, frames, bps, mode):
    bil = m.cash_returns[m.start:]
    r = {k:metrics.returns(v) for k,v in frames.items()}
    z = min(r,key=lambda k:r[k].std(ddof=1))
    y = years(frames[z].date)
    rows = []
    for name,x in r.items():
        scaled,_,d = ev.paired_state(x,r[z],bil,y)
        rows.append(dict(case=name,bps=bps,mode=mode,reference_min_risk=z,**d,
                         normalized_es95=metrics.risk_metrics(scaled,bil,y)['daily_es95']))
    return rows


def stats(m, f, r, cycle, case, ref, bps):
    z,y,_ = ev.paired_state(metrics.returns(f),metrics.returns(r),m.cash_returns[m.start:],years(f.date))
    uncertainty = [dict(case=case,reference=ref,bps=bps,**ev.boot(z,y,k)) for k in (21,63,126)]
    delta = np.log1p(z)-np.log1p(y)
    byyear = f.date.str[:4]
    groups = {k:byyear.eq(k) for k in sorted(byyear.unique())}
    groups.update({'EVENT '+c.start:f.date.between(c.start,c.complete)
                   for c in cycle.loc[~cycle.right_censored].itertuples()})
    rows = [dict(case=case,reference=ref,bps=bps,removed=k,removed_days=int(mask.sum()),
                 removed_contribution=float(delta[mask].sum()),remaining_log_difference=float(delta[~mask].sum()),
                 remaining_annual_log_difference=float(delta[~mask].mean()*252))
            for k,mask in groups.items()]
    return uncertainty,rows


def anchored(f, b, cycles):
    a,r = metrics.returns(f),metrics.returns(b)
    dates = dict(zip(f.date,range(len(f)),strict=True))
    rows = []
    for c in cycles.loc[~cycles.right_censored].itertuples():
        first,trough,last = (dates[getattr(c,k)] for k in ('start','trough','complete'))
        net = effect(a,r,first,last+1)
        rows.append(dict(start=c.start,trough=c.trough,complete=c.complete,net_increment=net,
                         original_net_increment=c.net_increment,original_rebound=c.rebound_gain,
                         rebound_gain=effect(a,r,trough+1,last+1),gain_vs_original=net-c.net_increment))
    return pd.DataFrame(rows)
def evaluate_candidate(k, full, old_diag, complete, diag, ci, by_mode, reg):
    p = by_mode[k,'regular']
    own = complete.query("case == @k and execution_mode == 'regular' and not right_censored")
    d = diag.query("case == @k and execution_mode == 'regular'")
    r2 = reg['R2-SYNC']
    main = full.query("case == @k and mode == 'regular' and risk_type == 'Raw'")
    a,b = (main[main.bps.eq(fee)].set_index('reference') for fee in (10,20))
    refs = ['S0','C6-'+k]
    improvement = p.gain_vs_original.mean()
    rebound = 1.-p.rebound_gain.mean()/p.original_rebound.mean()
    positive = p.net_increment.gt(0).mean()
    repeats = int(d.repeated_reductions.sum())
    prior_repeats = int(old_diag.repeated_reductions.sum())
    fees = a.loc['R2-SYNC','cost']-r2.cost.sum()
    first = dict(matched_cycles_mean=improvement>=.0015,recovery_cost=rebound>=.30,cycles_positive=positive>=.5,
                 repeats_no_increase=repeats<=prior_repeats,cost_no_increase=fees<=0)
    second = dict(dd=(a.loc[refs,'dd_improvement']>=.01).all(),es=(a.loc[refs,'es_improvement']>=.05).all(),
                  equal10=(a.loc[refs,'equal_delta']>0).all(),equal20=(b.loc[refs,'equal_delta']>=0).all(),
                  raw_cagr=(a.loc[refs,'raw_cagr_delta']>=-.003).all(),
                  capture=(a.loc[refs,'up_capture_delta']>=-.03).all())
    hold = p.drop(index=p.net_increment.idxmax())
    removed22 = p[~((p.start<='2022-12-31')&(p.complete>='2022-01-01'))]
    delayed = {}
    delayed_vs_r2 = {}
    for mode in MODES[1:]:
        q = by_mode[k,mode]
        same_reference = by_mode['R2-SYNC',mode]
        delayed[mode] = q.net_increment.mean() - same_reference.net_increment.mean()
        delayed_vs_r2[mode] = q.net_increment.mean()
    third = dict(cycles=len(own)>=8,years=own.start.str[:4].nunique()>=3,
                 largest_removed=hold.net_increment.mean()>0,without_2022=removed22.gain_vs_original.mean()>0,
                 delayed=all(v>0 for v in delayed.values()),beyond_cash=a.loc['C6-'+k,'equal_delta']>0)
    bands = [z for z in ci if z['case']==k and z['reference'] in refs and z['bps']==10 and z['block']==63]
    fullpass = all(first.values()) and all(second.values()) and all(third.values())
    label = ('HISTORICALLY-SUPPORTED' if all(z['lo']>0 for z in bands) else 'PROVISIONAL') if fullpass else (
             'RECOVERY-MECHANISM-SUPPORTED' if all(first.values()) else 'REJECTED')
    return dict(verdict=label,layer1=first,layer2=second,layer3=third,
        mean_improvement=improvement,rebound_reduction=rebound,positive_anchor_share=positive,
        own_comp_cycles=len(own),own_comp_years=own.start.str[:4].nunique(),
        own_mean_cycle=own.net_increment.mean(),own_positive_share=own.net_increment.gt(0).mean(),
        repeats=repeats,orig_repeats=prior_repeats,extra_cost=fees,
        early_negative_count=int(d.post_restore_five_session_net.lt(0).sum()),
        without_largest_event_net=hold.net_increment.mean(),without_2022_gain=removed22.gain_vs_original.mean(),
        delayed_gain=delayed,delayed_cycle_net=delayed_vs_r2,
        vs_cash_equal10=a.loc['C6-'+k,'equal_delta'],vs_base_equal10=a.loc['S0','equal_delta'],
        vs_cash_equal20=b.loc['C6-'+k,'equal_delta'],vs_base_equal20=b.loc['S0','equal_delta'],
        vs_cash_dd=a.loc['C6-'+k,'dd_improvement'],vs_base_dd=a.loc['S0','dd_improvement'],
        vs_cash_es=a.loc['C6-'+k,'es_improvement'],vs_base_es=a.loc['S0','es_improvement'],
        static_bill_residual=a.loc['C6-'+k,'bill_residual'],ci=bands)


def risk_matched(m, sp, raw, bps, mode):
    rolling = s.series_from_frame(raw,m)*np.sqrt(252.)
    cap = {t:min(1.,.08/rolling[t]) for t in m.month_ends if np.isfinite(rolling[t]) and rolling[t]>0}
    scale = s.scale_monthly(m,cap)

    def policy(ctx):
        t = ctx.t
        previous = scale[max(m.start-1,t-1)]
        desired = sp.policy(replace(ctx,weights=ctx.weights/previous)) if sp.policy else sp.targets.get(t)
        if desired is not None:
            scaled = desired*scale[t]
            return scaled/max(1.,scaled.sum())
        if scale[t]!=previous:
            scaled = ctx.weights*(scale[t]/previous)
            return scaled/max(1.,scaled.sum())
        return None
    return replay(m,replace(sp,policy=policy),bps,mode,audit=True)


def run():
    m, base, guard, _, shade = load_audited()
    specs, all_levels, _, _, features = s.specs(m,base,guard,shade)
    js(REC/'recovery_protocol.json',dict(version=VERSION,source=PIN,baseline=BASELINE,
        cases={k:f'{k}@1.0.0' for k in ('R-BASE',*NEW)}, controls=list(HIST),fees_bps=s.FEES,
        min_oracle_mean_improvement=.0015,
        entries=dict(vol_windows=[20,252],vol_ratio=1.25,weak_days=5,weak_legs=4,days=[2,5],
                     risk=[1.,.95,.90],source='independent S0 shadow'),
        exits={'R-BASE':dict(vol_ratio_lt=1.05,weak_lt=3,days=5),'R-RELEASE':dict(weak_lt=3,days=3),
               'R-TREND':dict(weak_lt=3,days=3,shadow_positive_return_window=5),'R-TIME':dict(risk_false_days=10)},
        min_restore_spacing_sessions=5,unknown='reset confirmation; freeze level',
        delays=MODES,phases=WINDOWS,block_sizes=[21,63,126],bootstrap_draws=2000,seed=s.SEED,
        cash_matching='actual BIL residual only; WF estimate using earlier years and fixed 0/5/10% reserves',
        volatility_target=.08,exante_lookback=252,common_volatility='BIL plus k times strategy excess, k in [0,1]',
        gates=dict(mean_cycle_improvement=.0015,rebound_loss_reduction=.30,positive_cycle_rate=.50,
                  drawdown_improvement=.01,es_improvement=.05,max_cagr_loss=.003,max_up_capture_loss=.03,
                  min_cycles=8,min_years=3),no_post_hoc_choice=True))
    entry,qual_base = s.trigger_arrays(features,'joint')
    original,_ = replay(m,specs['S0'],10)
    frozen,old_orders = replay(m,specs['R2-SYNC'],10,audit=True)
    levels = {'R2-SYNC':all_levels['R2-SYNC'],'R-BASE':all_levels['R2-SYNC']}
    qualifiers = {k:qual_base for k in levels}
    old_cycle, old_diag, old_attr, old_trans = cycle_detail(m,frozen,original,old_orders,levels['R2-SYNC'],
                                                            entry,qual_base,features,'R2-SYNC','regular')
    bound = oracle(m,base,levels['R2-SYNC'],old_cycle,frozen,original)
    csv(REC/'recovery_counterfactual_upper_bound.csv',bound)
    passed = bound.improvement.mean()>=.0015
    print(f'{VERSION}: oracle {bound.improvement.mean():+.3%}; gate={passed}',flush=True)
    one,zero = np.ones(len(m.dates)),np.zeros(len(m.dates),dtype='int8')
    def fixed(fraction,k):
        return s.overlay(m,base,zero,one*fraction,k)
    new = NEW if passed else ()
    if passed:
        sh = pd.Series(np.nan,index=features.index)
        sh.iloc[m.start:] = np.log1p(metrics.returns(shade))
        trend = sh.rolling(5).sum()
        on = (entry==0)&features.weak.lt(3)
        know = entry!=-1
        qualifiers.update({'R-RELEASE':s.status(pd.Series(on).where(know)),
            'R-TREND':s.status(pd.Series(on & trend.gt(0)).where(know&trend.notna())),
            'R-TIME':s.status(pd.Series(entry==0).where(know))})
        for k,n in [('R-RELEASE',3),('R-TREND',3),('R-TIME',10)]:
            levels[k] = stage(entry,qualifiers[k],n)
            cutoff = m.dates.index('2020-12-31')+1
            np.testing.assert_array_equal(levels[k][:cutoff],stage(entry[:cutoff],qualifiers[k][:cutoff],n))
            specs[k] = s.overlay(m,base,levels[k],one,k)
        specs['R-BASE'] = replace(specs['R2-SYNC'],case='R-BASE')
    navs,ledgers,orders,cash_rows,summary,ranks,ci,influence,anchored_rows = ([] for _ in range(9))
    cycles,decomp,attribution,transitions = [old_cycle],list(old_diag),list(old_attr),[old_trans]
    by_mode = {}
    for bps in s.FEES:
        spy = pd.DataFrame(dict(date=shade.date,nav=pd.read_csv(s.OUT/'all_daily_nav.csv.gz')[f'SPY_{bps}_0']))
        for mode in MODES:
            relevant = HIST + (('R-BASE',*new) if passed else ())
            book = {k:specs[k] for k in relevant}
            assets = {k:replay(m,specs[k],bps,mode,audit=True) for k in relevant if k!='R-BASE'}
            if passed:
                f,o = assets['R2-SYNC']
                assets['R-BASE'] = (f,[dict(row,case='R-BASE') for row in o])
            frames = {k:r[0] for k,r in assets.items()}
            refs = {k:['S0'] for k in relevant}
            refs['R2-SYNC']=['S0','S-CASH','S-CASH-WF','S-RISK','FIX-BIL5','S-DD-NATIVE','S-VOL-NATIVE']
            matching = {}
            if passed:
                points = np.array([1.,.95,.90])
                grid = [replay(m,fixed(p,'grid'),bps,mode)[0] for p in points]
                for k in new:
                    amount,wf,annual = matched_controls(m,fixed,frames[k],bps,mode,points,grid)
                    keys = ['C6-'+k,'C7-'+k]
                    adj = [fixed(amount,keys[0]),s.overlay(m,base,zero,wf,keys[1])]
                    matching[k] = keys
                    refs[k] = [*refs['R2-SYNC'],'R2-SYNC',*keys]
                    for key,sp in zip(keys,adj,strict=True):
                        book[key] = sp
                        assets[key] = replay(m,sp,bps,mode,audit=True)
                        frames[key] = assets[key][0]
                        target_w = {a:frames[k]['w_'+a].mean() for a in s.old.ASSETS}
                        r = frames[key]
                        cash_rows.append(dict(case=k,control=key,bps=bps,mode=mode,
                            static_risk_scale=amount if key==keys[0] else np.nan,
                            expected_walkforward_dose=str(annual) if key==keys[1] else '',
                            target_bil=target_w['BIL'],control_bil=r.w_BIL.mean(),
                            residual_bil=r.w_BIL.mean()-target_w['BIL'],
                            realized_volatility=metrics.returns(r).std(ddof=1)*np.sqrt(252),
                            risk_residual=(metrics.returns(r).std(ddof=1)-metrics.returns(frames[k]).std(ddof=1))*np.sqrt(252),
                            turnover=r.turnover.sum()/years(r.date),cost=r.cost.sum(),
                            **{a+'_residual':r['w_'+a].mean()-v for a,v in target_w.items()}))
            ranks.extend(common_risk(m,frames,bps,mode))
            if (bps,mode)==(10,'regular'):
                reg = frames
            for k,(f,o) in assets.items():
                navs.append(f[['date','nav','cost','w_BIL']].assign(case=k,bps=bps,mode=mode))
                orders.extend(dict(row,execution_mode=mode,risk_type='Raw') for row in o)
                if bps==10:
                    ledgers.append(f.assign(case=k,bps=bps,mode=mode,risk_type='Raw'))
                summary.extend(annual_rows(m,f,frames,k,bps,mode,refs.get(k,['S0']),spy))
                if bps==10 and k in levels and (k,mode)!=('R2-SYNC','regular'):
                    cyc, dd, aa, tt = cycle_detail(m,f,frames['S0'],o,levels[k],entry,qualifiers[k],features,k,mode)
                    cycles.append(cyc)
                    decomp.extend(dd)
                    attribution.extend(aa)
                    transitions.append(tt)
                if bps in (10,20) and mode=='regular' and k in levels and k!='R-BASE':
                    for ref in ['S0','S-CASH',*matching.get(k,[])]:
                        bs,inf = stats(m,f,frames[ref],old_cycle,k,ref,bps)
                        ci.extend(bs)
                        influence.extend(inf)
                if bps==10 and k in ('R2-SYNC',*new):
                    anchor = anchored(f,frames['S0'],old_cycle).assign(case=k,mode=mode)
                    anchored_rows.append(anchor)
                    by_mode[k,mode] = anchor
            live = {}
            for k,sp in book.items():
                # S-RISK already has the canonical 8% control. R-BASE is an alias.
                if k in ('S-RISK','R-BASE'):
                    continue
                z,o = risk_matched(m,sp,frames[k],bps,mode)
                live[k] = z
                orders.extend(dict(row,execution_mode=mode,risk_type='ExAnte8') for row in o)
                if bps==10:
                    ledgers.append(z.assign(case=k,bps=bps,mode=mode,risk_type='ExAnte8'))
            for k,z in live.items():
                summary.extend(annual_rows(m,z,live,k,bps,mode,['S0'],spy,risk_type='ExAnte8'))
            print(f'{bps}bp / {mode}: {len(frames)} original and {len(live)} ex ante paths',flush=True)
    compare = pd.DataFrame(summary)
    complete = pd.concat(cycles,ignore_index=True)
    diag = pd.DataFrame(decomp)
    oldstats = old_cycle.loc[~old_cycle.right_censored]
    d0 = diag.query("case == 'R2-SYNC' and execution_mode == 'regular'")
    full = compare[compare.window.eq('全期')]
    verdicts = {k:evaluate_candidate(k,full,d0,complete,diag,ci,by_mode,reg) for k in new}
    eligibility = []
    daily_states = []
    for k,lev in levels.items():
        for role,state in [('entry',entry),('recovery',qualifiers[k])]:
            for coding in (-1,0,1):
                for gap in (0,10) if coding==1 else (0,):
                    chunks = ev.events((state==coding)[m.start:],m.dates[m.start:],gap=gap)
                    eligibility.extend(dict(case=k,role=role,state=coding,start=a,end=b,observations=n,
                                            grouping_gap=gap) for _,_,a,b,n in chunks)
        daily_states.append(pd.DataFrame(dict(date=m.dates,case=k,entry=entry,recovery=qualifiers[k],level=lev)))
    csv(REC/'recovery_delay_decomposition.csv',diag)
    csv(REC/'recovery_event_attribution.csv',attribution)
    csv(REC/'recovery_state_transitions.csv',pd.concat(transitions,ignore_index=True))
    csv(REC/'recovery_complete_cycles.csv',complete)
    csv(REC/'recovery_cash_matching.csv',cash_rows or pd.DataFrame(columns=['case','control','bps','mode','residual_bil']))
    csv(REC/'recovery_comparison.csv',compare)
    csv(REC/'recovery_bootstrap.csv',ci)
    csv(REC/'recovery_period_influence.csv',influence)
    csv(REC/'recovery_orders.csv.gz',orders)
    csv(REC/'recovery_daily_nav.csv.gz',pd.concat(navs,ignore_index=True))
    csv(REC/'recovery_daily_ledger.csv.gz',pd.concat(ledgers,ignore_index=True))
    csv(REC/'recovery_daily_states.csv.gz',pd.concat(daily_states,ignore_index=True))
    csv(REC/'recovery_event_qualification.csv',eligibility)
    csv(REC/'recovery_common_volatility.csv',ranks)
    csv(REC/'recovery_anchored_cycles.csv',pd.concat(anchored_rows,ignore_index=True))
    js(REC/'recovery_summary.json',dict(version=VERSION,oracle_pass=passed,oracle_improvement=bound.improvement.mean(),
       oracle_positive=int(bound.ideal_net_increment.gt(0).sum()),oracle_net=bound.ideal_net_increment.mean(),
       old_cycles=len(oldstats),old_positive=int(oldstats.net_increment.gt(0).sum()),old_net=oldstats.net_increment.mean(),
       old_rebound=oldstats.rebound_gain.mean(),old_pre=oldstats.to_trough_gain.mean(),
       old_delay=d0.select_dtypes(include='number').sum().to_dict(),candidates=verdicts))
    rows = '\n'.join(f"| {k}@1.0.0 | {x['mean_improvement']:+.3%} | {x['rebound_reduction']:+.1%} | "
        f"{x['positive_anchor_share']:.0%} | {x['vs_cash_equal10']:+.3%} | {x['vs_cash_equal20']:+.3%} | {x['verdict']} |"
        for k,x in verdicts.items())
    md(REC/'recovery_candidate_verdicts.md',f"""
# 组合保护恢复裁决

**{VERSION} · 基线 {BASELINE} · 全部为已见历史**

固定 {len(oldstats)} 个原保护窗口内，原减仓至谷底增量 {oldstats.to_trough_gain.mean():+.3%}，谷底至原时点完全恢复 {oldstats.rebound_gain.mean():+.3%}，完整周期 {oldstats.net_increment.mean():+.3%}。事后理想恢复平均改善 {bound.improvement.mean():+.3%}，门槛采用预注册第一层的 0.15 个百分点。上界使用事后谷底，下一常规开盘恢复满仓，以原周期尾点结算。各窗口分别重放，不能拼成一条可交易曲线。

| 候选 | 相对原恢复平均改善 | 回升期损失减少 | 原窗口转正比例 | 自身静态现金 10bp 等波动 | 20bp 同口径 | 裁决 |
|---|---:|---:|---:|---:|---:|---:|---|
{rows or '| 未进入实验 |  |  |  |  |  | 上界不足 |'}

R-BASE@1.0.0 精确复用 R2-SYNC@1.2.0。固定原窗口的配对结果用于隔离退出时间，另计各策略自己的完整及右截断周期。费用与重复减仓门槛采用保守判读，任何增加均列为门槛未清除。重复保护判定为首次恢复成交后再加保护档。二次下跌筛查记录恢复后的五个交易日净收益。

[全部门槛](recovery_summary.json) · [同风险、同现金及费用](recovery_comparison.csv) · [费用和延迟的信号及成交](recovery_orders.csv.gz)。
""")
    md(REC/'recovery_rejected_hypotheses.md',f"""
# 恢复假设和停止登记

原 R2-SYNC@1.2.0 维持 REJECTED。原谷底至恢复 {int(oldstats.rebound_gain.lt(0).sum())} 个周期为负。减仓至谷底的正向平均增量被持有保护直到恢复的损失抵消。事后上界平均改善 {bound.improvement.mean():+.3%}，用于定位窗口损失。

恢复规则的独立价值由完整周期、事件集中、现金强基准及 ES95 的共同门槛决定。配对区块区间与逐年逐事件留一保留原交易路径，删除贡献后不重新计算可交易回撤。
""")
    print({k:v['verdict'] for k,v in verdicts.items()},flush=True)


if __name__ == '__main__':
    run()
