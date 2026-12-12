"""Frozen DR-4 evidence summaries and paired inference."""
import json

import numpy as np
import pandas as pd

from tools.market import all_weather_awdr as dr
from tools.market.all_weather_awdr4 import BASE, BOOK_COL, DEF, EQ, FAMILY, FEE, MATCHES, MODELS, MODES
from tools.market.all_weather_awdr_analysis import snapshots
from tools.market.all_weather_awdr2 import moment
from tools.market.all_weather_awx2_analysis import base_arrays, bridge_weights
from tools.market.all_weather_dest1_analysis import PERIODS, STRESS, paired_blocks, slices
from tools.market.all_weather_stage1r import csv, js, sha, years
from tools.market.all_weather_v21 import metrics, pipe_a


def signal_evidence(out,m,monthly,scales):
    marks=[]
    path=[]
    returns=m.returns
    eq=returns[:,EQ].mean(axis=1)
    for i,t in enumerate(m.month_ends):
        row=monthly[t]
        pre=slice(t-125,t+1)
        stop=m.month_ends[i+1] if i+1<len(m.month_ends) else len(eq)-1
        future=slice(t+1,stop+1)
        take=eq[future]<0
        for j,ix in enumerate(DEF):
            history=returns[pre,ix]
            nxt=returns[future,ix]
            a=eq[future][take]
            b=nxt[take]
            future_cond=np.corrcoef(a,b)[0,1] if len(a)>1 and a.std()>0 and b.std()>0 else np.nan
            marks.append(dict(close=m.dates[t],defense=dr.ASSETS[ix],rho_negative=row['DEF-COND_corr'][j],
                rho_ordinary=np.corrcoef(eq[pre],history)[0,1],ann_vol=history.std(ddof=1)*np.sqrt(252),
                conditional_sample_count=row['DEF-COND_n'],euler_mrc=row['marginal'][j],
                future_monthly_realized_cond_corr=future_cond,
                future_asset_mean_on_equity_down=float(b.mean()) if len(b) else np.nan,
                future_down_samples=len(b),**{k:scales[k][t,j] for k in MODELS}))
    for k in MODELS:
        for t in range(m.start-1,len(m.dates)):
            path.append(dict(route=k,close=m.dates[t],next_regular_open=m.dates[t+1] if t+1<len(m.dates) else '',
                **{dr.ASSETS[ix]:scales[k][t,j] for j,ix in enumerate(DEF)}))
    signals=pd.DataFrame(marks)
    csv(out/'monthly_information.csv',signals)
    csv(out/'daily_signals.csv.gz',path)
    info=[]
    for leg,q in signals.groupby('defense'):
        valid=q.dropna(subset=['rho_negative','future_monthly_realized_cond_corr'])
        fired=valid['DEF-COND'].lt(1)
        for label,b in [('cut',valid[fired]),('retained',valid[~fired])]:
            info.append(dict(asset=leg,group=label,valid_months=len(b),
                next_month_equity_down_mean_return=b.future_asset_mean_on_equity_down.mean(),
                next_month_cond_corr=b.future_monthly_realized_cond_corr.mean(),
                trigger_precision=(b.future_monthly_realized_cond_corr>0).mean(),
                rank_cond_to_future=valid.rho_negative.rank().corr(valid.future_monthly_realized_cond_corr.rank()),
                rank_ordinary_to_future=valid.rho_ordinary.rank().corr(valid.future_monthly_realized_cond_corr.rank()),
                rank_vol_to_future=valid.ann_vol.rank().corr(valid.future_monthly_realized_cond_corr.rank()),
                incremental_information='NOT_IDENTIFIED'))
    csv(out/'information_diagnostics.csv',info)


def defense_matrix(out,m,d,bank,windows,cov):
    x=np.c_[m.returns,m.cash_returns][m.start:]
    rf=x[:,-1]
    eq=x[:,EQ].mean(axis=1)
    pressure={'full':np.ones(len(d),dtype=bool),'equity_down':eq<0,'equity_up':eq>0,
              'equity_and_treasuries_down':(eq<0)&(x[:,[1,2]].mean(axis=1)<0),
              'equity_and_real_assets_down':(eq<0)&(x[:,[3,4]].mean(axis=1)<0)}
    pressure.update({k:windows[k][0] for k in STRESS})
    contributions=[]
    for k in ('RB40','DEF-COND','CASH-UNIFORM','CASH-LEGS','DEF-EULER'):
        f=bank[k,10,'regular'][0]
        r,p,w,actual=base_arrays(f)
        projected=np.einsum('tij,tj->ti',cov,w)
        sigma=np.sqrt(np.einsum('ti,ti->t',w,projected))
        marginal=projected/sigma[:,None]
        euler=w*marginal
        np.testing.assert_allclose(euler.sum(axis=1),sigma,atol=2e-14)
        for name,select in pressure.items():
            for ix in DEF:
                plain=metrics.risk_metrics(x[:,ix],rf,years(d))
                contributions.append(dict(route=k,state=name,asset=dr.ASSETS[ix],sessions=int(select.sum()),
                   standalone_full_cagr=plain['cagr'],standalone_full_vol=plain['volatility'],
                   standalone_cagr_gap_vs_bil=plain['cagr']-metrics.cagr(rf,years(d)),
                   standalone_sharpe=plain['sharpe'],standalone_sortino=plain['sortino'],
                   standalone_daily_es95=plain['daily_es95'],
                   conditional_mean_asset_return=x[select,ix].mean(),mean_weight=actual[select,ix].mean(),
                   mean_euler_fraction=np.mean(euler[select,ix]/sigma[select]),
                   mean_marginal_daily_vol=marginal[select,ix].mean(),mean_daily_covariance_with_portfolio=projected[select,ix].mean(),
                   mean_realized_daily_portfolio_contribution=p[select,ix].mean(),
                   additive_sum_of_daily_contributions=p[select,ix].sum()))
    csv(out/'defense_value_matrix.csv',contributions)


def attribution(out,m,d,windows,bank,scales):
    sums,daily=[],[]
    signals=scales['DEF-COND'][m.start-1:-1]
    asset=np.c_[m.returns,m.cash_returns][m.start:]
    variant=bank['DEF-COND',10,'regular'][0]
    a,q,w,_=base_arrays(variant)
    for ref in ('RB40',*MATCHES):
        b,p,u,_=base_arrays(bank[ref,10,'regular'][0])
        movement=w-u
        realized=q-p
        stock=(movement[:,EQ]*asset[:,EQ]).sum(axis=1)
        if ref=='RB40':
            intended=u[:,DEF]*(signals-1.)
        else:intended=np.zeros_like(movement[:,DEF])
        expected=(intended*asset[:,DEF]).sum(axis=1)
        reserve=-intended.sum(axis=1)*asset[:,-1]
        drift=(movement*asset).sum(axis=1)-stock-expected-reserve
        trade=realized[:,:-1].sum(axis=1)-(movement*asset).sum(axis=1)
        fees=realized[:,-1]
        x=dict(stock_weight_and_drift=stock,intended_defense_removed=expected,intended_cash_from_defense=reserve,
               other_weights_and_drift=drift,execution_overnight_reserve_bridge=trade,fees=fees)
        np.testing.assert_allclose(sum(x.values()),a-b,atol=3e-12,rtol=0.)
        for k,(mask,_) in windows.items():
            weight=bridge_weights(b[mask],a[mask])
            diff=np.prod(1.+a[mask])-np.prod(1.+b[mask])
            parts={name:float(v[mask]@weight) for name,v in x.items()}
            np.testing.assert_allclose(sum(parts.values()),diff,atol=2e-11,rtol=0.)
            realized_legs=realized[mask].T@weight
            sums.append(dict(reference=ref,window=k,parent_total=float(np.prod(1.+b[mask])-1.),
                  target_total=float(np.prod(1.+a[mask])-1.),wealth_delta=diff,
                  lost_defensive_rebounds_memo=float(sum(np.sum(np.minimum(realized[mask,j],0.)[asset[mask,j]>0]*
                         weight[asset[mask,j]>0]) for j in DEF)),**parts,
                  **{f'pnl_delta_{k}':float(v) for k,v in zip((*dr.ASSETS,'fee'),realized_legs,strict=True)}))
        daily.append(pd.DataFrame(dict(date=d,reference=ref,**x,delta=a-b)))
    csv(out/'attribution_matrix.csv',sums)
    csv(out/'daily_attribution.csv.gz',pd.concat(daily,ignore_index=True))
    active=np.any(signals<1,axis=1)
    starts=np.flatnonzero(np.r_[active[0],active[1:]&~active[:-1]])
    ends=np.flatnonzero(np.r_[active[:-1]&~active[1:],active[-1]])+1
    r=metrics.returns(bank['RB40',10,'regular'][0])
    events=[]
    for lo,hi in zip(starts,ends,strict=True):
        u=a[lo:hi]
        b=r[lo:hi]
        events.append(dict(signal=m.dates[m.start+lo-1],first_eligible_open=d.iloc[lo],last_session=d.iloc[hi-1],
                  sessions=hi-lo,complete=lo>0 and hi<len(a),defense_legs_touched=int(np.any(signals[lo:hi]<1,axis=0).sum()),
                  candidate_net=float(np.prod(1.+u)-1.),RB40_net=float(np.prod(1.+b)-1.),
                  net_effect=float(np.prod(1.+u)-np.prod(1.+b))))
    csv(out/'events.csv',events)
    return events


def infer(out,d,windows,raw,score,events):
    main=raw['DEF-COND',10,'regular']
    output=[]
    for k in FAMILY:
        y=raw[k,10,'regular']
        for n in (21,63,126):
            samples=paired_blocks(main,y,n,years(d),details=True)
            for metric,v in samples.items():
                lo,hi=np.quantile(v,[.025,.975])
                l,h=np.quantile(v,[.025/len(FAMILY),1-.025/len(FAMILY)])
                output.append(dict(reference=k,block=n,metric=metric,draws=len(v),nominal_low=lo,nominal_high=hi,
                        familywise_low=l,familywise_high=h,family_size=len(FAMILY)))
    boot=pd.DataFrame(output)
    csv(out/'bootstrap.csv',boot)
    ref=raw['A0',10,'regular']
    log=np.log1p(main)-np.log1p(ref)
    leave=[]
    for kind,keys in [('year',[k for k,v in windows.items() if v[1]=='calendar_year']),('pressure',STRESS)]:
        largest=max(keys,key=lambda k:log[windows[k][0]].sum())
        for n in keys:
            mask=windows[n][0]
            age=years(d)*(~mask).mean()
            leave.append(dict(type=kind,excluded=n,largest=n==largest,removed_sessions=int(mask.sum()),
                  residual_cagr_delta=metrics.cagr(main[~mask],age)-metrics.cagr(ref[~mask],age)))
    csv(out/'leaveouts.csv',leave)
    f=score.set_index(['route','bps','mode','window'])
    def q(k,b=10,e='regular',w='全期'):return f.loc[(k,b,e,w)]
    a,z,rb,spy=q('A0'),q('DEF-COND'),q('RB40'),q('SPY')
    neighbor=[q(k).cagr-a.cagr for k in ('DEF-COND105','DEF-COND147')]
    lower=float(boot.query('reference=="A0" and block==63 and metric=="cagr_delta"').familywise_low.iloc[0])
    gates=dict(drawdown=z.max_drawdown<=dr.DD,ES95=z.daily_es95<=1.05*a.daily_es95,cagr=z.cagr>a.cagr,
         cost20=q('DEF-COND',20).cagr>q('A0',20).cagr,
         two_delays=all(q('DEF-COND',10,k).cagr>q('A0',10,k).cagr for k in MODES[1:]),
         segments=sum(q('DEF-COND',w=k).cagr>q('A0',w=k).cagr for k in PERIODS)>=2,
         neighborhood=min(neighbor)>=-.0015 and max(neighbor)>0.,
         leaveouts=all(v['residual_cagr_delta']>0 for v in leave if v['largest']),
         adjusted_lower_bound=lower>0.,orders=True)
    complete=[e for e in events if e['complete']]
    ordinary=score.query('window=="全期" and bps==10 and mode=="regular"').copy()
    pool=ordinary[ordinary.route.isin((*MODELS,*BASE))]
    ordinary['nondominated']=[not bool((pool.cagr.ge(x.cagr)&pool.max_drawdown.le(x.max_drawdown)&
         (pool.cagr.gt(x.cagr)|pool.max_drawdown.lt(x.max_drawdown))).any()) for x in ordinary.itertuples()]
    csv(out/'historical_frontier.csv',ordinary)
    res=dict(stage_candidate='DEF-COND' if all(gates.values()) else None,
      final_candidate='DEF-COND' if all(gates.values()) and z.cagr>=spy.cagr and z.calmar>=dr.CALMAR else None,
      gates={k:bool(v) for k,v in gates.items()},complete_events=len(complete),positive_complete_events=sum(e['net_effect']>0 for e in complete),
      historical_frontier_points=ordinary[ordinary.route.isin(MODELS)&ordinary.nondominated].route.tolist(),
      adjusted_low_vs_a0=lower,delta_cagr_vs_rb40=z.cagr-rb.cagr,remaining_spy_gap=spy.cagr-z.cagr,
      main={k:{v:float(q(k)[v]) for v in ('cagr','max_drawdown','daily_es95','calmar','volatility','BIL','stock_weight','spy_beta')}
            for k in (*BASE,*MODELS,*MATCHES)})
    js(out/'verdict.json',res)
    return res


def analyze(out,m,bank,monthly,scales,fit,spec):
    d,windows=slices(m)
    asset=np.c_[m.returns,m.cash_returns]
    cov=np.stack([pipe_a.estimate(asset,t) for t in range(m.start,len(m.dates))])
    labels={k[0]:'OVERLAY' if k[0] in MODELS else 'CONTROL' for k in bank}
    raw,f,matched=snapshots(out,m,bank,labels,cov,d,windows)
    trace=[]
    for b in FEE:
        parts=[]
        for (k,fee,mode),(p,o,_) in bank.items():
            if b!=fee:continue
            if k in MODELS:
                monthly_order=o.scheduled
                assert o.loc[monthly_order,['target_SPY','target_QQQ']].sum(axis=1).le(.6500000001).all()
                assert (o.loc[~monthly_order,['shares_delta_SPY','shares_delta_QQQ']]==0).all().all()
                parent=bank['RB40',b,mode][1].set_index('signal_date')
                s=o[monthly_order].set_index('signal_date')
                np.testing.assert_allclose(s[['target_SPY','target_QQQ']],
                  parent.loc[s.index,['target_SPY','target_QQQ']],rtol=0.,atol=1e-13)
                trace.append(o.assign(route=k,bps=b,mode=mode))
            parts.append(p[['date','nav','cost','turnover',*BOOK_COL]].assign(route=k,mode=mode))
        csv(out/f'daily_nav_holdings_{b}bp.csv.gz',pd.concat(parts,ignore_index=True))
    csv(out/'executions.csv.gz',pd.concat(trace,ignore_index=True))
    for row in fit:
        a=bank[row['route'],10,'regular'][0]
        obs=moment(metrics.returns(a),a[BOOK_COL].to_numpy(),raw['SPY',10,'regular'],m.cash_returns[m.start:])
        row['realized']=obs[row['metric']]
        row['residual']=row['realized']-row['target']
    csv(out/'matching_residuals.csv',fit)
    signal_evidence(out,m,monthly,scales)
    defense_matrix(out,m,d,bank,windows,cov)
    events=attribution(out,m,d,windows,bank,scales)
    result=infer(out,d,windows,raw,f,events)
    from tools.market.all_weather_awdr4_report import render
    render(out,result)
