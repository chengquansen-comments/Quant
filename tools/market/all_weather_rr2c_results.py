"""Historical screening, matched comparisons, attribution and uncertainty."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market.all_weather_awx2_analysis import base_arrays,bridge_weights
from tools.market.all_weather_awdr2 import moment
from tools.market.all_weather_dest1_analysis import PERIODS,STRESS,slices
from tools.market.all_weather_rr2c import BASE,dr,prev,replay,save
from tools.market.all_weather_stage1r import js,sha,years
from tools.market.all_weather_v21 import metrics,pipe_a


def read(out,key,full=False):
    columns=None if full else ['date','nav','bps','mode','turnover','cost',*prev.COLS]
    return pd.read_csv(out/'paths'/(key+'.csv.gz'),usecols=columns,float_precision='round_trip')


def realized(rc,w,r,spy,rf):
    y=moment(r,w,spy,rf)
    marginal=np.einsum('tij,tj->ti',rc,w)
    component=w*marginal
    y['EQUITY_RC']=np.mean(component[:,dr.EQ].sum(axis=1)/np.maximum(component.sum(axis=1),1e-18))
    return y


def collect(out,m,keys,ref,market_cov):
    d,windows=slices(m)
    rf=m.cash_returns[m.start:]
    records=[]
    paths={}
    for key in keys:
        for (bps,mode),f in read(out,key).groupby(['bps','mode']):
            r=metrics.returns(f)
            a,spy=ref[bps,mode]
            exposure=realized(market_cov,f[prev.COLS].to_numpy(),r,spy,rf)
            paths[key,bps,mode]=r
            _,scale,base=metrics.match_scales(r,a,rf)
            equal=rf+scale*(r-rf)
            equal_ref=rf+base*(a-rf)
            for name,(mask,_) in windows.items():
                if name!='全期' and (bps!=10 or mode!='regular'):
                    continue
                duration=years(d[mask])
                q=metrics.risk_metrics(r[mask],rf[mask],duration)
                records.append(dict(route=key,bps=bps,mode=mode,window=name,**q,
                    annual_turnover=f.loc[mask & f.date.ne(d.iloc[0]),'turnover'].sum()/duration,
                    costs_usd=f.cost[mask].sum(),equal_pair_CAGR=metrics.cagr(equal[mask],duration),
                    equal_parent_CAGR=metrics.cagr(equal_ref[mask],duration),scale=scale,parent_scale=base,
                    **{k+'_full':v for k,v in exposure.items()}))
    return pd.DataFrame(records),paths


def match(out,m,features,candidate,cov,spy):
    f=read(out,candidate).query("bps==10 and mode=='regular'")
    w=f[prev.COLS].to_numpy()
    rf=m.cash_returns[m.start:]
    target=realized(cov,w,metrics.returns(f),spy,rf)
    avg=w.mean(axis=0)
    eq=avg[dr.EQ].sum()
    defense=avg[1:5]/avg[1:5].sum()
    blank=np.zeros(len(m.dates),bool)
    cache={}
    def trial(x,axis):
        k=(round(x,9),axis)
        if k in cache:return cache[k]
        if axis=='gross':
            v=avg[:-1]*x/avg[:-1].sum()
        else:
            v=np.r_[x/2.,defense*max(0.,1.-avg[-1]-x),x/2.]
        for j in [dr.EQ,[1,2],[3],[4]]:
            cap=.65 if len(j)==2 else .30
            if v[j].sum()>cap:v[j]*=cap/v[j].sum()
        book={}
        for t,row in features.items():
            a=v.copy()
            limit=max(.55,row['euler'][0])
            if a.sum()>1e-7 and prev.euler(prev.collapse(a),row['cov'])[0]>limit:
                lo,hi=0.,1.
                for _ in range(24):
                    mid=(hi+lo)/2.
                    a[dr.EQ]=v[dr.EQ]*mid
                    if prev.euler(prev.collapse(a),row['cov'])[0]>limit:hi=mid
                    else:lo=mid
                a[dr.EQ]=v[dr.EQ]*lo
            book[t]=a
        g=dr.x1.replay(m,'match',book,blank,10)[0]
        values=realized(cov,g[prev.COLS].to_numpy(),metrics.returns(g),spy,rf)
        cache[k]=(book,values)
        return book,values
    rows=[]
    for label in ('STOCK','EQUITY_RC','CASH','VOL','BETA'):
        axis='gross' if label in ('CASH','VOL') else 'stock'
        grid=np.linspace(.01,1. if axis=='gross' else min(.65,1.-avg[-1]),11)
        losses=[trial(x,axis)[1][label]-target[label] for x in grid]
        options=list(grid)
        for i in range(1,len(grid)):
            if losses[i]*losses[i-1]>0.:continue
            lo,hi=grid[i-1:i+1]
            for _ in range(11):
                x=(lo+hi)/2.
                if (trial(x,axis)[1][label]-target[label])*losses[i-1]>0.:lo=x
                else:hi=x
            options.append((hi+lo)/2.)
        x=min(options,key=lambda s:abs(trial(s,axis)[1][label]-target[label]))
        book,v=trial(x,axis)
        key='MATCH-'+label
        replay(out,m,key,book,blank,'matched',features)
        rows.append(dict(route=key,target_route=candidate,metric=label,target=target[label],actual=v[label],
                         residual=v[label]-target[label],factor=x))
    save(out/'match_residuals.csv',pd.DataFrame(rows))
    return [v['route'] for v in rows]


def robustness(out,m,paths,best,refs,family):
    dates,windows=slices(m)
    rf=m.cash_returns[m.start:]
    yrs=years(dates)
    result=[]; influence=[]
    for ref in refs:
        a=paths[best,10,'regular']; b=paths[ref,10,'regular']
        _,sa,sb=metrics.match_scales(a,b,rf)
        for form,x,y in [('raw',a,b),('equal',rf+sa*(a-rf),rf+sb*(b-rf))]:
            logx=np.log1p(x); logy=np.log1p(y)
            for block in (21,63,126):
                n=len(x)
                lengths=np.minimum(block,n-np.arange(0,n,block))
                indices=np.random.default_rng(20261212+block).integers(n,size=(10000,len(lengths)))
                def sampled(v):
                    cumul=np.r_[0.,np.cumsum(np.tile(v,2))]
                    return np.expm1((cumul[indices+lengths]-cumul[indices]).sum(axis=1)/yrs)
                dist=sampled(logx)-sampled(logy)
                lo,hi=np.quantile(dist,[.025/family,1.-.025/family])
                result.append(dict(route=best,reference=ref,form=form,block=block,draws=len(dist),family=family,
                    CAGR_delta=metrics.cagr(x,yrs)-metrics.cagr(y,yrs),adjusted_low=lo,adjusted_high=hi,
                    low95=np.quantile(dist,.025),high95=np.quantile(dist,.975),positive_share=(dist>0).mean()))
            for name,(mask,kind) in windows.items():
                if name=='全期':continue
                diff=logx-logy
                influence.append(dict(reference=ref,form=form,window=name,kind=kind,
                    within_log_edge=diff[mask].sum(),remaining_log_edge=diff[~mask].sum(),sessions=mask.sum()))
    save(out/'paired_uncertainty.csv',pd.DataFrame(result))
    save(out/'period_influence.csv',pd.DataFrame(influence))
    return pd.DataFrame(result)


def walk_forward(out,m,books,guard,features,paths,new):
    """Fit only on the 1,260 returns realized by each annual decision close."""
    targets={k:pd.read_csv(out/'paths'/(k+'-targets.csv')).set_index('date') for k in new}
    active='RB40'
    year=None
    book={}
    folds=[]
    for t,anchor in books['RB40'].items():
        close=m.dates[t]
        y=m.dates[min(t+1,len(m.dates)-1)][:4]
        if year!=y:
            end=max(0,t-m.start+1)
            ranks=[]
            if end>=1260:
                sample=slice(end-1260,end)
                rf=m.cash_returns[t-1259:t+1]
                cap=1.05*metrics.risk_metrics(paths['A0',10,'regular'][sample],rf,5.)['daily_es95']
                for k in new:
                    q=metrics.risk_metrics(paths[k,10,'regular'][sample],rf,5.)
                    if q['max_drawdown']<=.157748 and q['daily_es95']<=cap:ranks.append((-q['cagr'],k))
            active=min(ranks)[1] if ranks else 'RB40'
            folds.append(dict(year=y,as_of=close,training_sessions=min(1260,end),qualified=len(ranks),route=active))
            year=y
        if active=='RB40':
            book[t]=anchor
        else:
            w=targets[active].loc[close,list(prev.SLEEVES[:-1])].to_numpy().copy()
            w[4]*=2. if guard[t] else 1.
            book[t]=dr.x1.expand(w,[.5,.5])
    replay(out,m,'WF-SELECT',book,guard,'joint',features)
    save(out/'walkforward_choices.csv',pd.DataFrame(folds))


def analyze(out,m,books,guard,features):
    new=sum([json.loads((out/(g+'_routes.json')).read_text('utf8')) for g in ('feasibility','joint')],[])
    dates,win=slices(m)
    market=np.c_[m.returns,m.cash_returns]
    cov=np.stack([pipe_a.estimate(market,t) for t in range(m.start-1,len(m.dates)-1)])
    ref={}
    for k in ('RB40','SPY'):
        for (b,mode),f in read(out,k).groupby(['bps','mode']):
            ref.setdefault((b,mode),[]).append(metrics.returns(f))
    comparison,paths=collect(out,m,[*BASE,*new],ref,cov)
    baseline=comparison.query('bps==10 and mode=="regular" and window=="全期"').set_index('route')
    allowed=baseline.loc[new].copy()
    es_cap=1.05*baseline.loc['A0','daily_es95']
    allowed['DD_ok']=allowed.max_drawdown<=.157748
    allowed['risk_ok']=allowed.DD_ok & (allowed.daily_es95<=es_cap)
    best=allowed.reset_index().sort_values(['risk_ok','DD_ok','cagr','route'],ascending=[False,False,False,True]).iloc[0].route
    files=[Path(__file__).with_name(n) for n in ('all_weather_rr2c.py','all_weather_rr2c_results.py',
             'all_weather_rr2c_joint.py','all_weather_rr2c_feasibility.py')]
    freeze=dict(selected=best,selection_scope='seen history, predeclared L1 selection rule',family=new,
            sha256={f.name:sha(f) for f in files},monthly_target_sha256=sha(out/'paths'/(best+'-targets.csv')),
            validation='fixed three cost levels, original segments, two delays, five separately matched controls, 21/63/126 blocks, both nominal and equal risk, leaveouts')
    pin=out/'selection_freeze.json'
    if pin.exists():assert json.loads(pin.read_text('utf8'))==freeze
    else:js(pin,freeze)
    controls=match(out,m,features,best,cov,paths['SPY',10,'regular'])
    walk_forward(out,m,books,guard,features,paths,new)
    controls_frame,control_paths=collect(out,m,[*controls,'WF-SELECT'],ref,cov)
    paths.update(control_paths)
    comparison=pd.concat([comparison,controls_frame],ignore_index=True)
    save(out/'comparison.csv',comparison)
    refs=['A0','RB40','B',*controls]
    boot=robustness(out,m,paths,best,refs,len(new))
    components=[]
    for k in new:
        f=read(out,k,True).query('bps==10 and mode=="regular"')
        r,p,_,_=base_arrays(f)
        for reference in ('A0','RB40','B') if k==best else ('RB40',):
            q=read(out,reference,True).query('bps==10 and mode=="regular"')
            base,rp,_,_=base_arrays(q)
            for label in ('全期',*PERIODS,*STRESS):
                mask=win[label][0]
                comp=(p-rp)[mask].T@bridge_weights(base[mask],r[mask])
                gap=np.prod(1+r[mask])-np.prod(1+base[mask])
                assert abs(gap-comp.sum())<2e-9
                components.append(dict(route=k,reference=reference,window=label,total_wealth_edge=gap,
                                 **dict(zip([*dr.ASSETS,'fees'],comp,strict=True))))
    save(out/'attribution.csv',pd.DataFrame(components))
    from tools.market.all_weather_rr2c_report import report
    report(out,comparison,paths,boot,new,best,m)
