"""Evidence tables and paired accounting for the isolated RR-2B replays."""
import numpy as np
import pandas as pd

from tools.market.all_weather_awdr2 import moment
from tools.market.all_weather_awx2_analysis import base_arrays, bridge_weights
from tools.market.all_weather_dest1_analysis import PERIODS, STRESS, slices
from tools.market.all_weather_rr2b import COLS, MAIN, NEAR, SLEEVES, dr
from tools.market.all_weather_stage1r import csv, js, sha, years
from tools.market.all_weather_v21 import engine, metrics, pipe_a


def signal_value(out, m, features):
    rows = []
    opening = np.c_[m.opens,m.bill_open]
    risk = m.returns[:,dr.EQ].mean(axis=1)
    marks = list(features)
    for t, end in zip(marks, marks[1:]):
        if end+1 >= len(opening):
            continue
        x = opening[end+1] / opening[t+1] - 1.
        x[0] = x[list(dr.EQ)].mean()
        days = np.arange(t+2,end+1)
        down = days[risk[days] < 0]
        realized = m.returns[down]
        if len(down):
            realized[:,0] = realized[:,dr.EQ].mean(axis=1)
        row = features[t]
        for j, asset in enumerate(SLEEVES[:-1]):
            next_corr = np.corrcoef(risk[down],realized[:,j])[0,1] if len(down)>=3 and realized[:,j].std()>0. else np.nan
            rows.append(dict(date=m.dates[t], valid_from=m.dates[t+1], mature_at=m.dates[end+1], asset=asset,
                next_excess=x[j]-x[-1], next_down_mean=realized[:,j].mean() if len(down) else np.nan,
                next_down_corr=next_corr, down_sessions=len(down), ordinary_corr=row['ordinary'][j],
                realized_vol_signal=row['vol'][j], frozen_momentum=-row['trend'][j],
                marginal_vol=row['marginal'][j], tactical_euler=row['euler'][j],
                **{name:score[j] for name,score in row['scores'].items()}))
    frame = pd.DataFrame(rows)
    csv(out/'monthly_signal_and_labels.csv',frame)
    result, rank_rows = [], []
    for signal in ('COND126','PREM','TREND','MRC'):
        sample = frame.query('asset != "Equity"') if signal=='COND126' else frame
        base_risk = 'ordinary_corr' if signal=='COND126' else 'marginal_vol'
        for label in ('next_excess','next_down_mean','next_down_corr'):
            for date, data in sample.groupby('date'):
                q = data.dropna(subset=[signal,label,base_risk,'frozen_momentum','realized_vol_signal'])
                if len(q)<3 or q[signal].nunique()<=1 or q[label].nunique()<=1:
                    continue
                value = q[label].rank()
                raw = {field: q[field].rank().corr(value) if q[field].nunique()>1 else np.nan
                       for field in (signal,base_risk,'frozen_momentum','realized_vol_signal')}
                rank_rows.append(dict(signal=signal,label=label,date=date,ic=raw[signal],
                    momentum_ic=raw['frozen_momentum'], risk_ic=raw[base_risk], volatility_ic=raw['realized_vol_signal']))
            for asset, data in sample.groupby('asset'):
                q = data.dropna(subset=[signal,label,base_risk])
                yes = q[q[signal]>0.][label]
                no = q[q[signal]<=0.][label]
                def relation(key):
                    return q[key].rank().corr(q[label].rank()) if q[key].nunique()>1 and q[label].nunique()>1 else np.nan
                result.append(dict(signal=signal,label=label,asset=asset,dates=len(q),donor_count=len(yes),
                  other_count=len(no),future_donor_mean=yes.mean(),future_other_mean=no.mean(),donor_minus_other=yes.mean()-no.mean(),
                  signal_rank_ic=relation(signal),momentum_rank_ic=relation('frozen_momentum'),
                  risk_rank_ic=relation(base_risk),volatility_rank_ic=relation('realized_vol_signal'),
                  same_sign_as_momentum=((q[signal]>0.)==(q.frozen_momentum>0.)).mean(),
                  input_overlap='EXACT' if signal=='TREND' else ('DERIVED_FROM_FROZEN_COVARIANCE' if signal=='MRC' else 'PARTIAL_OR_UNCONFIRMED')))
    csv(out/'signal_information.csv',result)
    rank = pd.DataFrame(rank_rows)
    csv(out/'monthly_signal_rank.csv',rank)
    csv(out/'signal_rank_summary.csv',rank.groupby(['signal','label']).agg(
        months=('ic','size'), mean_ic=('ic','mean'), momentum_ic=('momentum_ic','mean'),
        risk_ic=('risk_ic','mean'), volatility_ic=('volatility_ic','mean')).reset_index())


def portfolio_efficiency(out,m,bank,d,windows,features):
    assets = dr.ASSETS
    frame = bank['A',10,'regular'][0]
    r,p,start,actual = base_arrays(frame)
    market = np.c_[m.returns,m.cash_returns]
    cov = np.stack([pipe_a.estimate(market,t)*252. for t in range(m.start-1,len(m.dates)-1)])
    implied = np.einsum('tij,tj->ti', cov, start)
    sigma = np.sqrt(np.einsum('ti,ti->t',start,implied))
    marginal = implied / sigma[:,None]
    e = start*marginal/sigma[:,None]
    np.testing.assert_allclose(e.sum(axis=1),1.,atol=3e-12)
    x = market[m.start:]
    eq = x[:,list(dr.EQ)].mean(axis=1)
    pressure = dict(full=np.ones(len(d),bool),normal=(eq>=0.),equity_down=(eq<0.),
                    equity_treasury_down=(eq<0.)&(x[:,[1,2]].mean(axis=1)<0.))
    pressure |= {k:windows[k][0] for k in (*PERIODS,*STRESS)}
    baseline = {'SPY':.2,'QQQ':.2,'TLT':.12,'IEF':.08,'GLD':.2,'DBC':.2,'BIL':0.}
    effective = []
    for k, mask in pressure.items():
        factor = bridge_weights(np.zeros(mask.sum()), r[mask])
        for i, a in [*[(k,a) for k,a in enumerate(assets)], (list(dr.EQ),'Equity')]:
            idx = [i] if isinstance(i,int) else i
            rci = e[mask][:,idx].sum(axis=1).mean()
            contr = p[mask][:,idx].sum(axis=1)
            target = baseline[a] if a!='Equity' else .4
            effective.append(dict(window=k,sessions=mask.sum(),asset=a,strategic_budget=target,
                average_capital=actual[mask][:,idx].sum(axis=1).mean(),average_euler_share=rci,
                euler_minus_budget=rci-target,average_marginal_annual_vol=marginal[mask][:,idx].mean(),
                daily_pnl_contribution=contr.mean(),linked_wealth_contribution=contr@factor,
                daily_return_per_risk_share=contr.mean()/rci if rci>.005 else np.nan))
    csv(out/'asset_efficiency.csv',effective)
    return cov


def risk_and_metrics(out,m,bank,d,windows,cov):
    rf = m.cash_returns[m.start:]
    spy = metrics.returns(bank['SPY',10,'regular'][0])
    rows, exposure, ledgers, orders, checks, daily_risk = [], [], {b:[] for b in dr.COSTS}, {b:[] for b in dr.COSTS}, [], []
    raw, aligned, drift = {}, {}, []
    for (key,bps,mode),(f,o,residual) in bank.items():
        r = metrics.returns(f)
        raw[key,bps,mode] = r
        assert np.max(abs(f[COLS].sum(axis=1)-1.))<1e-10 and f.cash.min()>=0.
        scale_stats = moment(r,f[COLS].to_numpy(),spy,rf)
        stock = f[['w_SPY','w_QQQ']].sum(axis=1)
        excess = (stock-.65).clip(lower=0.)
        for k,(mask,kind) in windows.items():
            if (bps!=10 or mode!='regular') and k not in ('全期',*PERIODS):
                continue
            rpart = r[mask]
            stats = metrics.risk_metrics(rpart,rf[mask],years(d[mask]))
            stats.update(beta=float(np.cov(rpart,spy[mask],ddof=1)[0,1]/np.var(spy[mask],ddof=1)),
                         annual_turnover=f.loc[mask & f.date.ne(d.iloc[0]),'turnover'].sum()/years(d[mask]),
                         fees=f.loc[mask,'cost'].sum(),sessions=mask.sum())
            pinned = {'A0':'ERC100-M4375@1.2.0','A':'aw-dr-rb40@1.0.0','B':'awdr4-def-cond@1.0.0','SPY':'DR-1 SPY'}
            version = pinned.get(key, f'aw-dr-{key.lower()}@1.0.0' if key.startswith(('RB','CAP')) else f'rr2b-{key.lower()}@1.0.0')
            rows.append(dict(route=key, version=version, bps=bps, mode=mode, window=k, kind=kind, **stats))
        if bps==10 and mode=='regular':
            w = f[COLS].to_numpy()
            q = np.einsum('tij,tj->ti',cov,w)
            var = np.einsum('ti,ti->t',w,q)
            rc = w*q/var[:,None]
            np.testing.assert_allclose(rc.sum(axis=1),1.,atol=3e-12)
            for sub,mask in (('full',np.ones(len(w),bool)),*((k,v[0]) for k,v in windows.items() if len(k)==4 and k.isdigit())):
                risk = moment(r[mask],w[mask],spy[mask],rf[mask])
                exposure.append(dict(route=key,window=sub,**risk,
                     actual_max_stock_weight=stock[mask].max(), actual_closes_stock_above_cap=int((excess[mask]>1e-8).sum()),
                     duration_proxy=np.mean(w[mask]@np.array([0.,15.,7.,0.,0.,0.,.14])),
                     **{col:value for col,value in zip(COLS,w[mask].mean(axis=0),strict=True)},
                     **{f'euler_{a}':value for a,value in zip(dr.ASSETS,rc[mask].mean(axis=0),strict=True)}))
            daily_risk.append(pd.DataFrame(dict(route=key,date=d,estimated_annual_vol=np.sqrt(var),
                                  **{f'euler_{a}':rc[:,i] for i,a in enumerate(dr.ASSETS)})))
        if o is not None:
            assert abs(o.fee.sum()-f.cost.sum())<1e-7 and residual<1e-7
            if key!='SPY':
                month_dates={m.dates[t] for t in m.month_ends}
                monthly=o[o.signal_date.isin(month_dates)]
                assert (monthly.target_SPY+monthly.target_QQQ<=.65+1e-10).all(),key
            orders[bps].append(o.assign(route=key,mode=mode))
            if bps==10 and mode=='regular':
                targets=o.set_index('execution_date')[[f'target_{a}' for a in dr.ASSETS[:-1]]]
                targets['target_BIL']=1.-targets.sum(axis=1)
                weights=f[COLS].to_numpy()
                seen=targets.reindex(f.date)
                opening=seen.notna().all(axis=1).to_numpy()
                previous=seen.ffill().to_numpy()
                for j,asset in enumerate(dr.ASSETS):
                    gap=weights[:,j]-previous[:,j]
                    drift.append(dict(route=key,asset=asset,average_signed_gap=np.nanmean(gap),
                          average_absolute_gap=np.nanmean(abs(gap)), average_trade_close_gap=np.nanmean(abs(gap[opening])),
                          maximum_absolute_gap=np.nanmax(abs(gap))))
        checks.append(dict(route=key,bps=bps,mode=mode,dates=len(f),fee_usd=f.cost.sum(),
                           reconciled_max_usd=residual,order_source='frozen DR-4' if o is None else 'executed'))
        ledgers[bps].append(f.assign(route=key,mode=mode))
    for bps in dr.COSTS:
        csv(out/f'daily_nav_holdings_{bps}bp.csv.gz',pd.concat(ledgers[bps],ignore_index=True))
        csv(out/f'executions_{bps}bp.csv.gz',pd.concat(orders[bps],ignore_index=True))
    csv(out/'ledger_checks.csv',checks)
    csv(out/'holding_drift.csv',drift)
    csv(out/'daily_euler_10bp.csv.gz',pd.concat(daily_risk,ignore_index=True))
    comparison = pd.DataFrame(rows)
    csv(out/'strategy_comparison.csv',comparison)
    exposure = pd.DataFrame(exposure)
    csv(out/'actual_exposures.csv',exposure)
    ext = exposure.query('window == "full"').set_index('route')
    matched = []
    for metric in ('STOCK','CASH','BETA','VOL'):
        for control in (metric+'-MATCH','WF-'+metric):
            matched.append(dict(route=control,measure=metric, target=ext.loc['C-COND',metric],
                                realized=ext.loc[control,metric],residual=ext.loc[control,metric]-ext.loc['C-COND',metric]))
    csv(out/'actual_match_residuals.csv',matched)
    for bps in dr.COSTS:
        for mode in dr.MODES:
            pairs = [(k,r) for (k,b,o),r in raw.items() if b==bps and o==mode]
            minimum = min((r for k,r in pairs if k!='SPY'),key=lambda x:x.std(ddof=1))
            for name, r in pairs:
                level, a, _ = metrics.match_scales(r,minimum,rf)
                x = rf+a*(r-rf)
                for k,(mask,kind) in windows.items():
                    if k not in ('全期',*PERIODS) and (bps!=10 or mode!='regular'):
                        continue
                    stats = metrics.risk_metrics(x[mask],rf[mask],years(d[mask]))
                    aligned[name,bps,mode,k] = dict(route=name, bps=bps, mode=mode, window=k, scale=a,
                         common_annual_vol=level*np.sqrt(252.),vol_residual_bp=(x.std(ddof=1)-level)*np.sqrt(252.)*1e4,**stats)
    equal = pd.DataFrame(aligned.values())
    assert equal.vol_residual_bp.abs().max()<1e-6
    csv(out/'equal_vol_metrics.csv',equal)
    return comparison,equal,raw


def realized_events(out,m,bank,d,audit,raw,windows):
    detail, attributed = [], []
    for k in MAIN:
        selection = audit.loc[audit.route.eq(k)].reset_index(drop=True)
        is_live = pd.Series(selection.status.eq('EXECUTABLE').to_numpy(),index=selection.next_open)
        is_live = is_live.reindex(d).ffill().eq(True).to_numpy()
        values = np.r_[False,is_live,False]
        low = np.flatnonzero(~values[:-1]&values[1:])
        high = np.flatnonzero(values[:-1]&~values[1:])
        c, cpnl, cw, _ = base_arrays(bank[k,10,'regular'][0])
        for reference in ('A','B','S-'+k):
            r, rpnl, rw, _ = base_arrays(bank[reference,10,'regular'][0])
            checks = cpnl-rpnl
            np.testing.assert_allclose(checks.sum(axis=1),c-r,atol=3e-12)
            for tag,(mask,_) in windows.items():
                legal = bridge_weights(r[mask],c[mask])
                pnl = checks[mask].T@legal
                difference = np.prod(1.+c[mask])-np.prod(1.+r[mask])
                np.testing.assert_allclose(pnl.sum(),difference,atol=5e-11)
                attributed.append(dict(route=k,reference=reference,window=tag,sessions=mask.sum(),wealth_delta=difference,
                  log_delta=np.log1p(c[mask]).sum()-np.log1p(r[mask]).sum(),
                  residual=pnl.sum()-difference,**{name:x for name,x in zip((*dr.ASSETS,'fee'), pnl,strict=True)}))
        rb = raw['A',10,'regular']
        for left,right in zip(low,high,strict=True):
            risk_state = rb[left:right]>=0.
            difference = np.log1p(c[left:right])-np.log1p(rb[left:right])
            base = bank['A',10,'regular'][0]
            quote = bank[k,10,'regular'][0]
            detail.append(dict(route=k,begin=d.iloc[left],end=d.iloc[right-1],sessions=right-left,
                  complete=left>0 and right<len(d), event_log_delta=difference.sum(),
                  delta_on_parent_down=difference[~risk_state].sum(),delta_on_parent_up=difference[risk_state].sum(),
                  fee_difference=quote.cost.iloc[left:right].sum()-base.cost.iloc[left:right].sum(),
                  bil_pnl_difference=quote.reserve_pnl.iloc[left:right].sum()-base.reserve_pnl.iloc[left:right].sum()))
    event = pd.DataFrame(detail)
    csv(out/'allocation_events.csv',event)
    csv(out/'linked_return_attribution.csv',attributed)
    return event


def inference(out,m,spec,d,raw,comps,equal,events):
    records, influence = [], []
    rf = m.cash_returns[m.start:]
    scales = equal.query('window == "全期" and bps == 10 and mode == "regular"').set_index('route').scale
    pairs = [(k,ref) for k in MAIN for ref in ('A','S-'+k)] + [('C-COND',r) for r in ('B','VOL-MATCH','WF-VOL')]
    count = len(pairs)
    span = years(d)
    inf = spec['inference']
    regimes = d.str[:4]
    for k,ref in pairs:
        p, q = [raw[x,10,'regular'] for x in (k,ref)]
        for form in ('raw','equal'):
            a,b = ((p,q) if form=='raw' else (rf+scales[k]*(p-rf),rf+scales[ref]*(q-rf)))
            a,b = np.log1p(a),np.log1p(b)
            diff = a-b
            ngroup = {'calendar_year': [(y,regimes.eq(y).to_numpy()) for y in regimes.unique()],
                'deployment_event': [(e.begin,d.between(e.begin,e.end).to_numpy()) for e in
                                     events.query('route == @k and complete').itertuples()]}
            for tag,groups in ngroup.items():
                max_event = max(groups,key=lambda v:diff[v[1]].sum())[0] if groups else None
                for label, mask in groups:
                    if (~mask).any():
                        influence.append(dict(route=k,reference=ref,form=form,kind=tag,excluded=label,n=mask.sum(),
                            largest_positive=bool(label==max_event and diff[mask].sum()>0),
                            removed_log_edge=diff[mask].sum(), surviving_log_edge=diff[~mask].sum()))
            for block in inf['blocks_sessions']:
                rng = np.random.default_rng(inf['seed']+block)
                n = len(a)
                full, rem = divmod(n,block)
                idx = rng.integers(0,n,(inf['draws'],full+bool(rem)))
                def sample(r):
                    cumulative = np.r_[0.,np.cumsum(np.tile(r,2))]
                    result = (cumulative[idx[:,:full]+block] - cumulative[idx[:,:full]]).sum(axis=1)
                    if rem:
                        result += cumulative[idx[:,-1]+rem]-cumulative[idx[:,-1]]
                    return np.expm1(result/span)
                dist = sample(a)-sample(b)
                alpha = .05/(2.*count)
                lo, hi = np.quantile(dist,[alpha,1.-alpha])
                records.append(dict(route=k,reference=ref,form=form,block=block,draws=len(dist),effective_blocks=n/block,
                       cagr_delta=np.expm1(a.sum()/span)-np.expm1(b.sum()/span),
                       low_95=np.quantile(dist,.025),high_95=np.quantile(dist,.975),
                       adjusted_low=lo,adjusted_high=hi,p_positive=(dist>0.).mean(),bonferroni_family=count))
    stat = pd.DataFrame(records)
    leave = pd.DataFrame(influence)
    csv(out/'paired_block_bootstrap.csv',stat)
    csv(out/'leaveout_influence.csv',leave)
    return stat, leave


def selection(out,spec,comp,equal,boots,leave,events,audit):
    cols = ['cagr','max_drawdown','volatility','daily_es95','sharpe','calmar']
    full = comp.query('bps == 10 and mode == "regular" and window == "全期"').set_index('route')
    align = equal.set_index(['route','bps','mode','window'])
    gate = spec['gates']
    statuses = {}
    edge = lambda k,ref,bps=10,mode='regular',period='全期': float(align.loc[(k,bps,mode,period),'cagr']-align.loc[(ref,bps,mode,period),'cagr'])
    for k in MAIN:
        ref = 'S-'+k
        neighbors = [edge(n,'A')>0. for n in NEAR] if k=='C-COND' else []
        comparisons = ('A',ref,'VOL-MATCH','WF-VOL') if k=='C-COND' else ('A',ref)
        tests = boots[(boots.route==k)&(boots.reference.isin(comparisons))&(boots.block==63)&(boots.form=='equal')]
        removals = leave.query('route == @k and reference in @comparisons and form == "equal" and largest_positive')
        history = dict(equal_risk_positive=all(edge(k,x)>0. for x in comparisons),
                       cost_20bp=all(edge(k,x,20)>0. for x in comparisons),
                       two_segments=all(sum(edge(k,x,period=y)>0. for y in PERIODS)>=2 for x in comparisons),
                       both_delays=all(edge(k,x,mode=z)>0. for x in comparisons for z in dr.MODES[1:]),
                       leaveouts=bool(len(removals)>0 and (removals.surviving_log_edge>0.).all()),
                       neighbors=bool(neighbors and all(neighbors)), adjusted_positive=bool(len(tests)==len(comparisons) and (tests.adjusted_low>0.).all()))
        q = full.loc[k]
        parent = full.loc['A0']
        candidate_potential = dict(cagr_delta=q.cagr-parent.cagr>=gate['stage_min_delta_vs_A0'],
            max_drawdown=q.max_drawdown<=gate['max_drawdown'], es95=q.daily_es95<=parent.daily_es95*gate['max_es_ratio_vs_A0'],
            sharpe=q.sharpe>=parent.sharpe,calmar=q.calmar>=parent.calmar)
        point = all(v for name,v in history.items() if name not in ('adjusted_positive','neighbors'))
        status = 'PASS' if all(history.values()) and k=='C-COND' else ('PROVISIONAL' if point else 'FAIL')
        stage = status=='PASS' and all(candidate_potential.values())
        final = stage and q.cagr>=gate['final_min_net_cagr'] and q.calmar>=gate['final_min_calmar']
        selected = audit.query('route == @k and next_open != ""')
        statuses[k] = dict(history=status,stage_pass=stage,final_pass=final,stage_gates=candidate_potential,
            mechanism_gates=history,comparison_references=comparisons,
            raw_cagr=q.cagr,max_drawdown=q.max_drawdown, equal_vol_vs_A=edge(k,'A'),equal_vol_vs_B=edge(k,'B'),
            equal_vol_vs_static=edge(k,ref),spy_gap=full.loc['SPY','cagr']-q.cagr,
            supported_events=int(events.query('route == @k and complete').shape[0]),
            months_by_disposition=selected.status.value_counts().to_dict(),
            raw_cagr_vs_A0=q.cagr-parent.cagr)
    js(out/'verdict.json',dict(official_baseline='ERC100-M4375@1.2.0',history='seen', strategy=statuses,
       stage_candidate=next((k for k,v in statuses.items() if v['stage_pass']),None),
       final_candidate=next((k for k,v in statuses.items() if v['final_pass']),None)))
    table = full.reset_index()[['route',*cols]].copy()
    for name,y in (('historical_maxdd','max_drawdown'),('historical_vol','volatility')):
        table[name+'_nondominated'] = [not ((table[y]<=row[y]) & (table.cagr>=row.cagr) &
                       ((table[y]<row[y])|(table.cagr>row.cagr)) & table.route.ne('SPY')).any() for _,row in table.iterrows()]
    table['fits_drawdown_limit'] = table.max_drawdown<=gate['max_drawdown']
    table['equal_vol_cagr'] = [align.loc[(k,10,'regular','全期'),'cagr'] for k in table.route]
    table['equal_vol_common_annual_vol'] = [align.loc[(k,10,'regular','全期'),'common_annual_vol'] for k in table.route]
    csv(out/'historical_frontier.csv',table)
    within = table.query('route != "SPY" and fits_drawdown_limit').sort_values('cagr',ascending=False).iloc[0]
    thresholds = [dict(target='drawdown cap',route=within.route,cagr=within.cagr,max_drawdown=within.max_drawdown,
                       volatility=within.volatility,met=True)]
    for threshold in (.09,.10,.11,full.loc['SPY','cagr']):
        feasible = table[table.route.ne('SPY')&table.cagr.ge(threshold)].sort_values(['max_drawdown','volatility'])
        thresholds.append(dict(target=threshold,met=not feasible.empty,**({key:feasible.iloc[0][key] for key in
                         ('route','cagr','max_drawdown','volatility')} if not feasible.empty else {})))
    csv(out/'frontier_targets.csv',thresholds)
    return statuses,table


def analyze(out,m,spec,features,audit,extra,bank):
    d, windows = slices(m)
    vol = audit.query('status=="EXECUTABLE" and next_open!=""')
    assert vol.residual_vol_bp.abs().max()<=.1 and vol.max_euler_error_bp.max()<=.01
    assert (vol.filter(regex='^w_C_').sum(axis=1)-1.).abs().max()<1e-10
    stages = pd.concat([audit,extra]).query('next_open!=""').groupby('route').mean(numeric_only=True)
    budget_rows = []
    for k in MAIN:
        for control in ('S-'+k,'WF-'+k):
            for a in SLEEVES[:-1]:
                c=stages.loc[control]
                b=stages.loc[k]
                budget_rows.append(dict(route=k,control=control,asset=a,target_static_input=c['proposed_'+a],
                   observed_static_applied=c['applied_'+a],observed_dynamic_applied=b['applied_'+a],
                   budget_residual=c['applied_'+a]-b['applied_'+a],
                   effective_euler_difference=c['euler_C_'+a]-b['euler_C_'+a]))
    csv(out/'budget_match_residuals.csv',budget_rows)
    signal_value(out,m,features)
    cov = portfolio_efficiency(out,m,bank,d,windows,features)
    print('Information and asset efficiency published locally',flush=True)
    comp,equal,raw = risk_and_metrics(out,m,bank,d,windows,cov)
    print('Daily ledger and matched comparison complete',flush=True)
    ev = realized_events(out,m,bank,d,audit,raw,windows)
    boot,leave = inference(out,m,spec,d,raw,comp,equal,ev)
    statuses,frontier = selection(out,spec,comp,equal,boot,leave,ev,audit)
    from tools.market.all_weather_rr2b_report import report
    report(out,d,bank,comp,boot,audit,statuses,frontier)
