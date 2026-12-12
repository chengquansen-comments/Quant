"""Diagnostics for AW-RR-MIXGRID. Historical research only."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from tools.market.all_weather_awrr_mixgrid import OUT,V,B,metrics,save,years,verified,sha,js,COST,W
from tools.market.all_weather_dest1_analysis import STRESS,PERIODS,s

def analyse():
    dates=pd.read_csv(OUT/'days.csv')
    rf=dates.bil.to_numpy()
    span=years(dates.date)
    x=pd.read_csv(OUT/'replays.csv').merge(V.reset_index(),validate='many_to_one')
    assert len(x)==800
    anchors=pd.read_csv(verified('comparison.csv'))
    anchors=anchors.query('window=="全期"').set_index(['route','bps','mode'])
    nav={}
    for b in V.budget.unique():
        with np.load(OUT/f'book/nav{b}.npz') as z:
            nav.update({i:z[i] for i in z})
    def path(k,c=10,m='regular'):
        v=nav[f'{k}_{c}_{m}']
        return v/np.r_[1e5,v[:-1]]-1.
    result=[]
    for row in x.itertuples():
        k,c,m=row.route,row.bps,row.mode
        a,base=path(k,c,m),path(B,c,m)
        es=anchors.at[('A0',c,m),'daily_es95']*1.05
        spy=anchors.at[('SPY',c,m),'cagr']
        lim=row.daily_es95<=es and row.max_drawdown<=.157748
        allowed=row.breaches==row.fallback
        y=np.r_[1.,np.cumprod(1+a)]
        assert abs(row.max_drawdown-(1-y/np.maximum.accumulate(y)).max())<1e-10
        assert abs(row.daily_es95+np.sort(a)[:233].mean())<1e-11
        assert abs(row.cagr-metrics.cagr(a,span))<1e-11
        result.append(dict(delta=row.cagr-metrics.cagr(base,span),es_limit=es,dd_es=lim,
                   admissible=lim and allowed,spy_gap=spy-row.cagr,terminal=lim and allowed and row.cagr>=spy and row.calmar>=.7207,
                   **metrics.same_risk(a,base,rf,span)))
    x=pd.concat([x,pd.DataFrame(result)],axis=1)
    save(OUT/'comparison.csv',x)
    primary=x.query('bps==10 and mode=="regular"').set_index('route').copy()
    masks={key:dates.date.between(*s.W[key]).values for key in (*PERIODS,*STRESS)}
    years_seen=list(dates.date.str[:4].unique())
    masks.update({v:dates.date.str.startswith(v).values for v in years_seen})
    bydate=[]
    n=len(rf)
    L=63
    lens=np.minimum(L,n-np.arange(0,n,L))
    starts=np.random.default_rng(4080).integers(0,n,size=(10000,len(lens)))
    def draw(a):
        c=np.r_[0.,np.cumsum(np.tile(np.log1p(a),2))]
        return np.expm1((c[starts+lens]-c[starts]).sum(axis=1)/span)
    base=path(B)
    ref=draw(base)
    peak=np.zeros(len(ref))
    stats=[]
    for k,r in primary.iterrows():
        a=path(k)
        log=np.log1p(a)-np.log1p(base)
        contrib={}
        for label,use in masks.items():
            q=metrics.risk_metrics(a[use],rf[use],years(dates.date[use]))
            contrib[label]=log[use].sum()
            bydate.append(dict(route=k,window=label,first=dates.date[use].iloc[0],last=dates.date[use].iloc[-1],
                               log_delta=contrib[label],**q))
        y=max(years_seen,key=contrib.get)
        z=max(STRESS,key=contrib.get)
        d=draw(a)-ref
        peak=np.maximum(peak,abs(d-r.delta))
        g=x[x.route==k]
        def ld(b,f):return (np.log1p(path(f'{r.policy}-R{b}-Q{f}'))-np.log1p(base)).sum()/span
        budget=ld(r.budget,50)
        split=ld(40,r.qqq)
        stats.append(dict(route=k,positive_segments=sum(contrib[t]>1e-10 for t in PERIODS),
                     best_year=y,ex_year_log=log.sum()-contrib[y],best_event=z,ex_event_log=log.sum()-contrib[z],
                     budget_log_pa=budget,split_log_pa=split,interaction_log_pa=log.sum()/span-budget-split,
                     lo95=np.quantile(d,.025),hi95=np.quantile(d,.975),p_positive=(d>0).mean(),
                     min_delta=g.delta.min(),all5_ok=g.admissible.all(),max_dd5=g.max_drawdown.max(),
                     cagr20=g[g.bps==20].cagr.iloc[0],lag1=g[g['mode']==COST[3][1]].cagr.iloc[0],
                     lag2=g[g['mode']==COST[4][1]].cagr.iloc[0]))
    primary=primary.join(pd.DataFrame(stats).set_index('route'))
    width=np.quantile(peak,.95)
    primary['sim_lo']=primary.delta-width
    primary['sim_hi']=primary.delta+width
    primary['stock_qqq_share']=primary.capital_qqq/primary.capital_stock
    save(OUT/'summary.csv',primary.reset_index())
    save(OUT/'periods.csv',pd.DataFrame(bydate))
    print(primary.query('policy=="safe" and admissible').nlargest(7,'cagr')[['cagr','max_drawdown','daily_es95','lo95','hi95','sim_lo','sim_hi','all5_ok','equal_risk_delta_cagr','positive_segments','min_delta','ex_year_log','ex_event_log','stock_qqq_share']].to_string())
    print('simultaneous width',width,'full robustness',primary.query('policy=="safe" and all5_ok').nlargest(5,'cagr').index.tolist())
if __name__=='__main__':analyse()
