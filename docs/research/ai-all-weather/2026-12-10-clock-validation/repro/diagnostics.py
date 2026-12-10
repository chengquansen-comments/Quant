"""Asset return diagnostics with explicit common windows and prior-factor estimates."""

from itertools import product

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from . import spec as s


def beta(y,x):
    return float(np.cov(y,x,ddof=1)[0,1]/np.var(x,ddof=1)) if len(x)>1 and np.var(x)>1.e-15 else np.nan


def daily_return(level):
    return level.pct_change(fill_method=None)


def drawdown(ret):
    equity=np.r_[1.,np.cumprod(1.+ret)]
    return float((1.-equity/np.maximum.accumulate(equity)).max())


def factors(ret):
    logs=np.log1p(ret[['SPY','QQQ']])
    return pd.DataFrame({'market':logs.SPY,'tech_spread':logs.QQQ-logs.SPY})


def coefficient(y,f):
    sample=pd.concat([y.rename('underlying'),f],axis=1,join='inner').dropna()
    if len(sample)<s.MIN_BETA:
        return np.array([np.nan,np.nan]),len(sample)
    x=np.column_stack([np.ones(len(sample)),sample[['market','tech_spread']]])
    if np.linalg.matrix_rank(x)<3:
        return np.array([np.nan,np.nan]),len(sample)
    return np.linalg.lstsq(x,np.log1p(sample.underlying),rcond=None)[0][1:],len(sample)


def residual(y,f,prior):
    weight,observations=coefficient(y.reindex(prior),f.reindex(prior))
    current=f.reindex(y.index)
    log=np.log1p(y)-current.to_numpy()@weight
    return log,weight,observations


def same_prior_vol(sample,lookback,cash,cash_lookback):
    def scale(r,goal):
        if abs(goal-r.std(ddof=1))<1.e-12:
            return 1.
        if cash_lookback.std(ddof=1)>=goal:
            return np.nan
        return brentq(lambda w:float(np.std(w*r+(1.-w)*cash_lookback,ddof=1))-goal,0.,1.)
    if not np.isfinite(cash).all() or not np.isfinite(cash_lookback).all() or len(lookback)<s.MIN_BETA:
        return dict(equal_vol_status='BIL 未有完整历史',prior_common_vol=np.nan,equal_vol_excess_spy=np.nan)
    target=min(lookback.target.std(),lookback.SPY.std())
    a=scale(lookback.target,target); b=scale(lookback.SPY,target)
    ar=sample.target*a+cash*(1.-a); br=sample.SPY*b+cash*(1.-b)
    aa=float(np.expm1(np.log1p(ar).sum())); bb=float(np.expm1(np.log1p(br).sum()))
    return dict(equal_vol_status='可比' if np.isfinite(a+b) else '现金波动超出目标',prior_common_vol=target*np.sqrt(252.),
                asset_scale=a,spy_scale=b,equal_vol_asset_return=aa,equal_vol_spy_return=bb,equal_vol_excess_spy=aa-bb,
                realized_equal_asset_vol=ar.std()*np.sqrt(252.),realized_equal_spy_vol=br.std()*np.sqrt(252.))


def event_metrics(prices,volume,events):
    returns=daily_return(prices)
    f=factors(returns)
    stats=[]
    for event in events.itertuples():
        mark=event.window_start
        portion=returns.loc[mark:event.window_end].iloc[1:] if event.outcome=='完整' else returns.iloc[:0]
        prior=returns.index[returns.index<=mark][-s.BETA_LOOKBACK:]
        cohort=[]
        for symbol in s.ETFS:
            row=dict(event=event.id,tier=event.tier,state=event.state,horizon=event.horizon,symbol=symbol,
                     start=mark,end=event.window_end,status=event.outcome)
            if portion.empty:
                stats.append(row)
                continue
            if portion[symbol].isna().any() or portion[['SPY','QQQ']].isna().any().any():
                row['status']='发行前或行情不连续'
                stats.append(row)
                continue
            y=portion[symbol]
            spy=portion.SPY; qqq=portion.QQQ
            log=np.log1p(y)
            total=float(np.expm1(log.sum()))
            n=len(y)
            elapsed=(pd.Timestamp(event.window_end)-pd.Timestamp(mark)).days/365.2425
            volatility=float(y.std()*np.sqrt(252.))
            resid,coeff,prior_n=residual(returns[symbol],f,prior)
            a=spy>0; b=spy<0
            costs=bool(volume.at[mark,symbol]>0 and volume.at[event.window_end,symbol]>0)
            flow={f'round_trip_{bp}bp':(1.+total)*(1.-bp/10000.)/(1.+bp/10000.)-1. if costs else np.nan
                  for bp in s.THRESHOLDS['historical_costs_bps']}
            fit=pd.DataFrame({'target':returns.loc[prior,symbol],'SPY':returns.loc[prior,'SPY'],
                              'cash':returns.loc[prior,'BIL']}).dropna()
            nominal=portion[['SPY']].assign(target=y)
            equal=same_prior_vol(nominal,fit[['target','SPY']],portion.BIL,fit.cash)
            record=dict(**row,n=n,total=total,cagr=np.expm1(log.sum()/elapsed),
                excess_spy=total-np.expm1(np.log1p(spy).sum()),excess_qqq=total-np.expm1(np.log1p(qqq).sum()),
                ann_vol=volatility,mdd=drawdown(y.to_numpy()),sharpe=252.*y.mean()/volatility if volatility>0. else np.nan,
                up_capture=y[a].mean()/spy[a].mean() if a.any() else np.nan,
                down_capture=y[b].mean()/spy[b].mean() if b.any() else np.nan,
                beta_spy=beta(y,spy),beta_qqq=beta(y,qqq),conditional_down_beta=beta(y[b],spy[b]) if b.sum()>=s.MIN_DOWNSIDE else np.nan,
                downside_n=int(b.sum()),es95=-y.nsmallest(max(1,int(np.ceil(.05*n)))).mean() if n>=s.THRESHOLDS['tail_min'] else np.nan,
                worst_day=y.min(),observation_beta_n=prior_n,prior_market_beta=coeff[0],prior_tech_spread_beta=coeff[1],
                beta_adjusted_return=np.expm1(resid.reindex(y.index).sum(min_count=n)),**equal,**flow)
            cohort.append(record)
        peers=pd.DataFrame(cohort)
        if not peers.empty:
            raw_returns=peers.total.to_numpy()
            for r in cohort:
                below=(raw_returns<r['total']-1.e-12).sum()
                tied=(abs(raw_returns-r['total'])<=1.e-12).sum()-1
                r.update(peer_count=len(raw_returns)-1,peer_win_rate=(below+.5*tied)/(len(raw_returns)-1) if len(raw_returns)>1 else np.nan)
        stats.extend(cohort)
    return pd.DataFrame(stats)


def sampled_sleeve(levels,names,dates):
    data=levels.reindex(dates)[list(names)]
    if data.isna().any().any():
        return pd.Series(np.nan,index=dates)
    # Equal initial capital in each published ETF, held over the diagnostic window.
    return (data/data.iloc[0]).mean(axis=1)


def paired(level, events):
    definitions={**s.PAIR_GROUPS,**{f'H5_{leg}':((leg,),s.AI_EQUITY) for leg in s.DEFENCE},
                 **{f'H2_{leg}':((leg,),('SOXX',)) for leg in ('GRID','XLU','XLI','DTCR')}}
    f=factors(daily_return(level))
    out=[]
    for window in events[events.horizon.eq(s.PRIMARY_HORIZON)|events.tier.isin(['C','宏观压力'])].itertuples():
        if window.outcome!='完整':
            continue
        dates=level.loc[window.window_start:window.window_end].index
        look=level.loc[:window.window_start].tail(s.BETA_LOOKBACK+1).index
        for hypothesis,(left,right) in definitions.items():
            sides=[sampled_sleeve(level,names,dates) for names in (left,right)]
            status='完整' if all(x.notna().all() for x in sides) else '基线未同窗'
            row=dict(hypothesis=hypothesis,event=window.id,tier=window.tier,state=window.state,start=dates[0],end=dates[-1],
                     status=status,left=','.join(left),right=','.join(right))
            if status=='完整':
                a,b=sides
                paths=[]
                for leg,names in zip(sides,(left,right),strict=True):
                    fitted=sampled_sleeve(level,names,look).pct_change(fill_method=None)
                    weights,_=coefficient(fitted,f.reindex(look))
                    sub=leg.pct_change(fill_method=None).iloc[1:]
                    paths.append(np.expm1((np.log1p(sub)-f.reindex(sub.index).to_numpy()@weights).sum(min_count=len(sub))))
                row.update(left_total=a.iloc[-1]-1.,right_total=b.iloc[-1]-1.,spread=a.iloc[-1]-b.iloc[-1],
                    left_mdd=drawdown(a.pct_change().iloc[1:].to_numpy()),right_mdd=drawdown(b.pct_change().iloc[1:].to_numpy()),
                    beta_adjusted_spread=paths[0]-paths[1])
            out.append(row)
    return pd.DataFrame(out)


def mapping_assessment(asset_metrics):
    b=asset_metrics[asset_metrics.tier.eq('B')&asset_metrics.horizon.eq(s.PRIMARY_HORIZON)&asset_metrics.status.eq('完整')]
    comparisons=[]
    for group,state in product(s.SLEEVES,s.CHECK_NAME):
        assets=s.SLEEVES[group]
        rows=b[b.state.eq(state)&b.symbol.isin(assets)]
        cells=rows.groupby('event').agg(n=('symbol','nunique'),raw=('total','mean'),
                                        excess_spy=('excess_spy','mean'),residual=('beta_adjusted_return','mean'))
        cells=cells[cells.n.eq(len(assets))]
        view=s.THEORY[group][s.CHECK_NAME.index(state)]
        average=cells.residual.mean() if len(cells) else np.nan
        opposite=False
        if np.isfinite(average):
            boundary=s.THRESHOLDS['a_conditional_effect']
            if view in ('+','修复'):
                opposite=average<-boundary
            elif view=='-':
                opposite=average>boundary
            elif view=='防御':
                opposite=cells.excess_spy.mean()<-boundary
        comparisons.append(dict(mechanism=group,state=state,theory=view,assets=','.join(assets),
            a_events=0,b_local_events=len(cells),event_ids=';'.join(cells.index),b_local_mean_raw=cells.raw.mean(),
            b_local_mean_excess_spy=cells.excess_spy.mean(),b_local_beta_adjusted=average,observed_counterexample=opposite,
            verdict='证据不足',reason='未有分离且可重复的 A 类环境。B 类均为局部事件。'))
    return pd.DataFrame(comparisons)
