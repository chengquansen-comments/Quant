"""Predeclared lead-lag tests with matured labels and family-wise inference."""

from math import ceil

import numpy as np
import pandas as pd
from scipy.stats import t as student

from . import diagnostics as dg, spec as s, states


def fit(x,y):
    design=np.column_stack([np.ones(len(x)),x])
    return design,np.linalg.lstsq(design,y,rcond=None)[0]


def hac(x,y,lags):
    design,w=fit(x,y)
    if np.linalg.matrix_rank(design)<design.shape[1]:
        return float(w[-1]),np.nan
    noise=y-design@w
    xu=design*noise[:,None]
    cov=xu.T@xu
    for offset in range(1,min(len(y),lags+1)):
        omega=xu[offset:].T@xu[:-offset]
        cov+=(1.-offset/(lags+1))*(omega+omega.T)
    inv=np.linalg.pinv(design.T@design)
    variance=(inv@cov@inv)[-1,-1]*len(y)/(len(y)-design.shape[1])
    probability=float(2*student.sf(abs(w[-1])/np.sqrt(variance),len(y)-design.shape[1])) if variance>0 else np.nan
    return float(w[-1]),probability


def holm(values):
    p=np.nan_to_num(values.astype(float),nan=1.)
    sort=np.argsort(p,kind='stable')
    adjusted=np.maximum.accumulate(p[sort]*(len(p)-np.arange(len(p)))).clip(0.,1.)
    result=np.empty(len(p))
    result[sort]=adjusted
    return result


class Features:
    def __init__(self,level):
        self.days=level.index
        self.returns=level.pct_change(fill_method=None)
        self.f=dg.factors(self.returns)
        self.cache={}

    def anchor(self,symbol,position,horizon):
        key=(symbol,position,horizon)
        if key in self.cache:
            return self.cache[key]
        if position<s.BETA_LOOKBACK or position+horizon>=len(self.days):
            return None
        rs=self.returns[symbol]
        before=slice(position-s.BETA_LOOKBACK+1,position+1)
        soon=slice(position+1,position+1+horizon)
        history=rs.iloc[before]
        future=rs.iloc[soon]
        future_f=self.f.iloc[soon]
        if history.isna().any() or future.isna().any() or future_f.isna().any().any():
            self.cache[key]=None
            return None
        load,_=dg.coefficient(history,self.f.iloc[before])
        history_log=np.log1p(history)
        market=self.f.market.iloc[before]
        excess=history_log-market
        future_log=np.log1p(future)
        response=float(future_log.sum()-future_f.sum().to_numpy()@load)
        row=dict(date=self.days[position],maturity=self.days[position+horizon],adjusted_target=response,
                 raw_target=float((future_log-future_f.market).sum()),target_mom=float(excess.tail(126).sum()),
                 market_mom=float(market.tail(63).sum()),tech_mom=float(self.f.tech_spread.iloc[before].tail(63).sum()),
                 short_rel=float(excess.tail(63).sum()))
        if not np.isfinite(np.array(list(row.values())[2:],dtype=float)).all():
            row=None
        self.cache[key]=row
        return row


def rival_predictors(frame,baseline,min_fit,hac_lag):
    n=len(frame)
    if frame.empty:
        return dict(n=0,oos_n=0,status='无共同样本'),[]
    data=frame.sort_values('date').reset_index(drop=True)
    y=data.adjusted_target.to_numpy()
    x=data[[*baseline,'candidate']].to_numpy()
    start=data.date.iloc[0]; end=data.date.iloc[-1]
    rolling=data.candidate.rolling(24).corr(data.adjusted_target).dropna()
    balanced=dict(n=n,first=start,last=end,raw_corr=data.candidate.corr(data.raw_target),
                  adjusted_corr=data.candidate.corr(data.adjusted_target),positive=int((data.candidate>0).sum()),
                  negative=int((data.candidate<0).sum()),rolling_corr_n=len(rolling),
                  rolling_corr_min=rolling.min(),rolling_corr_max=rolling.max(),
                  rolling_corr_latest=rolling.iloc[-1] if len(rolling) else np.nan)
    if n<min_fit or min(balanced['positive'],balanced['negative'])<5:
        return dict(**balanced,oos_n=0,status='间隔或方向样本不足'),[]
    coefficient,probability=hac(x,y,hac_lag)
    past=[]
    for i in range(len(data)):
        date=data.date.iloc[i]
        mask=(data.maturity<date).to_numpy()
        trained=int(mask.sum())
        if trained<s.MIN_TRAIN:
            continue
        base=x[mask,:-1]; extended=x[mask]
        if (np.linalg.matrix_rank(np.column_stack([np.ones(trained),extended]))<extended.shape[1]+1 or
                not np.isfinite(extended).all()):
            continue
        base_w=fit(base,y[mask])[1]; enhanced=fit(extended,y[mask])[1]
        # This prediction precedes the returns represented by this row's maturity date.
        p0=float(np.r_[1.,x[i,:-1]]@base_w)
        p1=float(np.r_[1.,x[i]]@enhanced)
        past.append(dict(signal=date,target_matures=data.maturity.iloc[i],training_last_maturity=data.maturity[mask].max(),
                         train_n=trained,baseline_prediction=p0,enhanced_prediction=p1,target=y[i],source_coefficient=enhanced[-1]))
    obs=pd.DataFrame(past)
    ntest=len(obs)
    gain=np.nan; score=np.nan
    if ntest:
        mse0=(obs.baseline_prediction-obs.target)**2
        mse1=(obs.enhanced_prediction-obs.target)**2
        if mse0.mean()>0.:
            gain=float(1.-mse1.mean()/mse0.mean())
        halves=np.array_split((mse0-mse1).to_numpy(),2)
        score=min(x.mean() for x in halves) if ntest>=2 else np.nan
    return dict(**balanced,hac_candidate=coefficient,hac_p=probability,hac_lag=hac_lag,oos_n=ntest,
                oos_mse_improvement=gain,worst_half_oos_mse_edge=score,status='可比较' if ntest>=s.MIN_OOS else '验证期过短'),past


def tests(prices,observations):
    panel=Features(prices)
    index=pd.DatetimeIndex(panel.days)
    month_ends=np.flatnonzero(np.r_[index.month.to_numpy()[:-1]!=index.month.to_numpy()[1:],True])
    records=[]; predictions=[]

    def save(title,mode,horizon,x,y,frame,controls,min_fit,hac_lag):
        measured,paths=rival_predictors(frame,controls,min_fit,hac_lag)
        row=dict(test=title,family=mode,horizon=horizon,source=x,target=y,**measured)
        records.append(row)
        predictions.extend(dict(test=title,family=mode,horizon=horizon,source=x,target_asset=y,**path) for path in paths)

    for first,second in s.PRICE_PAIRS:
        for source,target in ((first,second),(second,first)):
            for horizon in s.HORIZONS.values():
                joint=[]
                for position in month_ends:
                    left=panel.anchor(source,position,horizon); right=panel.anchor(target,position,horizon)
                    if left is not None and right is not None:
                        joint.append(dict(**right,source_mom=left['target_mom'],candidate=left['short_rel']))
                save(f'{source}→{target}','价格诊断',horizon,source,target,pd.DataFrame(joint),
                     ['target_mom','source_mom','market_mom','tech_mom'],s.THRESHOLDS['lead_hist_min'],max(3,ceil(horizon/21)))

    visible=states.prefix(observations,'2026-12-01')
    for entity,series,target,mode,_ in s.FUNDAMENTALS:
        sub=visible[visible.entity.eq(entity)&visible.series.eq(series)].sort_values(['period','published']).drop_duplicates('published')
        values=[]
        for _,group in sub.groupby(sub.basis.fillna(''),sort=False):
            chronological=group.sort_values('period')
            if mode=='difference':
                observed_prior=chronological.published.shift().lt(chronological.published)
                chronological=chronological.assign(candidate=chronological.value.diff().where(observed_prior))
            else:
                chronological=chronological.assign(candidate=chronological.value)
            values.extend(chronological.dropna(subset=['candidate']).to_dict('records'))
        for horizon in s.HORIZONS.values():
            samples=[]
            for row in values:
                t=panel.days.searchsorted(row['published'],side='right')
                f=panel.anchor(target,t,horizon)
                if f is not None:
                    samples.append(dict(**f,publication=row['published'],candidate=row['candidate']))
            frame=pd.DataFrame(samples).sort_values('publication').drop_duplicates('date') if samples else pd.DataFrame()
            lag=max(2,ceil(horizon/(10 if entity=='Census' else 63)))
            save(f'{entity}.{series}→{target}','产业观察',horizon,entity+'.'+series,target,frame,
                 ['target_mom','market_mom','tech_mom'],s.THRESHOLDS['industrial_hist_min'],lag)
    table=pd.DataFrame(records)
    table['holm_p']=table.groupby('family').hac_p.transform(lambda v:holm(v.to_numpy()))
    table['passes']=table.holm_p.lt(s.ALPHA)&table.oos_n.ge(s.MIN_OOS)&table.worst_half_oos_mse_edge.gt(0.)
    return table,pd.DataFrame(predictions)
