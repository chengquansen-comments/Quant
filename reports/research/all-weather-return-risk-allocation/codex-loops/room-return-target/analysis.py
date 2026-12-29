"""在历史账本上做归因，强度匹配、年度剔除及未来标签诊断不参与下单。"""
from pathlib import Path
import argparse
import numpy as np, pandas as pd
from datetime import date
import experiment as ex
def run(p):
    def read(n):return pd.read_csv(p/(n+'.csv'))
    def save(n,rows):pd.DataFrame(rows).to_csv(p/(n+'.csv'),encoding='utf-8-sig',index=False)
    ex.build()
    names=ex.keys
    d=ex.dates
    v=read('nav')[names].values
    v=v/np.vstack([np.full(len(names),1e5),v[:-1]])-1
    rf=ex.rf[:,None]
    raw=pd.read_csv(p/'returns.csv.gz',float_precision='round_trip')
    assert np.max(np.abs(v-raw[[x+'_regular' for x in names]].values))<1e-12
    returns=raw[[x+'_regular' for x in names]].values
    log=np.log1p(returns)
    n,m=returns.shape
    full=ex.win['全期']
    tm=((date.fromisoformat(d[-1])-date.fromisoformat(d[0])).days+1)/365.2425
    def ann(z):return np.expm1(z.sum(axis=0)/tm)
    base=ann(log)
    controls=[];rates=[];pair=[];er=[]
    def scale(vec,goal):
        if vec.std()<=goal+1e-15:return 1.
        lo,hi=0.,1.
        for _ in range(48):
            md=(lo+hi)/2
            if (rf[:,0]+md*(vec-rf[:,0])).std()<=goal:lo=md
            else:hi=md
        return lo
    for j,k in enumerate(names):
        goal=min(returns[:,j].std(),returns[:,0].std())
        u=scale(returns[:,0],goal);w=scale(returns[:,j],goal)
        a=rf[:,0]+u*(returns[:,0]-rf[:,0])
        b=rf[:,0]+w*(returns[:,j]-rf[:,0])
        assert abs(a.std()-b.std())<1e-12
        pair.extend([np.log1p(a),np.log1p(b)])
        ra,rb=ann(pair[-2]),ann(pair[-1])
        controls.append(dict(key=k,ref_scale=u,scale=w,common_vol=goal*np.sqrt(252*n/(n-1)),ref_cagr=ra,cagr=rb,delta=rb-ra))
    save('equal_vol',controls)
    for j,k in enumerate(names):
        for y in sorted(set(ex.yr)):
            idx=ex.yr==y
            c=log[idx,j].sum()
            b=log[idx,0].sum()
            er.append(dict(key=k,year=y,ret=np.expm1(c),vs_room=np.expm1(c)-np.expm1(b),dd=ex.risk(returns[:,j],idx)['max_drawdown'],log_gain=c-b,after_deletion=(log[~idx,j]-log[~idx,0]).sum()))
    save('annual',er)
    periods=[]
    for a in pd.read_csv(ex.here/'windows.csv').iloc[3:].itertuples():
        idx=(d>=a.first)&(d<=a.last)
        for j,k in enumerate(names):
            diff=log[:,j]-log[:,0]
            periods.append(dict(key=k,event=a.window,start=d[idx][0],end=d[idx][-1],gain=diff[idx].sum(),after_deletion=diff[~idx].sum(),ret=np.expm1(log[idx,j].sum()),vs_room=np.expm1(log[idx,j].sum())-np.expm1(log[idx,0].sum())))
    save('events',periods)
    # A posteriori: users can only select the return of one of the 24 continuous net accounts each calendar month.
    month=np.array([a[:7] for a in d])
    msave=[]
    for mo in np.unique(month):
        idx=month==mo;vals=log[idx].sum(0)
        j=vals.argmax()
        msave.append(dict(month=mo,key=names[j],max_log=vals[j],room_log=vals[0]))
    save('hindsight',msave)
    upper=np.expm1(sum(x['max_log'] for x in msave)/tm)
    print('Calendar month unrealizable hindsight bound',upper)
    # Circular paired samples with synchronized starts and precisely n observations.
    def dist(vec,block):
        g=np.random.default_rng(3103)
        length=np.minimum(block,n-np.arange(0,n,block))
        c=np.vstack([np.zeros((1,vec.shape[1])),np.tile(vec,(2,1)).cumsum(0)])
        sims=[]
        for step in range(100):
            starts=g.integers(n,size=(100,len(length)))
            sims.append(np.expm1((c[starts+length]-c[starts]).sum(1)/tm))
        return np.vstack(sims)
    for block in (21,63,126):
        paths=[('net',log)]
        if block==63:paths.append(('paired_vol',np.stack(pair,axis=1)))
        for tag,path in paths:
            y=dist(path,block);point=ann(path)
            if tag=='net':
                change=y-y[:,[0]]
                point=point-point[0]
            else:
                change=y[:,1::2]-y[:,::2]
                point=point[1::2]-point[::2]
            width=np.quantile(np.abs(change[:,1:]-point[1:]).max(1),.95)
            for j in range(1,m):
                lo,hi=np.quantile(change[:,j],[.025,.975])
                rates.append(dict(key=names[j],basis=tag,days=block,reps=len(y),seed=3103,estimate=point[j],lo=lo,hi=hi,sim_low=point[j]-width,sim_high=point[j]+width,positive=(change[:,j]>0).mean()))
    save('bootstrap',rates)
    stats=read('results')
    sel=stats.loc[(stats.window=='全期')&(stats['mode']=='regular')].set_index('key')
    # Post-hoc accounting controls, not additional traded portfolios.
    horizon=ex.yr==2022
    f=pd.read_csv(p/'ledger.csv.gz',float_precision='round_trip')
    parts=[];br=[]
    for k,act in f.groupby('key',sort=False):
        vals=act[['pnl_'+h for h in ex.names]].values
        start=np.r_[1e5,act.nav.to_numpy()[:-1]]
        for per in ['2022','2022以外']:
            keep=horizon if per=='2022' else ~horizon
            w0=start[keep][0]
            q=np.r_[vals[keep].sum(0),-act.fee.to_numpy()[keep].sum()]/w0
            if per=='2022':
                assert abs(np.prod(1+returns[keep,names.index(k)])-1-q.sum())<1e-8
                parts.append(dict(key=k,**dict(zip(ex.names+['cost'],q)),ret=q.sum()))
            else:
                br.append(dict(key=k,relative_wealth=np.expm1(np.sum((log[:,names.index(k)]-log[:,0])[keep]))))
    save('attribution_2022',parts)
    save('ex2022',br)
    controls2=[]
    for a,b in [('FIRST','ROOM'),('FIRST','CASH'),('FIRST','ROT')]:
        x,y=sel.loc[a].BIL,sel.loc[b].BIL
        # add BIL to the lower-cash account only and retain its embedded costs
        target=max(x,y)
        sx=(1-target)/(1-x);sy=(1-target)/(1-y)
        ca=rf[:,0]+sx*(returns[:,names.index(a)]-rf[:,0])
        cb=rf[:,0]+sy*(returns[:,names.index(b)]-rf[:,0])
        qa=ex.risk(ca,full);qb=ex.risk(cb,full)
        controls2.append(dict(first=a,other=b,mean_bill=target,first_scale=sx,other_scale=sy,
                            first_cagr=qa['cagr'],other_cagr=qb['cagr'],delta=qa['cagr']-qb['cagr'],first_dd=qa['max_drawdown'],other_dd=qb['max_drawdown']))
    save('cash_diagnostic',controls2)
    acc=[]
    for j,k in enumerate(names):
        m0=sel.loc[k]
        press=stats.loc[(stats.key==k)&(stats.window=='全期')&stats['mode'].isin(['shares','weight','high'])]
        besty=max([z for z in er if z['key']==k],key=lambda z:z['log_gain'])
        bestw=max([z for z in periods if z['key']==k],key=lambda z:z['gain'])
        pos=sum(ex.risk(returns[:,j],ex.win[z])['cagr']>ex.risk(returns[:,0],ex.win[z])['cagr']+1e-12 for z in ['2014-17','2018-21','2022-end'])
        low=next((z['sim_low'] for z in rates if z['key']==k and z['basis']=='net' and z['days']==63),0.)
        dd=m0.max_drawdown<=ex.cap+1e-10
        sec=base[j]>=base[0]*1.1
        primary=base[j]>=base[0]+.1
        steady=bool((press.d_cagr>1e-12).all() and (press.max_drawdown<=ex.cap+1e-10).all())
        tests=[dd,sec,m0.daily_es95<=.0125855868934163,steady,besty['after_deletion']>0,bestw['after_deletion']>0,pos>=2,low>0,controls[j]['delta']>0]
        acc.append(dict(key=k,**{h:m0[h] for h in ['cagr','max_drawdown','sortino','calmar','sharpe','daily_es95','d_cagr','d_max_drawdown','d_sortino','d_calmar','d_sharpe','d_daily_es95']},terminal=1e5*np.exp(log[:,j].sum()),best_year=besty['year'],ex_year_log=besty['after_deletion'],best_event=bestw['event'],ex_event_log=bestw['after_deletion'],pos_segments=pos,
                 eq_vol_delta=controls[j]['delta'],sim_low=low,pressure_pass=steady,within_dd=dd,target_10pp=primary,target_relative=sec,target_10pct=base[j]>=.10,robust=all(tests)))
    save('screen',acc)
    out=[dict(label=y,cagr=a,terminal=1e5*(1+a)**tm,additional_log_bp_month=np.log((1+a)/(1+base[0]))*tm*1e4/len(msave)) for y,a in [('ROOM',base[0]),('相对提升10%',base[0]*1.10),('达到10%',.1),('同期标普',.11369306968428854),('提高10个百分点',base[0]+.1),('每个日历月事后最佳子账户',upper)]]
    save('goals',out)
    print(pd.DataFrame(acc).query('within_dd').nlargest(4,'cagr').to_string(index=False))
if __name__=='__main__':
    par=argparse.ArgumentParser()
    par.add_argument('--out',type=Path,default=ex.here/'replay')
    run(par.parse_args().out)

