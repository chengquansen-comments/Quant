"""RR-2A equal-risk skill checks, chronological diagnostics and accounting."""
import numpy as np
import pandas as pd

from tools.market import all_weather_rr2a as rr
from tools.market.all_weather_dest1_analysis import paired_blocks
from tools.market.all_weather_stage1r import csv,js,s,years
from tools.market.all_weather_v21 import engine,metrics,pipe_a


ASSETS=rr.ASSETS
FOLDS=('早段','中段','后段')
STRESS=tuple(k for k in s.old.WINDOWS if k not in ('全期',*FOLDS))
I=np.sqrt(252.)


def signal_windows(d):
    result={k:d.between(*edge).to_numpy() for k,edge in s.old.WINDOWS.items()}
    for y in d.str[:4].unique():
        result[y]=d.str.startswith(y).to_numpy()
    return result


def serialize(out,m,ledgers,orders):
    keep=['date','nav','cash','signal_date','cost','turnover','reserve_pnl',*['w_'+a for a in ASSETS]]
    outnav,outorders=[],[]
    for (key,bps,scope,mode),r in ledgers.items():
        sc=dict(route=key,bps=bps,tier=scope,mode=mode)
        outnav.append(r[keep].assign(daily_return=metrics.returns(r),**sc))
        outorders.extend({**v,**sc} for v in orders[key,bps,scope,mode])
    csv(out/'daily_nav_and_holdings.csv.gz',pd.concat(outnav,ignore_index=True))
    csv(out/'orders_and_fees.csv.gz',outorders)


def equal_vol(m,raw):
    cash=m.cash_returns[m.start:]
    result={}
    report=[]
    keys={(k[1],k[2],k[3]) for k in raw}
    for cohort in sorted(keys):
        paths={k:v for k,v in raw.items() if k[1:]==cohort}
        eligible={k:v for k,v in paths.items() if not k[0].endswith('-N')}
        low=min(eligible,key=lambda k:eligible[k].std(ddof=1))
        bound=eligible[low].std(ddof=1)*I
        for k,r in paths.items():
            matched=metrics.match_scales(r,eligible[low],cash)[1]
            adjusted=cash+matched*(r-cash)
            actual=adjusted.std(ddof=1)*I
            feasible=abs(actual-bound)<1e-10
            result[k]=adjusted if feasible else None
            key,bps,scope,mode=k
            report.append(dict(route=key,bps=bps,tier=scope,mode=mode,low_vol_control=low[0],k=matched,
                        original_volatility=r.std(ddof=1)*I,common_volatility=bound,matched_volatility=actual,
                        residual_bp=(actual-bound)*10000.,feasible=bool(feasible)))
    return result,pd.DataFrame(report)


def point_metrics(out,m,ledger,raw,eq,windows):
    dates=pd.Series(m.dates[m.start:])
    cash=m.cash_returns[m.start:]
    output,roll=[],[]
    for k,r in raw.items():
        f=ledger[k]
        spot=raw[k[0],k[1],k[2],k[3]]
        spy=raw['SPY',k[1],'Raw','regular']
        for scope,stream in [('original',spot),('BIL_equal',eq[k])]:
            if stream is None:
                continue
            for name,ok in windows.items():
                z=f[ok]
                cal=years(dates[ok])
                metrics0=metrics.risk_metrics(stream[ok],cash[ok],cal)
                monthly=pd.Series(1.+stream[ok],index=pd.PeriodIndex(dates[ok],freq='M')).groupby(level=0).prod()-1.
                ann=pd.Series(1.+stream[ok],index=dates[ok].str[:4]).groupby(level=0).prod()-1.
                downside=np.sqrt(np.mean(np.minimum(stream[ok]-cash[ok],0.)**2))*I
                output.append(dict(route=k[0],bps=k[1],tier=k[2],mode=k[3],scope=scope,window=name,
                     start=z.date.iloc[0],end=z.date.iloc[-1],n=len(z),**metrics0,
                     downside_volatility=downside,worst_month=monthly.min(),worst_year=ann.min(),
                     SPY_return_gap=metrics0['cagr']-metrics.cagr(spy[ok],cal),
                     ledger_annual_turnover=z.turnover.sum()/cal,ledger_total_fees=z.cost.sum(),
                     avg_weight_concentration=(z[['w_'+a for a in ASSETS]]**2).sum(axis=1).mean(),
                     extreme_weight_change_days=(z[['w_'+a for a in ASSETS]].diff().abs().sum(axis=1)>.20).sum(),
                     **{'avg_'+a:z['w_'+a].mean() for a in ASSETS}))
        if k in [(c,10,'Raw','regular') for c in (*rr.MAIN,*rr.SIMPLE,'SPY')]:
            logs=pd.Series(np.log1p(raw[k]))
            for days in (252,756):
                r=logs.rolling(days).sum()
                vol=pd.Series(raw[k]).rolling(days).std()*I
                roll.append(pd.DataFrame(dict(route=k[0],date=dates,lookback=days,rolling_total=np.expm1(r),
                    rolling_cagr=np.expm1(r*252./days),rolling_volatility=vol)))
    df=pd.DataFrame(output)
    csv(out/'backtest_comparison.csv',df)
    csv(out/'rolling_metrics.csv.gz',pd.concat(roll,ignore_index=True))
    csv(out/'stress_and_fold_comparison.csv',df[df.window.isin((*FOLDS,*STRESS))])
    return df


def return_targets(out,m,raw):
    cash=m.cash_returns[m.start:]
    span=years(pd.Series(m.dates[m.start:]))
    rows=[]
    for bps in rr.FEES:
        for ref in ('A0','SPY'):
            goal=metrics.cagr(raw[ref,bps,'Raw','regular'],span)
            for key in (*rr.MAIN,*rr.SIMPLE,'SPY'):
                x=raw[key,bps,'Raw','regular']
                use=metrics.cagr(x,span)>=goal-1e-12>=metrics.cagr(cash,span)
                row=dict(route=key,benchmark=ref,bps=bps,goal_CAGR=goal,reachable_without_leverage=bool(use),
                         original_CAGR=metrics.cagr(x,span))
                if use:
                    lo,hi=0.,1.
                    for _ in range(44):
                        mid=(lo+hi)/2.
                        if metrics.cagr(cash+mid*(x-cash),span)<goal:
                            lo=mid
                        else:
                            hi=mid
                    k=(lo+hi)/2.
                    g=metrics.risk_metrics(cash+k*(x-cash),cash,span)
                    row.update(k=k,CAGR_residual=g['cagr']-goal,MDD=g['max_drawdown'],
                               ES95=g['daily_es95'],volatility=g['volatility'])
                rows.append(row)
    csv(out/'same_return_diagnostics.csv',rows)


def risk_predictions(out,m,f,config):
    daily=[]
    common=[]
    data=np.c_[m.returns,m.cash_returns]
    short=np.minimum(m.returns-m.cash_returns[:,None],0.)
    h=21
    starts=range(m.start,len(m.dates))
    reference=f['A0',10,'Raw','regular'][['w_'+a for a in ASSETS]].to_numpy()
    def row_for(k,t,j,w,model,real,key):
        mod=model@w
        var=w@mod
        pred=np.sqrt(var)*I
        actual=np.sqrt(w@real@w)*I if real is not None else None
        cot=w*mod/var
        return dict(route=k,date=m.dates[t],label_date=m.dates[t+h] if real is not None else None,
                    weighting=key,measure=j,forecast_risk=pred,realized_risk=actual,
                    error=pred-actual if actual is not None else None,
                    QLIKE=((actual/pred)**2-np.log((actual/pred)**2)-1.) if actual is not None and actual>0 else None,
                    **{'risk_share_'+a:v for a,v in zip(ASSETS,cot,strict=True)})
    holdings={k:f[k,10,'Raw','regular'][['w_'+a for a in ASSETS]].to_numpy() for k in rr.MAIN}
    for i,t in enumerate(starts):
        standard=pipe_a.estimate(data,t)
        real=np.cov(data[t+1:t+h+1],rowvar=False) if t+h<len(m.dates) else None
        tail=short[t+1:t+h+1] if real is not None else None
        co=tail.T@tail/len(tail) if tail is not None else None
        for k in rr.MAIN:
            kw=holdings[k][i]
            model=config[k]
            est=rr.covariance(m,t,model['method'],model['parameter'])
            # The traded risky sleeves supply the model; the ordinary audit includes BIL separately.
            down=model['method']=='downside'
            embed=np.zeros((6,6))
            embed[:5,:5]=est
            truth=np.zeros((6,6)) if real is not None else None
            if truth is not None:
                truth[:5,:5]=co if down else real[:5,:5]
            for weight,key in [(kw,'own_closed_holdings'),(reference[i],'frozen_A0_closed_holdings')]:
                daily.append(row_for(k,t,'co-shortfall' if down else 'volatility',weight,embed,truth,key))
            item=row_for(k,t,'ordinary_210day',kw,standard,real,'own_closed_holdings')
            standalone=kw*np.sqrt(np.diag(standard))*I
            total_var=(kw@standard@kw)*252.
            item.update(diagonal_variance=standalone@standalone,portfolio_variance=total_var,
                        off_diagonal_variance=total_var-standalone@standalone,
                        diversification_ratio=standalone.sum()/item['forecast_risk'],
                        **{'target_budget_'+a:v for a,v in zip(ASSETS,np.r_[rr.BUDGET,0.],strict=True)})
            common.append(item)
    z=pd.DataFrame(daily)
    cc=pd.DataFrame(common)
    csv(out/'daily_forecast_risk.csv.gz',z)
    csv(out/'daily_euler_contributions.csv.gz',cc)
    cal=[]
    for (k,weight,measurement),f0 in z.dropna(subset=['realized_risk']).groupby(['route','weighting','measure']):
        for sample,bank in [('daily_overlap',f0),('nonoverlap21',f0.iloc[::h])]:
            cal.append(dict(route=k,weighting=weight,measure=measurement,sample=sample,n=len(bank),
                forecast_average=bank.forecast_risk.mean(),realized_average=bank.realized_risk.mean(),
                error_RMSE=np.sqrt(np.mean(bank.error**2)),absolute_error=bank.error.abs().mean(),mean_QLIKE=bank.QLIKE.mean(),
                forecast_change_std=bank.forecast_risk.diff().std()))
    csv(out/'risk_forecast_calibration.csv',cal)
    csv(out/'diversification_and_concentration.csv',cc.groupby('route',as_index=False)[
        ['diagonal_variance','portfolio_variance','off_diagonal_variance','diversification_ratio']].mean())
    corr=pd.Series(data[:,0]).rolling(63).corr(pd.Series(.6*data[:,1]+.4*data[:,2])).to_numpy()[m.start:]
    dat=[]
    for k,h0 in holdings.items():
        nav=metrics.returns(f[k,10,'Raw','regular'])
        for label,mask in [('股债负相关',corr<0.),('股债正相关',corr>=0.),('股债相关≥0.3',corr>=.3)]:
            dat.append(dict(route=k,state=label,dates=int(np.count_nonzero(mask)),mean_daily_return=nav[mask].mean(),
                daily_mean_SPY_weight=h0[mask,0].mean(),daily_mean_euler_SPY=cc[cc.route.eq(k)].risk_share_SPY.to_numpy()[mask].mean(),
                diagnostic='prior close trailing 63d SPY/bond return correlation; noncontiguous state summary'))
    csv(out/'correlation_regime_diagnostics.csv',dat)


def attribution(out,m,ledgers,cores,windows):
    f0=ledgers['A0',10,'Raw','regular']
    a0=metrics.returns(f0)
    columns=['pnl_'+a for a in ASSETS[:-1]]+['reserve_pnl','cost']
    dates=f0.date
    span=years(dates)
    rows,interactions=[],[]
    def p(x):
        z=x[columns].to_numpy()/np.r_[engine.CAPITAL,x.nav.to_numpy()[:-1]][:,None]
        z[:,-1]*=-1
        np.testing.assert_allclose(z.sum(axis=1),metrics.returns(x),rtol=0.,atol=2e-12)
        return z
    base=p(f0)
    cc={}
    for key in rr.MAIN:
        f,_=s.replay(m,engine.Spec(key+'-CORE',key,cores[key],{'version':'rr2a-core-ablation@1.0.0'}),10)
        cc[key]=metrics.returns(f)
    for k in rr.MAIN[1:]:
        f=ledgers[k,10,'Raw','regular']
        ret=metrics.returns(f)
        data=p(f)-base
        exposure=ledgers['STATIC-MATCH-'+k,10,'Raw','regular']
        for w,mask in windows.items():
            linked=np.r_[1.,np.cumprod(1.+a0[mask][:-1])]*np.r_[np.cumprod(1.+ret[mask][:0:-1])[::-1],1.]
            path=data[mask].T@linked
            delta=np.prod(1.+ret[mask])-np.prod(1.+a0[mask])
            assert abs(path.sum()-delta)<1e-11
            rows.append(dict(route=k,window=w,compounded_total_difference=delta,
                **dict(zip((*ASSETS,'trade_cost'),path,strict=True)),remaining_residual=delta-path.sum(),
                cumulative_return_compounding_bridge=delta-data[mask].sum()))
        log_full=np.sum(np.log1p(ret)-np.log1p(a0))
        log_core=np.sum(np.log1p(cc[k])-np.log1p(cc['A0']))
        interests=f.reserve_pnl.sum()-f0.reserve_pnl.sum()
        interactions.append(dict(route=k,base_CAGR=metrics.cagr(a0,span),candidate_CAGR=metrics.cagr(ret,span),
            core_a0_CAGR=metrics.cagr(cc['A0'],span),core_candidate_CAGR=metrics.cagr(cc[k],span),
            log_wealth_delta=log_full,pure_covariance_log_delta_without_tactics=log_core,
            tactical_interaction_log_delta=log_full-log_core,relative_budget_replaced=False,overall_risk_policy_replaced=False,
            cash_interest_usd_delta=interests,fee_usd_delta=f.cost.sum()-f0.cost.sum(),
            mean_SPY_weight_delta=f.w_SPY.mean()-f0.w_SPY.mean(),
            mean_BIL_weight_delta=f.w_BIL.mean()-f0.w_BIL.mean(),
            hindsight_static_matched_CAGR=metrics.cagr(metrics.returns(exposure),span)))
    csv(out/'return_attribution.csv',rows)
    csv(out/'covariance_ablation.csv',interactions)


def robustness(out,dates,windows,raw,eq,stats):
    boot,removed=[],[]
    results={}
    vis=stats.set_index(['route','bps','tier','mode','scope','window'])
    const=('Raw','regular')
    span=years(dates)
    for k in rr.MAIN[1:]:
        for cost in rr.FEES:
            for mode in rr.MODES:
                x=eq[k,cost,'Raw',mode]
                y=eq['A0',cost,'Raw',mode]
                assert x is not None and y is not None
                for block in (63,21,126):
                    error=paired_blocks(x,y,block,span)['cagr_delta']
                    l,h=np.quantile(error,[.025,.975])
                    fl,fh=np.quantile(error,[.025/4,1.-.025/4])
                    boot.append(dict(route=k,bps=cost,mode=mode,scope='BIL_equal',block=block,draws=len(error),fixed_seed=20261211+block,
                         ci_low=l,ci_high=h,cohort_95_low=fl,cohort_95_high=fh,positive_fraction=np.mean(np.asarray(error)>0.),
                         complete_blocks=len(x)//block))
        for block in (63,21,126):
            for scope,bank in [('ExAnte8_actual',raw),('ExAnte8_then_BIL_equal',eq)]:
                vals=paired_blocks(bank[k,10,'ExAnte8','regular'],bank['A0',10,'ExAnte8','regular'],block,span)['cagr_delta']
                lo,hi=np.quantile(vals,[.025,.975])
                boot.append(dict(route=k,bps=10,mode='regular',scope=scope,block=block,draws=len(vals),fixed_seed=20261211+block,
                    ci_low=lo,ci_high=hi,positive_fraction=np.mean(np.asarray(vals)>0.),complete_blocks=len(x)//block))
        x=eq[k,10,*const]
        y=eq['A0',10,*const]
        d=np.log1p(x)-np.log1p(y)
        influence=[]
        for group,labels in [('year',[v for v in windows if v.isdigit()]),('stress',STRESS)]:
            best=max(labels,key=lambda label:d[windows[label]].sum())
            for label in labels:
                omit=windows[label]
                rem=~omit
                n=span*rem.mean()
                el=metrics.cagr(x[rem],n)-metrics.cagr(y[rem],n)
                removed.append(dict(route=k,group=group,omitted=label,largest_contribution=label==best,weighted_log_difference=d[omit].sum(),
                        remaining_CAGR_delta=el,days_excluded=int(omit.sum())))
                if label==best:
                    influence.append(el>0.)
        def rawrow(key,b=10):
            return vis.loc[(key,b,*const,'original','全期')]
        def equal(key,cost=10,mode='regular',window='全期'):
            return vis.loc[(key,cost,'Raw',mode,'BIL_equal',window),'cagr']
        primary=rawrow(k)
        baseline=rawrow('A0')
        delta=equal(k)-equal('A0')
        other=eq[k+'-N',10,*const]
        point=(metrics.cagr(other,span)-equal('A0')) if other is not None else None
        cash_control=equal(k)-equal('STATIC-MATCH-'+k)
        dates2=dates.gt('2015-12-31').to_numpy()
        wf0=eq['STATIC-WF-'+k,10,*const]
        wf_gain=metrics.cagr(x[dates2],years(dates[dates2]))-metrics.cagr(wf0[dates2],years(dates[dates2]))
        expost=rr.read_json(out/'baseline_reproduction.json')['same_scope_SPY_CAGR']
        riskcap=rr.read_json(rr.OUT/'protocol.json')['reference_mdd_ceiling']
        checks=dict(positive=bool(delta>0),cost20=bool(equal(k,20)>equal('A0',20)),
          delays=all(equal(k,mode=mode)>equal('A0',mode=mode) for mode in rr.MODES[1:]),
          two_historical_folds=sum(equal(k,window=w)>equal('A0',window=w) for w in FOLDS)>=2,
          remove_top_year_and_event=all(influence),neighbor=bool(point is not None and point>0.),
          matched_static=bool(cash_control>0. and wf_gain>0.))
        ci=next(b for b in boot if b['route']==k and b['bps']==10 and b['mode']=='regular' and b['block']==63)
        support=all(checks.values())
        level=('HISTORICALLY_SUPPORTED' if ci['cohort_95_low']>0 else 'PROVISIONAL') if support else 'FAIL'
        l2=(level=='HISTORICALLY_SUPPORTED' and primary.cagr-baseline.cagr>=.01 and primary.max_drawdown<=riskcap and
             primary.sharpe>=baseline.sharpe and primary.calmar>=baseline.calmar and rawrow(k,20).cagr>rawrow('A0',20).cagr)
        l3=l2 and primary.cagr>=expost
        results[k]=dict(level_1=level,level_2=bool(l2),level_3=bool(l3),checks=checks,
             raw_CAGR=primary.cagr,raw_MDD=primary.max_drawdown,raw_ann_vol=primary.volatility,
             original_delta=primary.cagr-baseline.cagr,equal_risk_delta=delta,point_neighbor_delta=point,
             equal_risk_ci=[ci['ci_low'],ci['ci_high']],adjusted_family_interval=[ci['cohort_95_low'],ci['cohort_95_high']],
             equal_risk_vs_fixed_cash_match=cash_control,equal_risk_vs_preregistered_walkforward_static=wf_gain,
             equal_risk_vs_fixed_spy_cashless_trend=equal(k)-equal('TREND'),unseen_holdout=False,
             actual_CAGR_at_20bp=rawrow(k,20).cagr)
    csv(out/'bootstrap_uncertainty.csv',boot)
    csv(out/'leaveout_influence.csv',removed)
    rec=[k for k,v in results.items() if v['level_2']]
    final={'baseline':'A0','level_1_historically_supported':[k for k,v in results.items() if v['level_1']=='HISTORICALLY_SUPPORTED'],
       'main_candidate':max(rec,key=lambda k:results[k]['equal_risk_delta']) if rec else None,
       'verdicts':results,'approved_review':None,'next_task':None}
    js(out/'candidate_verdicts.json',final)


def drawdowns(out,m,raw):
    rows=[]
    dates=[m.dates[m.start-1],*m.dates[m.start:]]
    for k in (*rr.MAIN,'SPY'):
        line=np.r_[1.,np.cumprod(1.+raw[k,10,'Raw','regular'])]
        dd=1.-line/np.maximum.accumulate(line)
        peaks=np.flatnonzero(dd<=1e-12)
        endings=[*peaks[1:],len(line)]
        for top,end in zip(peaks,endings,strict=True):
            if end<=top+1:
                continue
            valley=top+np.argmax(dd[top:end])
            rows.append(dict(route=k,peak_date=dates[top],valley_date=dates[valley],
                recovery_date=dates[end] if end<len(line) else None,drawdown=dd[valley],unrecovered=end==len(line),
                drawdown_duration=end-top if end<len(line) else end-top-1,
                recovery_duration=end-valley if end<len(line) else None))
    csv(out/'drawdown_recovery_episodes.csv',rows)


def evaluate(out,m,ledgers,orders,config,cores):
    dates=pd.Series(m.dates[m.start:])
    windows=signal_windows(dates)
    original={k:metrics.returns(f) for k,f in ledgers.items()}
    eq,match=equal_vol(m,original)
    csv(out/'equal_risk_alignment.csv',match)
    stats=point_metrics(out,m,ledgers,original,eq,windows)
    return_targets(out,m,original)
    drawdowns(out,m,original)
    risk_predictions(out,m,ledgers,config)
    attribution(out,m,ledgers,cores,windows)
    robustness(out,dates,windows,original,eq,stats)
    serialize(out,m,ledgers,orders)
