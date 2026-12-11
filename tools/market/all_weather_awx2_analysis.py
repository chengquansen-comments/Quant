"""Additive wealth bridges and realized capital/risk/cost diagnostics."""
import numpy as np
import pandas as pd

from tools.market.all_weather_awx2 import ASSETS,COSTS,DD_LIMIT,EQ,EXTERNAL,F2,MATCH,MODES,PROBE,STOCK_CAP
from tools.market.all_weather_awx1_analysis import resampled_growth
from tools.market.all_weather_dest1_analysis import PERIODS,STRESS,captures,paired_blocks,slices
from tools.market.all_weather_stage1r import csv,js,years
from tools.market.all_weather_v21 import engine,metrics,pipe_a


WC=['w_'+a for a in ASSETS]
PC=['pnl_'+a for a in ASSETS[:-1]]
SEED=20261211


def risk_contributions(weights,cov):
    mv=np.einsum('tij,tj->ti',cov,weights)
    components=weights*mv
    return components/components.sum(axis=1,keepdims=True),np.sqrt(components.sum(axis=1))*np.sqrt(252.)


def base_arrays(frame):
    prev=np.r_[engine.CAPITAL,frame.nav.to_numpy()[:-1]]
    sleeves=np.c_[frame[PC],frame.reserve_pnl,-frame.cost]/prev[:,None]
    quote=frame[WC].to_numpy()
    w=np.vstack([np.r_[np.zeros(6),1.],quote[:-1]])
    r=metrics.returns(frame)
    np.testing.assert_allclose(sleeves.sum(axis=1),r,atol=2e-12,rtol=0.)
    np.testing.assert_allclose(quote.sum(axis=1),1.,atol=3e-12,rtol=0.)
    return r,sleeves,w,quote


def bridge_weights(reference,realized):
    return np.r_[1.,np.cumprod(1.+reference[:-1])]*np.r_[np.cumprod(1.+realized[:0:-1])[::-1],1.]


def cumulative(r):
    return float(np.expm1(np.log1p(r).sum()))


def wealth_bridge(out,m,frozen,details,guard,d,windows,price):
    ref,sp,wp,_=base_arrays(frozen['SPY',10,'regular'][0])
    idx=np.array(m.month_ends)
    previous=idx[np.searchsorted(idx,np.arange(m.start,len(m.dates)),side='left')-1]
    used=[m.dates[v] for v in previous]
    anchors={}
    daily=[]
    reports=[]
    def contribution(w):
        return (w[:,:6]*price[:,:6]).sum(axis=1)
    for name in PROBE:
        f=frozen[name,10,'regular'][0]
        r,legs,held,w=base_arrays(f)
        anchors[name]=(r,legs,held,w)
        pick=details[details.route.eq(name)].set_index('date').loc[used]
        stages=[pick[[f'{layer}_{a}' for a in ASSETS[:-1]]].to_numpy()
                for layer in ('erc','momentum','gold','rv10')]
        ratio=0. if name=='A0' else .50
        def neutral(a):
            n=a.copy()
            stock=a[:,EQ].sum(axis=1)
            n[:,0]=stock*(1.-ratio)
            n[:,5]=stock*ratio
            return n
        core,mom,gold,rv=[neutral(a) for a in stages]
        fixed=core.mean(axis=0)
        final=stages[-1]
        risk=final.copy()
        risk[:,4]*=1.-.5*guard[m.start-1:-1]
        delta=price[:,5]-price[:,0]
        p=dict(
            equity_funding_gap=(fixed[EQ].sum()-1.)*price[:,0],
            equity_carrier_choice=fixed[5]*delta,
            equity_internal_mix=(final[:,5]-rv[:,5])*delta,
            strategic_TLT=fixed[1]*price[:,1],
            strategic_IEF=fixed[2]*price[:,2],
            strategic_GLD=fixed[3]*price[:,3],
            strategic_DBC=fixed[4]*price[:,4],
            BIL_held_income=held[:,-1]*price[:,-1],
            dynamic_risk_parity=contribution(core-fixed),
            base_momentum=contribution(mom-core),
            gold_shift=contribution(gold-mom),
            RV10=contribution(rv-gold),
            DBC_protection_and_restore=contribution(risk-final),
            drift_and_rebalance_path=contribution(held[:,:6]-risk),
            open_fill_and_cashflow=(legs[:,:-1]-(held*price)).sum(axis=1)-
                                  (sp[:,:-1].sum(axis=1)-price[:,0]),
            transaction_fees=legs[:,-1]-sp[:,-1])
        residual=r-ref-sum(p.values())
        np.testing.assert_allclose(residual,0.,atol=4e-12,rtol=0.)
        p['unexplained_residual']=residual
        cash_memo=held[:,-1]*(price[:,-1]-price[:,0])
        daily.append(pd.DataFrame(dict(route=name,date=d,net_return=r,SPY_net_return=ref,**p,
           memo_cash_vs_SPY_not_additive=cash_memo,
           **{'actual_weight_'+a:held[:,j] for j,a in enumerate(ASSETS)},
           **{'actual_asset_return_'+a:legs[:,j] for j,a in enumerate(ASSETS)})))
        for label,(mask,_) in windows.items():
            y=years(d[mask])
            a,b=r[mask],ref[mask]
            change=cumulative(a)-cumulative(b)
            alpha=metrics.cagr(a,y)-metrics.cagr(b,y)
            mult=bridge_weights(b,a)
            components={k:float(val[mask]@mult) for k,val in p.items()}
            linked={k:alpha*val/change for k,val in components.items()}
            err=alpha-sum(linked.values())
            assert abs(err)<2e-12,(name,label,err)
            reports.append(dict(route=name,window=label,sessions=int(mask.sum()),strategy_cagr=metrics.cagr(a,y),
               spy_cagr=metrics.cagr(b,y),actual_cagr_difference=alpha,actual_cumulative_difference=change,
               daily_difference_uncompounded=float((a-b).sum()),compounding_interaction=change-(a-b).sum(),
               memo_cash_income_vs_SPY_not_additive=float(cash_memo[mask]@mult),
               bridge_residual_cagr=err,**{'cagr_'+k:v for k,v in linked.items()},
               **{'wealth_'+k:v for k,v in components.items()}))
    csv(out/'daily_return_bridge.csv.gz',pd.concat(daily,ignore_index=True))
    report=pd.DataFrame(reports)
    csv(out/'return_gap_attribution.csv',report)
    return report,anchors


def state_events(d,price):
    proxy=np.c_[price[:,0],price[:,1]*.6+price[:,2]*.4,price[:,3],price[:,4]]
    past=np.expm1(pd.DataFrame(np.log1p(proxy)).rolling(20).sum().to_numpy())
    bad=past<0.
    joint=(bad.sum(axis=1)>=3)
    active=pd.Series(joint).rolling(3).sum().eq(3).to_numpy()
    events=[]
    for i in np.flatnonzero(active):
        if events and i-events[-1][1]<=11:
            events[-1][1]=i
        else:
            events.append([i,i])
    return proxy,past,bad,events


def contribution_matrix(out,m,d,windows,anchors,price,cov,events,frozen):
    reports=[]
    local=[]
    regimes={k:v for k,v in windows.items() if k in STRESS or k=='全期'}
    individual=[metrics.risk_metrics(price[:,j],price[:,-1],years(d)) for j in range(len(ASSETS))]
    for name,(r,p,held,w) in anchors.items():
        risk,_=risk_contributions(w,cov)
        neg=np.minimum(r,0.)
        q=np.quantile(r,.05)
        spy_up=price[:,0]>0.
        n=len(r)
        wealth=np.cumprod(1.+r)
        dd=1.-wealth/np.maximum.accumulate(np.r_[1.,wealth])[1:]
        trough=int(dd.argmax())
        peak=int(np.argmax(np.r_[1.,wealth[:trough+1]]))
        mask=np.arange(n)
        stress=np.zeros(n,dtype=bool)
        for a,b in events:
            stress[a:b+1]=True
        danger=~np.isnan(neg)&(r<=q)
        mark_days=(mask>=peak)&(mask<=trough)
        dd_mult=np.r_[1.,np.cumprod(1.+r[mark_days][:-1])]
        dd_parts=p[mark_days].T@dd_mult
        np.testing.assert_allclose(dd_parts.sum(),-dd.max(),atol=2e-12,rtol=0.)
        accumulate=np.r_[1.,wealth[:-1]]
        p_y=wealth[-1]-1.
        cagr=metrics.cagr(r,years(d))
        corr=np.einsum('tij,tj->ti',cov,w)
        annual_diag=np.diagonal(cov,axis1=1,axis2=2)
        f,orders=frozen[name,10,'regular']
        positions=dict(zip(m.dates,range(len(m.dates)),strict=True))
        fills=orders[['shares_delta_'+a for a in ASSETS[:-1]]].to_numpy()*m.opens[orders.execution_date.map(positions)]
        costs=np.r_[np.abs(fills).sum(axis=0),np.abs(fills.sum(axis=1)).sum()]*.001
        np.testing.assert_allclose(costs.sum(),f.cost.sum(),atol=2e-7,rtol=0.)
        for j,a in enumerate(ASSETS):
            down=(p[:,j]*neg).mean()/(neg**2).mean()
            average=w[:,j].mean()
            before=risk[:,j].mean()
            tail=-p[danger,j].mean()
            crisis=float(p[stress,j].mean()) if stress.any() else 0.
            absolute=individual[j]
            reports.append(dict(route=name,asset=a,avg_capital=average,avg_forecast_euler=before,
                 absolute_asset_CAGR=absolute['cagr'],absolute_asset_annual_vol=absolute['volatility'],
                 absolute_asset_Sharpe=absolute['sharpe'],absolute_asset_ES95=absolute['daily_es95'],
                 additive_own_wealth_return=float(p[:,j]@accumulate),
                 additive_own_CAGR=float(cagr*(p[:,j]@accumulate)/p_y),
                 downside_variance_share=down,ES95_portfolio_tail_contribution=tail,max_drawdown_contribution=dd_parts[j],
                 independent_event_mean_daily_contribution=crisis,
                 SPY_up_opp_cost_daily=float(np.mean((held[:,j]*(price[:,j]-price[:,0]))[spy_up])),
                 rebalance_execution_cost_USD=costs[j],
                 net_mark_execution_deviation_daily=float((p[:,j]-held[:,j]*price[:,j]).mean()),
                 marginal_vol_before_trades=float(np.mean(corr[:,j]/np.sqrt(np.einsum('ti,ti->t',w,corr))*np.sqrt(252.))),
                 crisis_positive_windows=sum(p[regimes[t][0],j].sum()>0 for t in STRESS),
                 median_daily_forecast_own_vol=float(np.median(np.sqrt(annual_diag[:,j])*np.sqrt(252.)))))
        for j,a in enumerate(ASSETS):
            for donor in ('BIL','pro_rata'):
                if donor=='BIL' and a=='BIL':
                    continue
                exposure=held.copy()
                current=exposure[:,j].copy()
                group=([0,5] if j in EQ else [1,2] if j in (1,2) else [j])
                cap=(.50 if j in EQ else .65 if j in (1,2) else .30 if j in (3,4) else 1.)
                if donor=='BIL':
                    amount=np.minimum(np.minimum(.01,np.maximum(0.,cap-exposure[:,group].sum(axis=1))),exposure[:,-1])
                    exposure[:,-1]-=amount
                    exposure[:,j]+=amount
                else:
                    # Account for scaling already-held members of the receiving group.
                    asset_group=exposure[:,group].sum(axis=1)
                    other=np.maximum(1.-current,1e-12)
                    cap_ratio=np.divide((cap-asset_group)*other,np.maximum(1.-asset_group,1e-12))
                    amount=np.minimum(np.minimum(.01,np.maximum(0.,cap_ratio)),1.-current)
                    exposure*=1.-amount[:,None]/other[:,None]
                    exposure[:,j]=current+amount
                excess=np.einsum('ti,ti->t',exposure-held,price)
                alt=r+excess
                for label,(selected,_) in regimes.items():
                    ref=metrics.risk_metrics(r[selected],price[selected,-1],years(d[selected]))
                    est=metrics.risk_metrics(alt[selected],price[selected,-1],years(d[selected]))
                    local.append(dict(route=name,recipient=a,funding=donor,window=label,
                        effective_transfer_mean=amount[selected].mean(),nonzero_days=int((amount[selected]>1e-10).sum()),
                        delta_CAGR=est['cagr']-ref['cagr'],delta_MDD=est['max_drawdown']-ref['max_drawdown'],
                        delta_ES95=est['daily_es95']-ref['daily_es95'],delta_vol=est['volatility']-ref['volatility'],
                        scenario_cumulative_change=est['return_total']-ref['return_total'],
                        tradable=False))
    results=pd.DataFrame(reports)
    for k,g in results.groupby('route'):
        positive=(g.absolute_asset_CAGR>g.absolute_asset_CAGR.median())
        protective=(g.crisis_positive_windows>=4)&(g.ES95_portfolio_tail_contribution<=g.ES95_portfolio_tail_contribution.median())
        idx=g.index
        results.loc[idx,'efficiency_bucket']=np.select([positive&protective,positive,protective],
          ['高收益高分散','高收益高风险','低收益高保护'],default='低收益低保护')
        results.loc[idx[g.avg_capital.lt(1e-12)],'efficiency_bucket']='未持有'
    csv(out/'asset_risk_efficiency.csv',results)
    csv(out/'marginal_asset_contribution.csv',local)
    return results,pd.DataFrame(local)


def participation(out,m,d,windows,frozen,tested,anchors,price,cov,events,proxy,bad):
    selected=(*PROBE,'SPY10','QQQ10','SPY40',*MATCH)
    bench=metrics.returns(frozen['SPY',10,'regular'][0])
    monthly_key=d.str[:7]
    spmonthly=pd.Series(1.+bench).groupby(monthly_key).prod()-1.
    up=monthly_key.isin(spmonthly.index[spmonthly.gt(0.)]).to_numpy()
    dn=monthly_key.isin(spmonthly.index[spmonthly.lt(0.)]).to_numpy()
    intervals={'全期':np.ones(len(d),dtype=bool),'SPY上涨月':up,'SPY下跌月':dn}
    intervals.update({k:v[0] for k,v in windows.items() if k in (*PERIODS,*STRESS)})
    profiles=[]
    by_event=[]
    exposures={}
    union=frozen|tested
    for k in selected:
        f=union[k,10,'regular'][0]
        r,p,held,w=base_arrays(f)
        re,vol=risk_contributions(w,cov)
        eq=w[:,EQ].sum(axis=1)
        euler=re[:,EQ].sum(axis=1)
        exposures[k]=(r,p,eq,euler,vol)
        for nm,mask in intervals.items():
            u,l=captures(d[mask],r[mask],bench[mask])
            profiles.append(dict(route=k,window=nm,days=int(mask.sum()),average_stock_capital=eq[mask].mean(),
                average_stock_euler=euler[mask].mean(),average_cash=w[mask,-1].mean(),asset_beta_spy=np.cov(r[mask],bench[mask],ddof=1)[0,1]/np.var(bench[mask],ddof=1),
                up_capture=u,down_capture=l,mean_daily_strategy_return=r[mask].mean(),
                mean_daily_spy_return=bench[mask].mean(),
                geometric_sequence_return=cumulative(r[mask]) if nm not in ('SPY上涨月','SPY下跌月') else np.nan))
        for i,(a,b) in enumerate(events):
            previous=events[i-1][1]+1 if i else 0
            next_event=events[i+1][0] if i+1<len(events) else len(d)
            periods=[('before',max(a-21,previous),a),('during',a,b+1),('recovery',b+1,min(b+22,next_event))]
            for phase,lo,hi in periods:
                if hi<=lo:
                    continue
                sl=slice(lo,hi)
                strategies={j:metrics.returns(union[k,10,j][0]) for j in MODES}
                by_event.append(dict(route=k,event=i+1,phase=phase,start=d.iloc[lo],end=d.iloc[hi-1],
                      days=hi-lo,weight=eq[sl].mean(),weight_memo_full=eq.mean(),euler=euler[sl].mean(),
                      portfolio_forecast_vol=vol[sl].mean(),stock_return=cumulative(bench[sl]),strategy_return=cumulative(r[sl]),
                      fixed_spy10_return=cumulative(metrics.returns(frozen['SPY10',10,'regular'][0])[sl]),
                      fixed_qqq10_return=cumulative(metrics.returns(frozen['QQQ10',10,'regular'][0])[sl]),
                      excess_vs_A0=cumulative(r[sl])-cumulative(anchors['A0'][0][sl]),
                      original_minus_frozen_delay=cumulative(r[sl])-cumulative(strategies[MODES[1]][sl]),
                      original_minus_resize_delay=cumulative(r[sl])-cumulative(strategies[MODES[2]][sl])))
    csv(out/'equity_participation.csv',profiles)
    episode_phases=pd.DataFrame(by_event)
    csv(out/'equity_participation_events.csv',episode_phases)
    volatility=[]
    lagrows=[]
    est_proxies={k:m.returns[:,j] for k,j in zip(ASSETS[:-1],range(6),strict=True)}
    est_proxies['stock_mix']=m.returns[:,0]*.5+m.returns[:,5]*.5
    est_proxies['Treasury']=m.returns[:,1]*.6+m.returns[:,2]*.4
    for key,series in est_proxies.items():
        r=pd.Series(series)
        obs=r.rolling(21).std(ddof=1).shift(-20).iloc[m.start:].to_numpy()*np.sqrt(252.)
        prev21=r.rolling(21).std(ddof=1).shift(1).iloc[m.start:].to_numpy()*np.sqrt(252.)
        prev210=r.rolling(210).std(ddof=1).shift(1).iloc[m.start:].to_numpy()*np.sqrt(252.)
        volatility.append(pd.DataFrame(dict(asset=key,date=d,as_of_previous_close_210=prev210,
                          as_of_previous_close_21=prev21,next_21_realized_diagnostic=obs)))
        valid=np.isfinite(obs)
        disjoint=(np.arange(len(d))%21)==0
        for k,ok0 in [('full_daily',valid),('fixed_nonoverlap',valid&disjoint)]:
            for window,mask in [('全期',valid),*[(n,v[0]) for n,v in windows.items() if n in PERIODS]]:
                ok=ok0&mask
                lagrows.append(dict(asset=key,window=window,scope=k,observations=int(ok.sum()),effective_21_sessions=int(ok.sum()//21) if k=='full_daily' else int(ok.sum()),
                   bias_forecast_210=np.mean((prev210-obs)[ok]),bias_forecast_21=np.mean((prev21-obs)[ok]),
                   MAE_210=np.mean(np.abs((prev210-obs)[ok])),MAE_21=np.mean(np.abs((prev21-obs)[ok])),
                   RMSE_210=np.sqrt(np.mean((prev210-obs)[ok]**2)),RMSE_21=np.sqrt(np.mean((prev21-obs)[ok]**2))))
    v=pd.concat(volatility,ignore_index=True)
    csv(out/'risk_estimation_lag_daily.csv.gz',v)
    csv(out/'risk_estimation_lag.csv',lagrows)
    ep=[]
    pair_ix=[(0,1),(1,2),(2,3)]
    pmap={k:m for k,m in windows.items() if k in STRESS}
    event_sections=[(f'E{i+1:02d}',a,b,'independent-event') for i,(a,b) in enumerate(events)]
    event_sections += [(name,int(idx[0]),int(idx[-1]),'frozen-window') for name,(mask,_) in pmap.items()
                       for idx in [np.flatnonzero(mask)]]
    for name,a,b,scope in event_sections:
        sl=slice(a,b+1)
        base_sample=proxy[max(0,a-63):a]
        section_sample=proxy[sl]
        fresh_corr=np.corrcoef(section_sample,rowvar=False) if len(section_sample)>3 else np.full((4,4),np.nan)
        prior_corr=np.corrcoef(base_sample,rowvar=False) if len(base_sample)>3 else np.full((4,4),np.nan)
        for k in PROBE:
            r,p,eq,risk,vol=exposures[k]
            pnl=p[sl].T@np.r_[1.,np.cumprod(1.+r[sl][:-1])]
            actual=cumulative(r[sl])
            np.testing.assert_allclose(pnl.sum(),actual,atol=2e-12,rtol=0.)
            values=np.r_[1.,np.cumprod(1.+r[sl])]
            drawdown=float((1.-values/np.maximum.accumulate(values)).max())
            event_vol=float(r[sl].std(ddof=1)*np.sqrt(252.)) if b>a else np.nan
            inner=exposures[f'FC-{k}'][0]
            ep.append(dict(event=name,scope=scope,route=k,start=d.iloc[a],end=d.iloc[b],sessions=b-a+1,
                    stock_bond_joint_days=int((bad[sl,0]&bad[sl,1]).sum()),
                    bond_gold_joint_days=int((bad[sl,1]&bad[sl,2]).sum()),
                    gold_commodity_joint_days=int((bad[sl,2]&bad[sl,3]).sum()),
                    three_or_more_joint_days=int((bad[sl].sum(axis=1)>=3).sum()),
                    **{f'corr_prior_{name}':prior_corr[i,j] for (i,j),name in zip(pair_ix,('stock_bond','bond_gold','gold_commodity'),strict=True)},
                    **{f'corr_event_{name}':fresh_corr[i,j] for (i,j),name in zip(pair_ix,('stock_bond','bond_gold','gold_commodity'),strict=True)},
                    simultaneous_pnl_losses_mean=float((p[sl,:6]<0.).sum(axis=1).mean()),
                    portfolio_net_return=actual,local_drawdown=drawdown,
                    actual_stock_weight=eq[sl].mean(),actual_stock_euler=risk[sl].mean(),
                    forecast_portfolio_vol=vol[sl].mean(),realized_portfolio_vol=event_vol,
                    allocation_minus_cash_matched_static=actual-cumulative(inner[sl]),
                    frozen_share_delay_effect=cumulative(metrics.returns(frozen[k,10,MODES[1]][0])[sl])-actual,
                    resized_delay_effect=cumulative(metrics.returns(frozen[k,10,MODES[2]][0])[sl])-actual,
                    **{'pnl_'+n:v for n,v in zip(ASSETS+('fee',),pnl,strict=True)}))
    e=pd.DataFrame(ep)
    csv(out/'joint_risk_events.csv',e)
    return pd.DataFrame(profiles),episode_phases,pd.DataFrame(lagrows),e


def frontier_metrics(out,m,d,windows,frozen,structures,oracle,upper):
    rf=m.cash_returns[m.start:]
    merged=frozen|structures
    spy={b:metrics.returns(frozen['SPY',b,'regular'][0]) for b in COSTS}
    risk_matches=[]
    for cost in COSTS:
        for mode in MODES:
            entries={k:metrics.returns(f) for (k,b,e),(f,_) in merged.items() if (b,e)==(cost,mode)}
            floor=min(entries,key=lambda k:entries[k].std(ddof=1))
            for k,ret in entries.items():
                target,factor,_=metrics.match_scales(ret,entries[floor],rf)
                er=rf+factor*(ret-rf)
                match=er.std(ddof=1)-target
                assert abs(match)<1e-11
                risk_matches.append(dict(route=k,bps=cost,mode=mode,common_ann_vol=target*np.sqrt(252.),
                      remaining_vol_residual=match*np.sqrt(252.),BIL_scaling=factor,
                      raw_CAGR=metrics.cagr(ret,years(d)),equal_vol_CAGR=metrics.cagr(er,years(d)),
                      equal_vol_MDD=metrics.risk_metrics(er,rf,years(d))['max_drawdown'],risk_floor_route=floor))
    mix=pd.DataFrame(risk_matches)
    csv(out/'equal_risk_frontier.csv',mix)
    def build(pool,tradable):
        rows=[]
        for (k,b,mode),(f,o) in pool.items():
            r=metrics.returns(f)
            a=metrics.risk_metrics(r,rf,years(d))
            u,dn=captures(d,r,spy[b])
            w=f[['w_SPY','w_QQQ']].sum(axis=1)
            targets=o[['target_SPY','target_QQQ']].sum(axis=1)
            at_cap=bool(targets.max()<=STOCK_CAP+1e-10)
            strict_cap=bool(w.max()<=STOCK_CAP+1e-10)
            rows.append(dict(route=k,bps=b,mode=mode,layer='F2' if k in structures_routes else 'F1' if tradable else 'F3',
                      tradeable=tradable,control_only=k in MATCH or k.startswith(('CAP-','RC-')) or k in EXTERNAL,
                      **a,SPY_cagr=metrics.cagr(spy[b],years(d)),annual_turnover=f.turnover.sum()/years(d),
                      cumulative_fees=f.cost.sum(),upside_capture=u,downside_capture=dn,
                      avg_real_equity=w.mean(),avg_BIL=f.w_BIL.mean(),max_equity_mark=float(w.max()),max_equity_target=float(targets.max()),
                      over_cap_close_count=int(w.gt(STOCK_CAP+1e-10).sum()),stock_target_cap_pass=at_cap,
                      stock_close_cap_pass=strict_cap,within_drawdown_cap=bool(a['max_drawdown']<=DD_LIMIT+1e-10),
                      beats_net_SPY=bool(a['cagr']>metrics.cagr(spy[b],years(d)))))
        return pd.DataFrame(rows)
    structures_routes=set(k[0] for k in structures)
    f=build(merged,True)
    o=build(oracle,False)
    f['passes_joint_gate']=f.stock_target_cap_pass&f.within_drawdown_cap&f.beats_net_SPY
    f['passes_strict_mark_gate']=f.passes_joint_gate&f.stock_close_cap_pass
    f['frontier_under_target_caps']=False
    for (_,mode),z in f.groupby(['bps','mode']):
        z=z[z.stock_target_cap_pass&~z.control_only]
        for k,y in z.iterrows():
            dominates=(z.cagr.ge(y.cagr)&z.max_drawdown.le(y.max_drawdown)&
                      (z.cagr.gt(y.cagr)|z.max_drawdown.lt(y.max_drawdown))).any()
            f.loc[k,'frontier_under_target_caps']=not dominates
    o['passes_joint_gate']=o.stock_target_cap_pass&o.within_drawdown_cap&o.beats_net_SPY
    o['passes_strict_mark_gate']=o.passes_joint_gate&o.stock_close_cap_pass
    ideal=dict(route='O-PATH-ENVELOPE',layer='F3',tradeable=False,mode='daily-perfect-knowledge-no-fills',bps=0,
         stock_target_cap_pass=True,stock_close_cap_pass=np.nan,**metrics.risk_metrics(upper,rf,years(d)),
         SPY_cagr=metrics.cagr(spy[10],years(d)),assumptions='frictionless conditional close-return upper envelope. No tradable benchmark.')
    ideal.update(within_drawdown_cap=ideal['max_drawdown']<=DD_LIMIT,beats_net_SPY=ideal['cagr']>ideal['SPY_cagr'])
    ideal['passes_joint_gate']=ideal['within_drawdown_cap']&ideal['beats_net_SPY']
    o=pd.concat([o,pd.DataFrame([ideal])],ignore_index=True)
    csv(out/'executable_frontier.csv',f)
    csv(out/'oracle_frontier.csv',o)
    periods=[]
    for k in [*PROBE,'SPY','QQQ','SPY10','QQQ10','SPY40',*F2,*MATCH]:
        for b in COSTS:
            r=metrics.returns(merged[k,b,'regular'][0])
            for lab,(mask,_) in windows.items():
                rr=r[mask]
                sm=metrics.risk_metrics(rr,rf[mask],years(d[mask]))
                periods.append(dict(route=k,bps=b,window=lab,days=int(mask.sum()),**sm,
                     SPY_CAGR=metrics.cagr(spy[b][mask],years(d[mask]))))
    csv(out/'frontier_periods.csv',periods)
    return f,o,mix,merged


def uncertainty(out,m,d,combined):
    routes=[*PROBE[1:],'SPY10','QQQ10','SPY40',*F2]
    rf=m.cash_returns[m.start:]
    ys=years(d)
    output=[]
    for b,mode in [(10,'regular'),(5,'regular'),(20,'regular'),(10,MODES[1]),(10,MODES[2])]:
        ref=metrics.returns(combined['A0',b,mode][0])
        for name in routes:
            target=metrics.returns(combined[name,b,mode][0])
            _,a,z=metrics.match_scales(target,ref,rf)
            one,two=rf+a*(target-rf),rf+z*(ref-rf)
            scopes=[('pairwise_equal_risk',one,two)]
            if b==10 and mode=='regular':
                scopes.append(('original',target,ref))
            for scope,x,y in scopes:
                for block in (21,63,126):
                    detailed=(b==10 and mode=='regular' and block==63 and name in ('A4','A6','QQQ10','F2-MIX-50'))
                    stats=(paired_blocks(x,y,block,ys,details=True) if detailed else resampled_growth(x,y,block,ys))
                    n=len(routes)
                    for metric,draws in stats.items():
                        lo,hi=np.quantile(draws,[.025,.975])
                        family_low,family_high=np.quantile(draws,[.025/n,1.-.025/n])
                        output.append(dict(route=name,benchmark='A0',bps=b,mode=mode,scope=scope,metric=metric,
                             block=block,draws=len(draws),seed=SEED+block,effective_nonoverlap_blocks=len(rf)//block,
                             ci_low=lo,ci_high=hi,candidate_family_size=n,familywise_low=family_low,familywise_high=family_high,
                             draw_fraction_positive=float((np.asarray(draws)>0.).mean())))
    z=pd.DataFrame(output)
    csv(out/'bootstrap_uncertainty.csv',z)
    return z


def assess(out,gap,asset,marginal,profiles,events_by_asset,lag,joint,f,o,boot):
    main=f[f.bps.eq(10)&f['mode'].eq('regular')].set_index('route')
    fr=main[main.layer.eq('F2')&~main.control_only]
    external=main.loc['SPY']
    dd_bound=main[main.stock_target_cap_pass & main.within_drawdown_cap & ~main.control_only]
    strict=dd_bound[dd_bound.stock_close_cap_pass]
    best=dd_bound.cagr.idxmax()
    best_strict=strict.cagr.idxmax() if not strict.empty else None
    high=fr.cagr.idxmax()
    static=fr[fr.stock_target_cap_pass&fr.stock_close_cap_pass]
    best_static=static.cagr.idxmax()
    adopted_comparison=best_strict or best
    strict_detail=f'严格收盘上限与回撤同时成立的最高方案为 {best_strict}。' if best_strict else '严格收盘上限与回撤线同时成立的路径为空。'
    recovery=events_by_asset[events_by_asset.phase.eq('recovery')]
    before=events_by_asset[events_by_asset.phase.eq('before')]
    stage=pd.merge(before,recovery,on=['route','event'],suffixes=('_before','_after'))
    relapse=joint[joint.scope.eq('independent-event')]
    lost=relapse[relapse.route.eq('A0')&relapse.portfolio_net_return.lt(0.)]
    reversal=relapse[relapse.route.eq('A0')&relapse.corr_prior_stock_bond.lt(0.)&relapse.corr_event_stock_bond.gt(0.)]
    o10=o[o.bps.eq(10)&o['mode'].eq('regular')]
    active_oracles=o10[o10.passes_joint_gate]
    monthly_oracle_cost_passes=[dict(route=x.route,bps=int(x.bps),cagr=x.cagr,drawdown=x.max_drawdown)
                                for x in o[o.bps.isin(COSTS)&o['mode'].eq('regular')&o.passes_joint_gate].itertuples()]
    a4=gap[gap.route.eq('A4')&gap.window.eq('全期')].iloc[0]
    y=lag[lag.asset.eq('stock_mix')&lag.scope.eq('fixed_nonoverlap')&lag.window.eq('全期')].iloc[0]
    stock_rec=stage[stage.route.eq('A4')]
    cgroups=asset[(asset.route=='A4')&~asset.asset.isin(['SPY','QQQ'])].copy()
    cgroups['drawdown_loss']=-cgroups.max_drawdown_contribution
    cgroups=cgroups.sort_values('drawdown_loss',ascending=False)
    events=int(relapse[relapse.route.eq('A0')].event.nunique())
    stress_count=int(lost.event.nunique())
    years_count=pd.to_datetime(lost.start).dt.year.nunique()
    make_margin=lambda route,base:'+'+f'{(main.loc[route,"cagr"]-main.loc[base,"cagr"])*100:.2f}'
    ref=main.loc['A0']
    upper=o[o.route.eq('O-PATH-ENVELOPE')].iloc[0]
    compare=boot[boot.bps.eq(10)&boot['mode'].eq('regular')&boot.scope.eq('pairwise_equal_risk')&
                 boot.metric.eq('cagr_delta')&boot.block.eq(63)]
    claims={
      'H1':dict(verdict='SUPPORTED_PARTIAL',detail=f'A4 实际股票资金平均 {main.loc["A4","avg_real_equity"]:.2%}；固定增配 SPY 的原始年化较 A0 增加 {make_margin("SPY10","A0")} 个百分点，固定增配 QQQ 增加 {make_margin("QQQ10","A0")} 个百分点。持有不足解释较多缺口，固定增配依然留有差距。'),
      'H2':dict(verdict='MIXED',detail=f'A4 最大回撤中，主要非股票损失来自 {"、".join(cgroups.asset.head(3))}。分资产危机正贡献频次、ES贡献、资金来源不同的1pp诊断给出不同结论。单一全期机会成本无法支持撤除防御腿。'),
      'H3':dict(verdict='INSUFFICIENT_FOR_RECOVERY_MECHANISM',detail=f'股票组非重叠前瞻风险 RMSE，210日 {y.RMSE_210:.2%}，21日 {y.RMSE_21:.2%}。A4 在 {len(stock_rec)} 个可比较事件中，恢复阶段股票资金较事件前平均偏移 {(stock_rec.weight_after-stock_rec.weight_before).mean():+.2%}。估计误差和恢复参与有独立账本，尚无授权可交易恢复规则及其相对固定增配优势。'),
      'H4':dict(verdict='SUPPORTED_HISTORICALLY' if stress_count>=3 and years_count>=2 else 'PROVISIONAL',detail=f'事先定义识别到 {events} 个合并事件，其中 A0 亏损 {stress_count} 个，分布在 {years_count} 年。股票与国债事件样本相关性由负转正 {len(reversal)} 次。相关指标用于解释多腿损失，配置偏离、波动估计及可成交滞后分别列账。'),
      'H5':dict(verdict='EMPIRICAL_BOUNDARY' if not main.passes_joint_gate.any() else 'FIXED_FEASIBLE_PATH_FOUND',
                detail=f'冻结股票目标上限与回撤线下，最高年化 {best} {main.loc[best,"cagr"]:.2%}。{strict_detail} 目标和收盘均符合股票上限的最高收益 F2 为 {best_static}，年化 {static.loc[best_static,"cagr"]:.2%}、回撤 {static.loc[best_static,"max_drawdown"]:.2%}。结论限于固定结构与已见历史。')}
    priorities=[
      dict(rank=1,main=True,direction='战略股票资金与防御融资效率',verdict='RECOMMEND',
       explained_gap_pp=-100*a4.cagr_equity_funding_gap,
       illustrative_annual_upside_pp=100*(main.loc[adopted_comparison,'cagr']-ref.cagr),
       illustrative_drawdown_scope_pp=max(0.,100*(main.loc['A4','max_drawdown']-main.loc[adopted_comparison,'max_drawdown'])),
       independent_evidence='冻结SPY10与QQQ10、同现金和同股仓对照，有限固定F2。',
       independent_events=events,data='七资产冻结完整日线',execution='固定资本、资金来源、实际下一开盘与成本',
       complexity='低',overfit_risk='中，已见窗口需独立验证',prior_overlap='前序QQQ调参与久期优化无关；沿用固定对照。',
       caveat='尺度取已测目标上限与回撤合格点，标记严格上限是否同时成立；收益和回撤尺度分开读。'),
      dict(rank=2,main=False,direction='多腿共同风险及资金替代',verdict='PROVISIONAL',
       explained_gap_pp=np.nan,illustrative_annual_upside_pp=float((o10.cagr.max()-ref.cagr)*100),
       illustrative_drawdown_scope_pp=max(0.,100*(ref.max_drawdown-o10.max_drawdown.min())),
       independent_evidence='同步跌压事件与固定持仓贡献，月度Oracle展示空间，不能执行。',
       independent_events=stress_count,data='价格完整，无可验证独立宏观预警',execution='需要独立前瞻识别才能行动',
       complexity='中',overfit_risk='高，尤其是围绕2022选择规则',prior_overlap='避免重启R2保护恢复和动态金债。',
       caveat='两个Oracle尺度取极值，可能来自不同反事实路径。'),
      dict(rank=3,main=False,direction='危机后风险平价恢复时钟',verdict='INSUFFICIENT',explained_gap_pp=np.nan,
       illustrative_annual_upside_pp=np.nan,illustrative_drawdown_scope_pp=np.nan,
       independent_evidence='预测误差、恢复期参与与固定增股并列；无独立因果对照。',independent_events=len(stock_rec),
       data='价格可用，恢复期有效样本有限',execution='未研究可交易策略',complexity='中',
       overfit_risk='高',prior_overlap='R3为诊断，不能重启R2方案。',caveat='暂无独立收益边界。')]
    csv(out/'research_priority_matrix.csv',priorities)
    result=dict(decision='NO_PROMOTION',main_candidate=None,next_task=None,H1_H5=claims,
        baseline=ref.name,baseline_cagr=ref.cagr,baseline_drawdown=ref.max_drawdown,SPY_cagr=external.cagr,
        drawdown_target=DD_LIMIT,stock_target_cap=STOCK_CAP,
        completed_fixed_cases=int(len(main)),F2_cases=int(len(fr)),F2_strict_close_cap_cases=int(len(static)),
        F2_best_raw=dict(route=high,cagr=fr.loc[high,'cagr'],drawdown=fr.loc[high,'max_drawdown']),
        F2_best_both_equity_caps=dict(route=best_static,cagr=static.loc[best_static,'cagr'],drawdown=static.loc[best_static,'max_drawdown']),
        best_under_target_cap=dict(route=best,cagr=main.loc[best,'cagr'],drawdown=main.loc[best,'max_drawdown']),
        best_under_strict_close_cap=dict(route=best_strict,cagr=main.loc[best_strict,'cagr'],drawdown=main.loc[best_strict,'max_drawdown']) if best_strict else None,
        executable_joint_passes=list(main[main.passes_joint_gate].index),oracle_monthly_joint_passes=active_oracles.route.to_list(),
        oracle_joint_passes_by_cost=monthly_oracle_cost_passes,
        optimistic_daily_CAGR=upper.cagr,optimistic_daily_MDD=upper.max_drawdown,oracle_eligible=False,
        return_gap_to_SPY=external.cagr-main.loc[adopted_comparison,'cagr'],
        annual_cost_or_carry_budget_to_keep_lead=max(0.,main.loc[adopted_comparison,'cagr']-external.cagr),
        a4_required_annual_lift=external.cagr-main.loc['A4','cagr'],a4_required_MDD_cut=max(0.,main.loc['A4','max_drawdown']-DD_LIMIT),
        independent_joint_events=events,A0_loss_events=stress_count,equity_lag_obs=int(y.observations),
        familywise_63_intervals_positive=int(compare.familywise_low.gt(0.).sum()),
        recommended_direction=priorities[0]['direction'],automatic_planning_handoff=False,
        interpretation='有限固定集合的已见历史可行性。Oracle只估条件上界，给定滚动约束和信息集以外的全局最优不可识别。')
    js(out/'feasibility_verdict.json',result)
    return result


def study(out,m,replayed,tested,oracle,upper,detail,guard,spec):
    d,windows=slices(m)
    raw=np.c_[m.returns,m.cash_returns]
    price=raw[m.start:]
    caps=np.stack([pipe_a.estimate(raw,t) for t in range(m.start,len(m.dates))])
    events=state_events(d,price)
    gap,anchors=wealth_bridge(out,m,replayed,detail,guard,d,windows,price)
    asset,local=contribution_matrix(out,m,d,windows,anchors,price,caps,events[-1],replayed)
    p,e,l,j=participation(out,m,d,windows,replayed,tested,anchors,price,caps,events[-1],events[0],events[2])
    f,o,q,joined=frontier_metrics(out,m,d,windows,replayed,tested,oracle,upper)
    bootstrap=uncertainty(out,m,d,joined)
    result=assess(out,gap,asset,local,p,e,l,j,f,o,bootstrap)
    print('M1–M6 completed',result['executable_joint_passes'],result['oracle_monthly_joint_passes'],flush=True)
    from tools.market import all_weather_awx2_report as report
    report.render(out,result)
