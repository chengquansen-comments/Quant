"""Euler contributions and fixed one-point differences. No strategy ledger."""
from itertools import permutations
import json

import numpy as np
import pandas as pd

from tools.market.all_weather_rr import ASSETS,BIL,STRESS
from tools.market.all_weather_rr_forecast import FEATURES,bootstrap,features,nonoverlap,ranks
from tools.market.all_weather_stage1r import csv
from tools.market.all_weather_v21 import pipe_a


G=('Equity','TLT','IEF','GLD','DBC','BIL')


def expected(w,cov,mu):
    cw=cov@w
    sigma=np.sqrt(w@cw)
    me=mu@w
    gradient=mu/sigma-me*cw/(sigma**3)
    return me,sigma,me/sigma,gradient


def market_state(m,bars,t):
    r=np.c_[bars['r'][:,:6],bars['rf']]
    cov=pipe_a.estimate(r,t)*252.
    assert np.linalg.eigvalsh(cov)[0]>-1e-14
    base=r[t-209:t+1]
    beta=np.cov(base,rowvar=False)[0]/np.var(base[:,0],ddof=1)
    scenarios={}
    for k,(a,b) in STRESS.items():
        if b>m.dates[t]:
            continue
        sel=(np.asarray(m.dates)>=a)&(np.asarray(m.dates)<=b)
        if sel.any():
            scenarios[k]=np.prod(1.+r[sel],axis=0)-1.
    return cov,beta,scenarios


def routes(w,key):
    vectors=np.eye(len(ASSETS))
    equity=np.zeros(len(ASSETS))
    equity[[0,5]]=w[[0,5]]/w[[0,5]].sum() if w[[0,5]].sum()>0 else [.5,.5]
    targets=np.vstack([equity,vectors[[1,2,3,4,6]]])
    for a,b in permutations(range(len(G)),2):
        yield G[a],G[b],targets[b]-targets[a],'between'
    if key!='RR-B0':
        yield 'SPY','QQQ',vectors[5]-vectors[0],'within'
        yield 'QQQ','SPY',vectors[0]-vectors[5],'within'


def future(m,bars,t,h):
    if t+h>=len(m.dates):
        return None
    return np.c_[bars['close'][t+1:t+h+1,:6]/bars['open'][t+1,:6],m.bill_close[t+1:t+h+1]/m.bill_open[t+1]]


def realized(path,w,cash):
    values=path@w
    r=values/np.r_[1.,values[:-1]]-1.
    b=cash/np.r_[1.,cash[:-1]]-1.
    dev=r.std(ddof=1)*np.sqrt(252.)
    sr=(r-b).mean()*252./dev
    return np.array([values[-1]-1.,dev,sr])


def evaluate(out,m,bars,anchors,hold):
    x=features(m,bars,0)
    idx={k:FEATURES.index(k) for k in FEATURES}
    raw=x[:,:,idx['hist756_excess_daily']][:,:6]
    mid=x[:,:,idx['hist252_excess_daily']][:,:6]
    p,y,valid,independent=hold[0,63]
    risk,ret,sh,hi,local,inner,stress,scored=[],[],[],[],[],[],[],[]
    for d,t in enumerate(m.month_ends):
        date=m.dates[t]
        cov,beta,scenes=market_state(m,bars,t)
        path=future(m,bars,t,63)
        mu_map={k:252.*np.r_[a,0.] for k,a in [('E0',np.zeros(6)),('E1',raw[d]),('E2',mid[d]),('E3',.5*(raw[d]+mid[d]))]}
        mu_map|={k:252./63.*np.r_[p[k][d,:6],0.] for k in ('E4','I3','I5')}
        for name,W in anchors.items():
            w=W[d]
            cw=cov@w
            v=w@cw
            vv=w*cw
            sv=np.sqrt(v)
            np.testing.assert_allclose(vv.sum(),v,rtol=0.,atol=1e-13)
            key=dict(anchor=name,origin=date)
            for j,a in enumerate(ASSETS):
                risk.append(dict(**key,asset=a,weight=w[j],portfolio_ann_vol=sv,variance_contribution=vv[j],
                    marginal_ann_vol=cw[j]/sv,volatility_contribution=vv[j]/sv,risk_share=vv[j]/v,
                    equity_risk_share=vv[[0,5]].sum()/v))
            for model,mu in mu_map.items():
                if not np.isfinite(mu).all():
                    continue
                mean,vol,sharpe,grad=expected(w,cov,mu)
                before=realized(path,w,path[:,BIL]) if valid[d] and model in ('E1','I3','I5') else None
                for j,a in enumerate(ASSETS):
                    ret.append(dict(**key,asset=a,model=model,expected_ann_excess=mu[j],weight=w[j],EC=w[j]*mu[j]))
                    sh.append(dict(**key,asset=a,model=model,portfolio_excess=mean,portfolio_vol=vol,portfolio_sharpe=sharpe,gradient=grad[j]))
                for group,pos in zip(G,([0,5],[1],[2],[3],[4],[6]),strict=True):
                    hi.append(dict(**key,group=group,model=model,weight=w[pos].sum(),variance_contribution=vv[pos].sum(),
                       vol_contribution=vv[pos].sum()/sv,risk_share=vv[pos].sum()/v,expected_excess_contribution=(w*mu)[pos].sum(),
                       group_gradient=w[pos]@grad[pos]/w[pos].sum() if w[pos].sum()>1e-12 else np.nan))
                for sender,recipient,route,layer in routes(w,name):
                    step=.01*route
                    modified=w+step
                    groups=np.array([modified[[0,5]].sum(),modified[1:3].sum(),modified[3],modified[4]])
                    assert abs(modified.sum()-1.)<1e-12
                    ok=modified.min()>=-1e-12 and np.all(groups<=np.asarray([.50,.65,.30,.30])+1e-12)
                    if ok:
                        a,b,c,_=expected(modified,cov,mu)
                        vc=modified*(cov@modified)/b**2
                    else:
                        a=b=c=np.nan
                        vc=np.full(7,np.nan)
                    effect=dict(**key,sender=sender,recipient=recipient,model=model,layer=layer,feasible=bool(ok),
                        amount=.01,expected_excess_change=a-mean,expected_vol_change=b-vol,expected_sharpe_change=c-sharpe,
                        financed_gradient=route@grad,linearized_expected_sharpe_change=step@grad,
                        beta_change=step@beta if ok else np.nan,
                        equity_risk_share_change=vc[[0,5]].sum()-vv[[0,5]].sum()/v,
                        other_risk_share_changes=json.dumps({a:z for a,z in zip(ASSETS,vc-vv/v,strict=True)}) if ok else '',
                        worst_known_stress_return_change=min((step@v for v in scenes.values()),default=np.nan) if ok else np.nan,
                        available_stress_windows=len(scenes),one_transfer_10bp_cost=.00002)
                    (local if layer=='between' else inner).append(effect)
                    if model=='E1' and ok:
                        stress.extend(dict(**key,sender=sender,recipient=recipient,layer=layer,window=k,
                                      incremental_return=step@z) for k,z in scenes.items())
                    if ok and before is not None:
                        r=realized(path,modified,path[:,BIL])-before
                        scored.append(dict(**effect,label_end=m.dates[t+63],nonoverlap=bool(independent[d]),
                          future_local_return=r[0],future_local_vol_change=r[1],future_local_sharpe_change=r[2],
                          expected_63d_return_change=(a-mean)*.25))
    csv(out/'marginal_risk_contribution.csv',risk)
    csv(out/'marginal_return_contribution.csv',ret)
    csv(out/'marginal_sharpe_evaluation.csv',sh)
    csv(out/'hierarchical_marginal_efficiency.csv',hi)
    csv(out/'local_transfer_diagnostics.csv',local)
    csv(out/'equity_internal_transfer_diagnostics.csv',inner)
    csv(out/'local_transfer_stress_diagnostics.csv',stress)
    audit=pd.DataFrame(scored)
    csv(out/'marginal_efficiency_label_ledger.csv.gz',audit)
    z=marginal_scores(out,audit)
    return pd.DataFrame(risk),pd.DataFrame(ret),z


def marginal_scores(out,audit):
    rows,uncertainty=[],[]
    for (a,l,k),f in audit.groupby(['anchor','layer','model']):
        for subset,g in [('all',f),('nonoverlap',f[f.nonoverlap])]:
            if g.empty:
                continue
            for pred,actual,kind in [
                ('expected_63d_return_change','future_local_return','return'),
                ('expected_vol_change','future_local_vol_change','risk'),
                ('expected_sharpe_change','future_local_sharpe_change','sharpe')]:
                x,y=g[pred],g[actual]
                hit=(np.sign(x)==np.sign(y)).astype(float)
                joint=hit.groupby(g.origin).mean()
                bydate=[]
                for day,z in g.groupby('origin'):
                    q=ranks(z[pred].to_numpy()[None,:],z[actual].to_numpy()[None,:])[0]
                    bydate.append(q)
                corr=g[[pred,actual]].corr().iloc[0,1]
                rows.append(dict(anchor=a,layer=l,model=k,subset=subset,target=kind,observations=len(g),
                   independent_date_unit=g.origin.nunique(),direction_accuracy=joint.mean(),day_rank_ic=np.nanmean(bydate),
                   mae=np.mean(abs(x-y)),mse=np.mean((x-y)**2),correlation=corr))
                for block in ((1,) if subset=='nonoverlap' else (3,1,6)):
                    uncertainty.append(dict(anchor=a,layer=l,model=k,subset=subset,target=kind,months_per_block=block,
                                            metric='direction_accuracy_minus_0.5',**bootstrap(joint.to_numpy()-.5,block)))
    z=pd.DataFrame(rows)
    csv(out/'marginal_efficiency_forecast.csv',z)
    csv(out/'marginal_efficiency_uncertainty.csv',uncertainty)
    return z
