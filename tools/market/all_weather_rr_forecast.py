"""Frozen monthly-origin forecasts and paired inference for AW-RR."""
import json

import numpy as np
import pandas as pd

from tools.market.all_weather_rr import NAMES,OUT,STOCK
from tools.market.all_weather_stage1r import csv,js,s


SEG=('2008-2015','2016-2020','2021-2026')
LEVELS={'P-A':list(range(6)),'P-B':[6,1,2,3,4],'nonstock':[1,2,3,4]}
MODELS=tuple(f'{a}{j}' for a in 'EI' for j in range(6))
HORIZONS=(21,63,252)
SEED=20261211
FEATURES=tuple(dict.fromkeys(x for k,v in json.loads((OUT/'protocol.json').read_text('utf8'))['models'].items()
                           if k.startswith('I') for x in v))


def segment(d):
    return SEG[0 if d[:4]<='2015' else 1 if d[:4]<='2020' else 2]


def features(m,bars,delay):
    t=np.array(m.month_ends)-delay
    r=bars['r']
    ex=r-bars['rf'][:,None]
    path=np.log(bars['close'])
    cash=np.log(m.bill_close)
    data=np.full((len(t),len(NAMES),len(FEATURES)),np.nan)
    for i,j in enumerate(t):
        base=path[j-21]-path[j-210]
        re=path[j]-path[j-126]-(cash[j]-cash[j-126])
        rv=r[j-62:j+1].std(axis=0,ddof=1)*np.sqrt(252.)
        momentum_rank=np.r_[s.rv.ranks(re[:6]),s.rv.ranks(re[[6,1,2,3,4]])[0]]
        vol_rank=np.r_[s.rv.ranks(rv[:6]),s.rv.ranks(rv[[6,1,2,3,4]])[0]]
        elig=(momentum_rank<=2)&(vol_rank<=2)&(re>0.)
        elig[4] &= not bars['dbc_guard'][j]
        short=ex[j-251:j+1]
        vol=r[j-251:j+1].std(axis=0,ddof=1)*np.sqrt(252.)
        if j<252:
            continue
        annual=short.mean(axis=0)*np.sqrt(252.)
        sr=np.divide(annual,short.std(axis=0,ddof=1))
        sor=np.divide(annual,np.sqrt(np.mean(np.minimum(short,0.)**2,axis=0)))
        long=ex[j-755:j+1].mean(axis=0) if j>=756 else np.full(len(NAMES),np.nan)
        values=dict(hist756_excess_daily=long,hist252_excess_daily=short.mean(axis=0),hist252_vol=vol,
                    hist252_sharpe=sr,hist252_sortino=sor,base_momentum_sign=np.sign(base),
                    base_momentum_total=np.expm1(base),rv_excess126=re,rv_vol63=rv,
                    rv_momentum_rank=momentum_rank,rv_vol_rank=vol_rank,rv_eligible=elig)
        data[i]=np.column_stack([values[k] for k in FEATURES])
    return data


def nonoverlap(t,h):
    last=-1
    chosen=[]
    for j,origin in enumerate(t):
        if origin>=last:
            chosen.append(j)
            last=origin+h
    return np.asarray(chosen,dtype=int)


def labels(m,bars,h):
    t=np.array(m.month_ends)
    mature=t+h<len(m.dates)
    x=np.full((len(t),len(NAMES)),np.nan)
    valid=t[mature]
    cash=m.bill_close[valid+h]/m.bill_open[valid+1]
    x[mature]=bars['close'][valid+h]/bars['open'][valid+1]-cash[:,None]
    assert (t[mature]+h>t[mature]).all()
    return x,mature


def ridge(x,y,test):
    mu=x.mean(axis=0)
    sd=x.std(axis=0,ddof=1)
    sd=np.where(sd>1e-13,sd,1.)
    z=(x-mu)/sd
    coef=np.linalg.solve(z.T@z+np.eye(z.shape[1]),z.T@(y-y.mean()))
    return y.mean()+(test-mu)/sd@coef


def forecasts(out,m,bars,protocol):
    t=np.array(m.month_ends)
    dates=pd.DatetimeIndex(np.array(m.dates)[t])
    spec=protocol['models']
    hold={}
    compact=[]
    support=[]
    cuts=[]
    fold=[]
    for delay in (0,1):
        x=features(m,bars,delay)
        ready=np.isfinite(x).all(axis=(1,2))
        idx={n:FEATURES.index(n) for n in FEATURES}
        for h in HORIZONS:
            y,mature=labels(m,bars,h)
            preds={k:np.full_like(y,np.nan) for k in MODELS}
            fallback=np.zeros_like(y,dtype=bool)
            for year in sorted(set(dates.year)):
                cut=np.flatnonzero(dates.year==year)[0]
                fit=np.flatnonzero(ready&mature&(t+h<t[cut]))
                test=np.flatnonzero(ready&(dates.year==year))
                if not len(fit) or not len(test) or dates[fit[-1]]<dates[fit[0]]+pd.DateOffset(years=5):
                    continue
                assert t[fit[-1]]+h<t[test[0]]
                fold.append(dict(delay=delay,horizon=h,year=year,training_start=str(dates[fit[0]].date()),
                     last_training_origin=str(dates[fit[-1]].date()),latest_maturity=m.dates[t[fit[-1]]+h],
                     first_validation_origin=str(dates[test[0]].date()),train_months=len(fit),validation_months=len(test),
                     purged_before_fold=int(np.sum(ready&(t<t[cut])&(t+h>=t[cut])))))
                preds['E0'][test]=0.
                preds['E1'][test]=x[test,:,idx['hist756_excess_daily']]*h
                preds['E2'][test]=x[test,:,idx['hist252_excess_daily']]*h
                preds['E3'][test]=.5*(preds['E1'][test]+preds['E2'][test])
                preds['E4'][test]=preds['E1'][test]
                preds['E5'][test]=x[test,:,idx['hist252_sharpe']]
                for j,a in enumerate(NAMES):
                    feature=x[:,j,idx['base_momentum_sign']]
                    for val in (-1.,0.,1.):
                        pairs=fit[feature[fit]==val]
                        take=test[feature[test]==val]
                        if len(pairs)>=12 and len(nonoverlap(t[pairs],h))>=4:
                            preds['E4'][take,j]=y[pairs,j].mean()
                        else:
                            fallback[take,j]=True
                        cuts.append(dict(year=year,delay=delay,horizon=h,asset=a,state=val,mature_train_count=len(pairs),
                            nonoverlap_train_count=len(nonoverlap(t[pairs],h)),predictions=len(take),
                            fallback_to_E1=bool(len(pairs)<12 or len(nonoverlap(t[pairs],h))<4)))
                    for key in (k for k in MODELS if k.startswith('I')):
                        cols=[idx[n] for n in spec[key]]
                        preds[key][test,j]=ridge(x[fit,j][:,cols],y[fit,j],x[test,j][:,cols])
            good=mature&np.isfinite(preds['I5']).all(axis=1)
            ids=np.flatnonzero(good)
            independent=ids[nonoverlap(t[ids],h)]
            chosen=np.zeros(len(t),bool)
            chosen[independent]=True
            assert np.all(t[independent][1:]>=t[independent][:-1]+h)
            support.extend([
                dict(delay=delay,horizon=h,segment=g,origins=len(ds),nonoverlap=nc,first=ds[0] if ds else '',
                     last=ds[-1] if ds else '',effective_assets=6,macro_risk_groups=5,
                     equity_label_corr=np.corrcoef(y[ix][:,STOCK].T)[0,1] if len(ds)>2 else np.nan,
                     adjacent_label_overlap=np.mean(np.maximum(0.,h-np.diff(t[ix]))/h) if len(ds)>1 else np.nan,
                     time_unit='joint month-end, cross-asset rows are not independent')
                for g in ('all',*SEG)
                for ix in [ids if g=='all' else ids[np.array([segment(m.dates[j]) for j in t[ids]])==g]]
                for ds,nc in [([m.dates[j] for j in t[ix]],int(chosen[ix].sum()))]])
            for i in np.flatnonzero(np.isfinite(preds['I5']).all(axis=1)):
                for j,a in enumerate(NAMES):
                    compact.append(dict(origin=m.dates[t[i]],info_date=m.dates[t[i]-delay],delay=delay,horizon=h,
                      trade_start=m.dates[t[i]+1] if t[i]+1<len(m.dates) else None,
                      label_end=m.dates[t[i]+h] if mature[i] else None,mature=bool(mature[i]),asset=a,realized_excess=y[i,j],
                      segment=segment(m.dates[t[i]]),nonoverlap=bool(chosen[i]),e4_fallback=bool(fallback[i,j]),
                      **{k:v[i,j] for k,v in preds.items()}))
            hold[delay,h]=(preds,y,good,chosen)
    csv(out/'annual_training_folds.csv',fold)
    csv(out/'e4_training_state_support.csv',cuts)
    csv(out/'independent_sample_support.csv',support)
    csv(out/'walk_forward_predictions.csv',compact)
    csv(out/'return_forecast_registry.csv',[dict(method=x,definition=spec[x],main_gate=x=='I5',
         label='ranking only' if x=='E5' else 'absolute and ranking for frozen diagnostics') for x in MODELS])
    return hold,pd.DataFrame(support)


def ranks(a,b):
    a=pd.DataFrame(a).rank(axis=1).to_numpy()-((a.shape[1]+1)/2.)
    b=pd.DataFrame(b).rank(axis=1).to_numpy()-((b.shape[1]+1)/2.)
    v=np.linalg.norm(a,axis=1)*np.linalg.norm(b,axis=1)
    return np.divide(np.sum(a*b,axis=1),v,where=v>0.,out=np.full(len(v),np.nan))


def bootstrap(d,months,relative=None):
    d=np.asarray(d,dtype=float)
    assert np.isfinite(d).all()
    n=len(d)
    if not n:
        return dict(n=0)
    rng=np.random.default_rng(SEED+months)
    start=rng.integers(0,n,(2000,(n+months-1)//months))
    ix=((start[:,:,None]+np.arange(months))%n).reshape(2000,-1)[:,:n]
    raw=d[ix].mean(axis=1)
    stat=raw if relative is None else raw/np.asarray(relative)[ix].mean(axis=1)
    lower,upper=np.quantile(stat,[.025,.975])
    # Recenter paired date-loss differences under the null for a one-sided test.
    p=(1.+np.sum(raw-d.mean()>=d.mean()))/(len(raw)+1.)
    return dict(n=n,draws=len(raw),low=lower,high=upper,positive=np.mean(stat>0.),p_one_sided=p,
                observed=d.mean() if relative is None else d.mean()/np.mean(relative),effective_blocks=n//months)


def magnitude(x,y,benchmark):
    error=x-y
    mse=np.mean(error**2)
    return dict(mse=mse,mae=np.mean(abs(error)),bias=error.mean(),direction_accuracy=(np.sign(x)==np.sign(y)).mean(),
                corr=np.corrcoef(x.ravel(),y.ravel())[0,1] if np.std(x)>0. and np.std(y)>0. else np.nan,
                mse_gain_e0=1.-mse/np.mean(y*y),
                mse_gain_e1=1.-mse/np.mean((benchmark-y)**2))


def scoped(p,y,level):
    if level=='P-C':
        return p[:,5]-p[:,0],y[:,5]-y[:,0]
    return p[:,LEVELS[level]],y[:,LEVELS[level]]


def diagnostics(out,m,bars,hold,support):
    dates=np.asarray(m.dates)[list(m.month_ends)]
    groups=np.array([segment(d) for d in dates])
    annual=np.array([d[:4] for d in dates])
    scores,rankrows,ranklines,boot,inc,byyear=[],[],[],[],[],[]
    for (delay,h),(p,y,good,indep) in hold.items():
        if not good.any():
            continue
        for tag,mask in [('all',good),('nonoverlap',indep),*((v,good&(groups==v)) for v in SEG)]:
            if not mask.any():
                continue
            for level in (*LEVELS,'P-C'):
                for k,x in p.items():
                    a,b=scoped(x[mask],y[mask],level)
                    e,_=scoped(p['E1'][mask],y[mask],level)
                    i1,_=scoped(p['I1'][mask],y[mask],level)
                    f,_=scoped(p['I3'][mask],y[mask],level)
                    item=dict(level=level,model=k,delay=delay,horizon=h,subset=tag,dates=int(mask.sum()))
                    if k!='E5':
                        summary=magnitude(a,b,e)
                        scores.append(dict(**item,**summary,mse_gain_i3=1.-summary['mse']/np.mean((f-b)**2),
                                           mse_gain_i1=1.-summary['mse']/np.mean((i1-b)**2)))
                        if level=='P-A':
                            for j,n in enumerate(NAMES[:6]):
                                scores.append(dict(**(item|{'level':'asset','asset':n}),**magnitude(a[:,j],b[:,j],e[:,j]),
                                    mse_gain_i3=1.-np.mean((a[:,j]-b[:,j])**2)/np.mean((f[:,j]-b[:,j])**2)))
                    if level=='P-C':
                        if k=='E5':
                            scores.append(dict(**item,direction_accuracy=np.mean(np.sign(a)==np.sign(b)),
                                               corr=np.corrcoef(a,b)[0,1] if len(a)>1 and np.std(a)>0. and np.std(b)>0. else np.nan))
                        continue
                    ic=ranks(a,b)
                    active=np.isfinite(ic)
                    if active.any():
                        ordered=np.argsort(a[active],axis=1,kind='stable')
                        outcomes=b[active]
                        gap=outcomes[np.arange(len(ordered)),ordered[:,-1]]-outcomes[np.arange(len(ordered)),ordered[:,0]]
                        sd=np.std(ic[active],ddof=1) if active.sum()>1 else np.nan
                        rankrows.append(dict(**item,defined_ic_months=active.sum(),mean_ic=ic[active].mean(),std_ic=sd,
                                             ic_ratio=ic[active].mean()/sd if sd>0 else np.nan,positive_ic=np.mean(ic[active]>0.),
                                             high_minus_low=gap.mean()))
                        if tag=='all':
                            ranklines.extend(dict(**item,origin=d,rank_ic=v) for d,v in zip(dates[mask],ic,strict=True))
        for level in (*LEVELS,'P-C'):
            for k in ('E2','E3','E4','I1','I2','I3','I4','I5','E5'):
                for anchor in (('E0','E1','I3') if k=='I5' else ('I3','I1','E1') if k=='E4' else ('I3','E1') if k!='I3' else ('E1',)):
                    if k==anchor:
                        continue
                    a,b=scoped(p[k][good],y[good],level)
                    base,_=scoped(p[anchor][good],y[good],level)
                    pairs={}
                    if k!='E5':
                        x,z=(a-b)**2,(base-b)**2
                        x,z=(x.mean(axis=1),z.mean(axis=1)) if x.ndim==2 else (x,z)
                        pairs['mse']=(z-x,z)
                    if level!='P-C' and anchor!='E0':
                        ic,old=ranks(a,b),ranks(base,b)
                        pairs['rank_ic']=(ic-old,None)
                    if level!='P-C' and k=='I5' and anchor=='I3':
                        pairs['rank_ic_positive']=(ranks(a,b),None)
                    for name,(diff,scale) in pairs.items():
                        joint=np.isfinite(diff)
                        keys=dict(level=level,model=k,reference=anchor,delay=delay,horizon=h,metric=name)
                        wanted=good.copy()
                        wanted[good]=joint
                        d=diff[joint]
                        baseline=scale[joint] if scale is not None else None
                        if not len(d):
                            continue
                        selected=indep[wanted]
                        mean=lambda sel:float(d[sel].mean()/baseline[sel].mean() if baseline is not None else d[sel].mean()) if sel.any() else np.nan
                        unique=sorted(set(annual[wanted]))
                        high=max(unique,key=lambda v:d[annual[wanted]==v].sum())
                        rows=[dict(**keys,period=stage,delta=mean(groups[wanted]==stage)) for stage in SEG]
                        rows.extend(dict(**keys,period=z,delta=mean(mask)) for z,mask in [
                            ('all',np.ones(len(d),bool)),('nonoverlap',selected),('remove_max_year',annual[wanted]!=high)])
                        inc.extend([dict(**r,max_contribution_year=high,dates=len(d)) for r in rows])
                        if k in ('I5','E4','E5'):
                            for year in unique:
                                cur=annual[wanted]==year
                                byyear.append(dict(**keys,year=year,highest_contribution=year==high,
                                  paired_sum=d[cur].sum(),effect=mean(cur),leave_year_out=mean(~cur),dates=int(cur.sum())))
                            for block in (3,1,6):
                                boot.append(dict(**keys,variant='overlap',months_per_block=block,sessions_per_block=block*21,
                                                 **bootstrap(d,block,baseline)))
                            if selected.any():
                                boot.append(dict(**keys,variant='nonoverlap',months_per_block=1,sessions_per_block=h,
                                                 **bootstrap(d[selected],1,baseline[selected] if baseline is not None else None)))
    table=pd.DataFrame(scores)
    csv(out/'forecast_comparison.csv',table[table.level.isin(['P-A','asset','nonstock'])])
    csv(out/'group_level_forecast.csv',table[table.level.eq('P-B')])
    csv(out/'equity_relative_forecast.csv',table[table.level.eq('P-C')])
    rank=pd.DataFrame(rankrows)
    csv(out/'rank_ic_diagnostics.csv',rank)
    csv(out/'rank_ic_date_ledger.csv',ranklines)
    gains=pd.DataFrame(inc)
    intervals=pd.DataFrame(boot)
    csv(out/'incremental_information.csv',gains)
    csv(out/'bootstrap_uncertainty.csv',intervals)
    csv(out/'forecast_annual_influence.csv',byyear)
    overlap(out,m,bars,hold)
    return table,rank,gains,intervals,decide(out,table,rank,gains,intervals,support)


def overlap(out,m,bars,hold):
    x=features(m,bars,0)
    rows=[]
    left=['hist252_sharpe','hist252_sortino','hist252_vol','hist756_excess_daily','hist252_excess_daily']
    right=['base_momentum_sign','base_momentum_total','rv_excess126','rv_vol63','rv_momentum_rank','rv_vol_rank','rv_eligible']
    idx={k:FEATURES.index(k) for k in FEATURES}
    for j,a in enumerate((*NAMES,'QQQ_minus_SPY')):
        v=x[:,j] if j<len(NAMES) else x[:,5]-x[:,0]
        for p in left:
            for q in right:
                c=pd.DataFrame(dict(a=v[:,idx[p]],b=v[:,idx[q]])).dropna()
                rows.append(dict(asset=a,quality=p,basic_signal=q,paired_months=len(c),spearman=c.a.rank().corr(c.b.rank()),
                                 pearson=c.a.corr(c.b)))
    z=pd.DataFrame(rows)
    csv(out/'signal_overlap_audit.csv',z[z.asset.isin(NAMES)])
    csv(out/'equity_signal_overlap_audit.csv',z[z.asset.isin(['SPY','QQQ','Equity50','QQQ_minus_SPY'])])


def decide(out,table,rank,gains,intervals,support):
    m=table.query('level == "P-A" and model == "I5" and horizon == 63 and delay == 0 and subset == "all"').iloc[0]
    q=rank.query('level == "P-A" and model == "I5" and horizon == 63 and delay == 0 and subset == "all"').iloc[0]
    n=support.query('segment == "all" and delay == 0 and horizon == 63').iloc[0]
    def value(metric,reference,period='all',level='P-A',delay=0):
        z=gains[(gains.metric==metric)&(gains.reference==reference)&(gains.period==period)&(gains.level==level)&
                (gains.delay==delay)&(gains.horizon==63)&(gains.model=='I5')]
        return float(z.delta.iloc[0]) if len(z) else np.nan
    def ci(metric,reference):
        z=intervals[(intervals.metric==metric)&(intervals.reference==reference)&(intervals.level=='P-A')&
            (intervals.delay==0)&(intervals.horizon==63)&(intervals.model=='I5')&
            (intervals.months_per_block==3)&(intervals.variant=='overlap')]
        assert len(z)==1
        return z.iloc[0][['low','high','p_one_sided']].to_dict()
    tests={'mse':[('mse','E1'),('mse','I3')],'rank':[('rank_ic_positive','I3'),('rank_ic','I3')]}
    intervals_by_family={family:[ci(*x) for x in pair] for family,pair in tests.items()}
    pvals={k:max(z['p_one_sided'] for z in rows) for k,rows in intervals_by_family.items()}
    order=sorted(pvals,key=pvals.get)
    adj={order[0]:min(1.,pvals[order[0]]*2.),order[1]:min(1.,max(pvals[order[0]]*2.,pvals[order[1]]))}
    def jointly(pairs,**kwargs):
        return all(value(a,b,**kwargs)>0. for a,b in pairs)
    results={}
    for family,pairs in tests.items():
        gate=((m.mse_gain_e1>=.02 and m.mse_gain_i3>0.) if family=='mse' else
              (q.mean_ic>=.05 and q.positive_ic>=.55 and value('rank_ic','I3')>0.))
        sturdy=dict(nearby_segments=sum(jointly(pairs,period=z) for z in SEG)>=2,
             maximal_year_removal=jointly(pairs,period='remove_max_year'),delay=jointly(pairs,delay=1),
             nonoverlap=jointly(pairs,period='nonoverlap'),without_stock=jointly(pairs,level='nonstock'),
             enough_intervals=int(n.nonoverlap)>=30)
        strong=all(r['low']>0. for r in intervals_by_family[family]) and adj[family]<=.05
        results[family]=dict(point_gate=bool(gate),robust=sturdy,confidence_support=strong,
            p_holm=adj[family],intervals=intervals_by_family[family],
            status=('PASS' if strong else 'PROVISIONAL') if gate and all(sturdy.values()) else 'FAIL')
    final=dict(primary_63_dates=int(n.origins),independent_intervals=int(n.nonoverlap),first=n['first'],last=n['last'],
       I5_MSE_gain_vs_E1=m.mse_gain_e1,I5_MSE_gain_vs_I3=m.mse_gain_i3,I5_mean_rank_IC=q.mean_ic,
       I5_positive_rank_IC=q.positive_ic,I5_rank_IC_edge_vs_I3=value('rank_ic','I3'),gates=results,
       candidate='I5' if any(g['status']=='PASS' for g in results.values()) else None)
    js(out/'prediction_verdict.json',final)
    return final
