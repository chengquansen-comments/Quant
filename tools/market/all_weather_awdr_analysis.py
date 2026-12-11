"""Audited comparative metrics and finite-family inference for AW-DR."""
import json

import numpy as np
import pandas as pd

from tools.market.all_weather_awdr import ASSETS,CALMAR,COSTS,DD,EQ,FIXED,IDS,MATCH,MODES,NEIGHBORS,PRIMARY,REUSED,SIMPLE,WF,X2,X2_PIN
from tools.market.all_weather_awx1_analysis import resampled_growth
from tools.market.all_weather_awx2_analysis import base_arrays,bridge_weights
from tools.market.all_weather_dest1_analysis import PERIODS,STRESS,captures,paired_blocks,slices
from tools.market.all_weather_stage1r import csv,js,years
from tools.market.all_weather_v21 import engine,metrics


WEIGHTS=['w_'+a for a in ASSETS]
ALLOWED_FAMILY=(*PRIMARY,WF)


def snapshots(out,m,paths,labels,cov,d,windows):
    rf=m.cash_returns[m.start:]
    raw={k:metrics.returns(v[0]) for k,v in paths.items()}
    benchmark={b:raw['SPY',b,'regular'] for b in COSTS}
    pairs=[]
    measures=[]
    checks=[]
    for (k,b,e),(f,o,res) in paths.items():
        r=raw[k,b,e]
        spy=benchmark[b]
        w=f[WEIGHTS].to_numpy()
        group=w[:,EQ].sum(axis=1)
        signed=w*np.einsum('nij,nj->ni',cov,w)
        total=signed.sum(axis=1)
        equity_risk=signed[:,EQ].sum(axis=1)/total
        target=o.target_SPY+o.target_QQQ
        downside=(r<rf)
        assert res<1e-7
        checks.append(dict(route=k,bps=b,mode=e,sessions=len(f),executions=len(o),max_funding_error=res,
                  minimum_reserve_usd=f.cash.min(),fees=f.cost.sum(),
                  max_equity_order=target.max(),max_equity_on_close=group.max(),stock_orders_over65=int(target.gt(.6500000001).sum()),
                  stock_closes_over65=int((group>.6500000001).sum())))
        _,scale,base_scale=metrics.match_scales(r,raw['A0',b,e],rf)
        eq=rf+scale*(r-rf)
        ebase=rf+base_scale*(raw['A0',b,e]-rf)
        es=metrics.risk_metrics(eq,rf,years(d))
        ref=metrics.risk_metrics(ebase,rf,years(d))
        pairs.append(dict(route=k,bps=b,mode=e,capital_scalar=scale,baseline_scalar=base_scale,
                realized_vol=es['volatility'],volatility_residual=es['volatility']-ref['volatility'],
                equal_CAGR=es['cagr'],equal_MDD=es['max_drawdown'],equal_delta_CAGR=es['cagr']-ref['cagr']))
        assert abs(es['volatility']-ref['volatility'])<3e-11
        for label,(mask,_) in windows.items():
            if label!='全期' and (e!='regular' or b!=10):
                continue
            a=metrics.risk_metrics(r[mask],rf[mask],years(d[mask]))
            u,l=captures(d[mask],r[mask],spy[mask])
            beta=np.cov(r[mask]-rf[mask],spy[mask]-rf[mask],ddof=1)[0,1]/np.var(spy[mask]-rf[mask],ddof=1)
            measures.append(dict(route=k,version=IDS.get(k,'X1 frozen original'),family=labels[k],bps=b,mode=e,
                 window=label,sessions=int(mask.sum()),**a,up_capture=u,down_capture=l,spy_beta=beta,
                 annual_turnover=f.turnover[mask].sum()/years(d[mask]),fees=f.cost[mask].sum(),
                 stock_weight=group[mask].mean(),stock_euler=equity_risk[mask].mean(),BIL=w[mask,-1].mean(),
                 max_order_equity=target.max(),max_real_equity=group[mask].max(),
                 cumulative_downside_days=int(downside[mask].sum())))
    f=pd.DataFrame(measures)
    match=pd.DataFrame(pairs)
    csv(out/'strategy_comparison.csv',f)
    csv(out/'equal_vol_comparison.csv',match)
    csv(out/'ledger_checks.csv',checks)
    return raw,f,match


def matching(out,summary,recipes):
    base=summary.query('window=="全期" and bps==10 and mode=="regular"').set_index('route')
    mapping=dict(CAPITAL='stock_weight',BETA='spy_beta',VOL='volatility',EULER='stock_euler')
    conclusions=[]
    for row in recipes:
        a=base.loc[row['matched_to']]
        c=base.loc[row['route']]
        k=mapping[row['metric']]
        conclusions.append(dict(**row,actual_goal=a[k],actual_match=c[k],actual_residual=c[k]-a[k],
             candidate_CAGR=a.cagr,matched_CAGR=c.cagr,candidate_MDD=a.max_drawdown,matched_MDD=c.max_drawdown,
             beta_difference=a.spy_beta-c.spy_beta,volatility_difference=a.volatility-c.volatility,
             BIL_difference=a.BIL-c.BIL,paired_stock_euler_difference=a.stock_euler-c.stock_euler))
    data=pd.DataFrame(conclusions)
    csv(out/'matched_static_controls.csv',data)
    return data


def exact_links(out,m,d,windows,paths):
    cash=m.cash_returns[m.start:]
    prices=np.c_[m.returns[m.start:],cash]
    details=[]
    ledgers=[]
    pairs=[(k,'A0') for k in (*FIXED,WF)]
    pairs.extend([(k,'M-'+k+'-CAPITAL') for k in PRIMARY])
    pairs.extend([('CAP55','EQ-C55'),('CAP55','EQ-B55')])
    for k,base in pairs:
        r,at,w,actual=base_arrays(paths[k,10,'regular'][0])
        rb,control,wb,ab=base_arrays(paths[base,10,'regular'][0])
        change=w-wb
        active=change[:,EQ].sum(axis=1)
        uplifts=dict(equity_capital=active*(prices[:,0]-cash),
            QQQ_within_equity=change[:,5]*(prices[:,5]-prices[:,0]),
            **{'defensive_'+a:change[:,i]*(prices[:,i]-cash) for i,a in enumerate(ASSETS) if i in (1,2,3,4)},
            open_and_reserve=(at[:,:-1]-control[:,:-1]-(change*prices)).sum(axis=1),
            fees=at[:,-1]-control[:,-1])
        rem=r-rb-sum(uplifts.values())
        np.testing.assert_allclose(rem,0.,atol=3e-12,rtol=0.)
        uplifts['unexplained']=rem
        if k in (*PRIMARY,WF):
            ledgers.append(pd.DataFrame(dict(route=k,reference=base,date=d,return_route=r,return_ref=rb,**uplifts)))
        for k_window,(mask,_) in windows.items():
            v,a=r[mask],rb[mask]
            link=bridge_weights(a,v)
            cs,bs=np.prod(1.+v),np.prod(1.+a)
            actual_diff=cs-bs
            alpha=metrics.cagr(v,years(d[mask]))-metrics.cagr(a,years(d[mask]))
            linked={x:float(p[mask]@link) for x,p in uplifts.items()}
            err=actual_diff-sum(linked.values())
            assert abs(err)<4e-11
            calc={k:alpha*value/actual_diff for k,value in linked.items()} if abs(actual_diff)>1e-14 else linked
            tail=v<=np.quantile(v,.05)
            details.append(dict(route=k,reference=base,window=k_window,net_wealth_increment=actual_diff,net_CAGR_increment=alpha,
                  arithmetic_daily_delta=(v-a).sum(),compound_adjustment=actual_diff-(v-a).sum(),risk_tail_ES95=-v[tail].mean(),
                  tail_differential_TLT=float((at[mask,1]-control[mask,1])[tail].mean()),
                  tail_differential_IEF=float((at[mask,2]-control[mask,2])[tail].mean()),
                  tail_differential_GLD=float((at[mask,3]-control[mask,3])[tail].mean()),
                  reconciliation_residual=err,**{'CAGR_'+k0:v0 for k0,v0 in calc.items()},
                  **{'linked_'+k0:v0 for k0,v0 in linked.items()}))
    f=pd.DataFrame(details)
    csv(out/'attribution_matrix.csv',f)
    csv(out/'daily_attribution_bridge.csv.gz',pd.concat(ledgers,ignore_index=True))
    return f


def tests(out,m,d,windows,raw):
    rfr=m.cash_returns[m.start:]
    z=[]
    expanded=[]
    def ci(name,ref,k,b,e,block,scope,both=False):
        a=raw[name,b,e]
        r=raw[ref,b,e]
        if scope=='equal_vol':
            _,l,h=metrics.match_scales(a,r,rfr)
            a=rfr+l*(a-rfr)
            r=rfr+h*(r-rfr)
        sampled=paired_blocks(a,r,block,years(d),details=True) if both else resampled_growth(a,r,block,years(d))
        for key,v in sampled.items():
            lo,hi=np.quantile(v,[.025,.975])
            flo,fhi=np.quantile(v,[.025/k,1.-.025/k])
            z.append(dict(route=name,reference=ref,bps=b,mode=e,scope=scope,metric=key,block=block,draws=len(v),
                    nonoverlap_count=len(d)//block,ci_low=lo,ci_high=hi,conservative_family_size=k,
                    familywise_low=flo,familywise_high=fhi))
    for name in ALLOWED_FAMILY:
        count=len(ALLOWED_FAMILY)
        for b,e in [(10,'regular'),(20,'regular'),(5,'regular'),(10,MODES[1]),(10,MODES[2])]:
            for block in (21,63,126):
                ci(name,'A0',count,b,e,block,'original',both=(b,e,block)==(10,'regular',63))
                if b==10 and e=='regular':
                    ci(name,'A0',count,b,e,block,'equal_vol')
        if name in PRIMARY:
            for key in MATCH:
                ci(name,f'M-{name}-{key}',len(PRIMARY)*len(MATCH),10,'regular',63,'original')
    for k in (*FIXED,WF):
        a=raw[k,10,'regular']
        q=raw['A0',10,'regular']
        delta=np.log1p(a)-np.log1p(q)
        for kind,names in [('year',[k for k,m in windows.items() if m[1]=='calendar_year']),('event',STRESS)]:
            largest=max(names,key=lambda n:delta[windows[n][0]].sum())
            for n in names:
                rem=windows[n][0]
                left=~rem
                age=years(d)*left.mean()
                expanded.append(dict(route=k,kind=kind,excluded=n,has_largest_log_contribution=n==largest,
                     removed_days=int(rem.sum()),paired_removed_log_contribution=delta[rem].sum(),
                     remaining_CAGR_difference=metrics.cagr(a[left],age)-metrics.cagr(q[left],age),
                     method='fixed exposures, leave-out accounting only; no spliced drawdown'))
    boot=pd.DataFrame(z)
    hold=pd.DataFrame(expanded)
    csv(out/'bootstrap_uncertainty.csv',boot)
    csv(out/'contribution_leaveouts.csv',hold)
    return boot,hold


def frontiers(out,scores):
    f=scores.query('window=="全期" and bps==10 and mode=="regular"').copy()
    f['source_scope']='DR replay or fresh frozen structure'
    previous=pd.read_csv(X2/'executable_frontier.csv').query('bps==10 and mode=="regular"').copy()
    previous=previous[~previous.route.isin(f.route)&~previous.route.str.startswith(('CAP-','RC-'))]
    previous['source_scope']='X2 immutable metrics reused'
    f=pd.concat([f,previous],ignore_index=True)
    f['non_dominated']=False
    f['historical_dd_pass']=f.max_drawdown.le(DD)
    trusted=f[~f.family.fillna('').eq('HISTORICALLY_MATCHED_STATIC')]
    for i,a in trusted.iterrows():
        f.loc[i,'non_dominated']=not bool((trusted.cagr.ge(a.cagr)&trusted.max_drawdown.le(a.max_drawdown)&
                            (trusted.cagr.gt(a.cagr)|trusted.max_drawdown.lt(a.max_drawdown))).any())
    csv(out/'historical_frontier.csv',f)
    oracle=pd.read_csv(X2/'oracle_frontier.csv')
    oracle['source_commit']=X2_PIN
    oracle['eligibility']='prior X2 future-information or frictionless envelope. Never eligible.'
    csv(out/'oracle_frontier_reused.csv',oracle)
    csv(out/'walk_forward_frontier.csv',f[f.route.isin(('A0',WF))])
    return f,oracle


def verdict(out,scores,boot,leave):
    f=scores.set_index(['route','bps','mode','window'])
    b=f.loc[('A0',10,'regular','全期')]
    spy=f.loc[('SPY',10,'regular','全期')]
    decisions={}
    a0_20=f.loc[('A0',20,'regular','全期'),'cagr']
    for k in (*FIXED,WF):
        row=f.loc[(k,10,'regular','全期')]
        original=f.loc[(k,20,'regular','全期')]
        prospective=k in ALLOWED_FAMILY
        robust={}
        if prospective:
            robust=dict(cost20=bool(original.cagr>a0_20),
                two_folds=sum(f.loc[(k,10,'regular',n),'cagr']>f.loc[('A0',10,'regular',n),'cagr'] for n in PERIODS)>=2,
                maximum_year_and_event_leaveout=bool((leave[leave.route.eq(k)&leave.has_largest_log_contribution].remaining_CAGR_difference>0.).all()),
                execution_delays=all(f.loc[(k,10,e,'全期'),'cagr']>f.loc[('A0',10,e,'全期'),'cagr'] for e in MODES[1:]),
                ES95=bool(row.daily_es95<=b.daily_es95*1.05),
                month_mid_order_cap=bool(row.max_order_equity<=.6500000001))
            if k in PRIMARY:
                near=[f.loc[(x,10,'regular','全期'),'cagr']-b.cagr for x in NEIGHBORS[k]]
                robust['nearby_parameters']=bool(min(near)>=-.0015 and max(near)>0.)
            fixed=boot[boot.route.eq(k)&boot.bps.eq(10)&boot['mode'].eq('regular')&boot.block.eq(63)&
                       boot.scope.eq('original')&boot.metric.eq('cagr_delta')].iloc[0]
            robust['paired_adjusted_interval']=bool(fixed.familywise_low>0.)
            interval=[fixed.ci_low,fixed.ci_high]
            adjusted=[fixed.familywise_low,fixed.familywise_high]
        else:
            interval=adjusted=None
        goal=bool(row.cagr>=spy.cagr and row.max_drawdown<=DD and row.calmar>=CALMAR)
        stage=bool(row.cagr>b.cagr and row.max_drawdown<=DD and prospective and all(robust.values()))
        state='FINAL_HISTORY_PASS' if stage and goal else 'STAGE_SUPPORTED' if stage else 'SENSITIVITY_ONLY' if not prospective else 'FAIL'
        if prospective and not robust['paired_adjusted_interval'] and all(v for n,v in robust.items() if n!='paired_adjusted_interval') and row.cagr>b.cagr and row.max_drawdown<=DD:
            state='PROVISIONAL'
        decisions[k]=dict(status=state,observed_final_threshold=goal,net_cagr=row.cagr,max_drawdown=row.max_drawdown,
                  delta_to_baseline=row.cagr-b.cagr,ES95=row.daily_es95,calmar=row.calmar,CAGR_gap_to_SPY=spy.cagr-row.cagr,
                  beta_spy=row.spy_beta,observed_max_order_stock=row.max_order_equity,observed_max_close_stock=row.max_real_equity,
                  reference_ci63=interval,adjusted_ci63=adjusted,robustness=robust)
    strategy=scores[scores.bps.eq(10)&scores['mode'].eq('regular')&scores.window.eq('全期')&
        scores.route.isin((*REUSED,*FIXED,WF))&scores.max_drawdown.le(DD)]
    best=strategy.loc[strategy.cagr.idxmax()]
    research_only=scores[scores.bps.eq(10)&scores['mode'].eq('regular')&scores.window.eq('全期')&scores.route.isin(FIXED)]
    high=research_only.loc[research_only.cagr.idxmax()]
    passed=[k for k,v in decisions.items() if v['status'] in ('STAGE_SUPPORTED','FINAL_HISTORY_PASS')]
    report=dict(research_version='AW-DR@1.0.0',candidates=decisions,SPY_net_CAGR=spy.cagr,
        validated_baseline_CAGR=b.cagr,validated_baseline_MDD=b.max_drawdown,baseline_es95=b.daily_es95,
        best_under_drawdown=dict(route=best.route,cagr=best.cagr,mdd=best.max_drawdown,CAGR_shortfall=spy.cagr-best.cagr),
        best_new_unconstrained=dict(route=high.route,cagr=high.cagr,mdd=high.max_drawdown,above_cap=high.max_drawdown>DD),
        final_pass=[k for k,v in decisions.items() if v['status']=='FINAL_HISTORY_PASS'],stage_pass=passed,
        main_candidate=max(passed,key=lambda k:decisions[k]['net_cagr']) if passed else None,
        next_stage_executed=False,walkforward_diagnostic=True)
    js(out/'verdict.json',report)
    return report


def run(out,m,paths,labels,recipes,cov,spec):
    d,windows=slices(m)
    raw,f,matches=snapshots(out,m,paths,labels,cov,d,windows)
    matched=matching(out,f,recipes)
    contrib=exact_links(out,m,d,windows,paths)
    boot,leave=tests(out,m,d,windows,raw)
    historic,oracle=frontiers(out,f)
    z=verdict(out,f,boot,leave)
    nav=[]
    positions=[]
    for (k,b,mode),(s,_,_) in paths.items():
        nav.append(s[['date','nav','cost','turnover']].assign(route=k,bps=b,mode=mode))
        if b==10 and mode=='regular':
            positions.append(s[['date','nav','cost','turnover','cash','reserve_pnl',*WEIGHTS,
                               *['pnl_'+a for a in ASSETS[:-1]]]].assign(route=k))
    csv(out/'daily_nav_all.csv.gz',pd.concat(nav,ignore_index=True))
    csv(out/'daily_positions_10bp.csv.gz',pd.concat(positions,ignore_index=True))
    js(out/'data_manifest.json',dict(X1='cd8e2be4ddf7e458e1cfa70bc4c7f878a059c1be',X2=X2_PIN,
        X1_manifest_sha=x2sha('x1-qqq'),X2_manifest_sha=x2sha('x2-feasibility'),
        trading_days=len(d),historical_visibility='frozen past replay only',source_pinned=True,new_market_download=False))
    print('DR-0/DR-1 complete',z['main_candidate'],z['best_under_drawdown'],flush=True)
    from tools.market import all_weather_awdr_report as report
    report.render(out,z)


def x2sha(name):
    from tools.market.all_weather_awdr import X1
    from tools.market.all_weather_stage1r import sha
    return sha((X1.parent/name)/'manifest.sha256.json')
