"""Same-window, same-cost Sortino / Calmar / Sharpe and tail evidence."""
import numpy as np
import pandas as pd
from tools.market import all_weather_awrr_roomtail as a
from tools.market.all_weather_awrr_roomtail import O,P,V,OLD,NEW,R,F,STEP,MEAN,ROOMONLY,AUX,SC,REG,LAG,metrics,years,js,save
from tools.market.all_weather_dest1_analysis import STRESS,s
RAT=['sortino','calmar','sharpe']
MET=['cagr',*RAT,'max_drawdown','daily_es95']
KEYS=OLD+NEW+[AUX]
def init():
    global frames,bank,windows,dates,rf,Y,targets,yr,orderdays
    a.load()
    dates,rf=a.days,a.rf
    Y=dates.str[:4].astype(int).values
    windows={'full':Y>0,'validation':Y>=2014,'2014-17':(Y>=2014)&(Y<=2017),'2018-21':(Y>=2018)&(Y<=2021),'2022-end':Y>=2022}
    windows.update({n:dates.between(*s.W[n]).values for n in STRESS})
    windows.update({str(y):Y==y for y in np.unique(Y)})
    targets={k:f.reset_index(drop=True) for k,f in pd.read_csv(O/'targets.csv').groupby('key')}
    yr=targets[STEP].execution.str[:4].astype(int).values
    orderdays=np.array(a.T)+1-a.m.start
    frames={};bank={}
    for k in KEYS:
        d=pd.read_csv((P if k==AUX else O)/f'daily/{k}.csv.gz',float_precision='round_trip')
        for (b,m),g in d.groupby(['bps','mode']):
            assert g.date.tolist()==dates.tolist()
            frames[k,b,m]=g.reset_index(drop=True)
            bank[k,b,m]=metrics.returns(g)
def ratios(r,cash,n):
    v=np.r_[1.,np.cumprod(1+r)]
    dd=(1-v/np.maximum.accumulate(v)).max()
    e=r-cash
    dn=np.sqrt(np.mean(np.minimum(e,0)**2))
    ann=np.expm1(np.log1p(r).sum()/n)
    return dict(cagr=ann,sortino=np.sqrt(252)*e.mean()/dn if dn else np.nan,calmar=ann/dd if dd else np.nan,
          sharpe=np.sqrt(252)*e.mean()/e.std(ddof=1) if e.std(ddof=1)>0 else np.nan,max_drawdown=dd,
          daily_es95=-np.sort(r)[:int(np.ceil(.05*len(r)))].mean())
def comparisons():
    rows=[];equal=[]
    for w,i in windows.items():
        span=years(dates[i]);cash=rf[i]
        for b,m in SC:
            def ret(k):return bank[k,b,m][i]
            stats={k:ratios(ret(k),cash,span) for k in KEYS if (k,b,m) in bank}
            es=stats['A0']['daily_es95']*1.05
            spy=a.m.returns[a.m.start:,0][i]
            for k,g in stats.items():
                frame=frames[k,b,m][i]
                rows.append(dict(key=k,version=V.at[k,'version'],window=w,bps=b,mode=m,first=frame.date.iloc[0],last=frame.date.iloc[-1],
                    sessions=len(frame),**g,return_total=np.expm1(np.log1p(ret(k)).sum()),turnover=frame.turnover.sum()/span,fees=frame.fee.sum(),
                    beta=np.cov(ret(k),spy)[0,1]/np.var(spy,ddof=1),stock=(frame.w_SPY+frame.w_QQQ).mean(),bill=frame.w_BIL.mean(),
                    es_limit=es,risk_ok=g['max_drawdown']<=.157748 and g['daily_es95']<=es))
            if w in ('full','validation'):
                for ref in [R,MEAN,'B',F]:
                    u,v=ret(STEP),ret(ref)
                    _,sx,sy=metrics.match_scales(u,v,cash)
                    for method,x,y in [('raw',u,v),('matched',cash+sx*(u-cash),cash+sy*(v-cash))]:
                        r=ratios(x,cash,span);p=ratios(y,cash,span)
                        equal.append(dict(window=w,bps=b,mode=m,reference=ref,method=method,
                           scale_STEP=sx if method=='matched' else 1.,scale_ref=sy if method=='matched' else 1.,
                           **r,**{'ref_'+j:p[j] for j in MET},**{'delta_'+j:r[j]-p[j] for j in MET}))
    x=pd.DataFrame(rows)
    cols=MET+['return_total','turnover','fees','beta','stock','bill']
    for k,tag in [(R,'ROOM'),('B','B'),(F,'F25'),(MEAN,'MEAN')]:
        ind=['window','bps','mode']
        q=x[x.key==k].set_index(ind)[cols]
        diff=x.set_index(ind)[cols]-q.reindex(pd.MultiIndex.from_frame(x[ind]))
        diff.index=x.index
        x=pd.concat([x,diff.add_prefix('vs_'+tag+'_')],axis=1)
    old=pd.read_csv(P/'comparison.csv')
    for row in old[old.key.isin([R,F,'B','SPY','A0',AUX])].itertuples():
        now=x[(x.key==row.key)&(x.bps==row.bps)&(x['mode']==row.mode)&(x.window==row.window)].iloc[0]
        np.testing.assert_allclose([now[j] for j in MET],[getattr(row,j) for j in MET],atol=1e-10,rtol=0)
    save(O/'comparison.csv',x[x.window.isin(['full','validation'])])
    save(O/'windows.csv',x[~x.window.isin(['full','validation'])])
    save(O/'matched.csv',pd.DataFrame(equal))
    return x
def sample_stat(r,c,span):
    n=r.shape[1];k=int(np.ceil(.05*n))
    e=r-c
    l=e.mean(axis=1)*np.sqrt(252)
    s=l/e.std(axis=1,ddof=1)
    so=l/np.sqrt(np.mean(np.minimum(0,e)**2,axis=1))
    lv=np.log1p(r).cumsum(axis=1)
    high=np.maximum.accumulate(np.maximum(lv,0),axis=1)
    dd=-np.expm1((lv-high).min(axis=1))
    ann=np.expm1(lv[:,-1]/span)
    tail=-np.partition(r,k-1,axis=1)[:,:k].mean(axis=1)
    return np.column_stack([ann,so,ann/dd,s,dd,tail])
def boot():
    rows=[]
    for w in ['validation','full']:
        use=windows[w];n=use.sum()
        cash=rf[use];span=years(dates[use])
        starts=np.random.default_rng(3103).integers(n,size=(10000,(n+62)//63))
        for fee in (10,20):
            def r(k):return bank[k,fee,'regular'][use]
            series={k:r(k) for k in [STEP,R,MEAN]}
            pairs=[]
            for ref in [R,MEAN]:
                _,x,y=metrics.match_scales(r(STEP),r(ref),cash)
                ids=[]
                for k,scale in [(STEP,x),(ref,y)]:
                    uid=k if abs(scale-1)<1e-13 else k+'_'+ref+'_matched'
                    if uid!=k:series[uid]=cash+scale*(r(k)-cash)
                    ids.append(uid)
                pairs.extend([(ref,'raw',STEP,ref),(ref,'matched',*ids)])
            draws={k:[] for k in series}
            for block in range(0,10000,128):
                ix=((starts[block:block+128,:,None]+np.arange(63))%n).reshape(-1,starts.shape[1]*63)[:,:n]
                c=cash[ix]
                for k,arr in series.items():draws[k].append(sample_stat(arr[ix],c,span))
            for ref,method,i,j in pairs:
                z=np.vstack(draws[i])-np.vstack(draws[j])
                u,v=ratios(series[i],cash,span),ratios(series[j],cash,span)
                for ix,k in enumerate(MET):
                    d=z[:,ix]
                    rows.append(dict(window=w,bps=fee,reference=ref,method=method,metric=k,estimate=u[k]-v[k],
                        lo=np.quantile(d,.025),hi=np.quantile(d,.975),positive=(d>0).mean(),draws=len(d),length=63,seed=3103))
            print('bootstrap',w,fee,flush=True)
    save(O/'bootstrap.csv',pd.DataFrame(rows))
    return pd.DataFrame(rows)

def attribution():
    support=[];totals=[];taildates=[];events=[];influence=[];monthly=[]
    dayidx=np.arange(len(dates))
    holdings=np.searchsorted(orderdays,dayidx,side='right')-1
    regime=targets[STEP].layer.to_numpy()
    isattack=regime[holdings]=='attack'
    atopen=np.isin(dayidx,orderdays)
    prior=np.maximum(0,holdings-atopen.astype(int))
    for b,m in REG:
        def array(k):return bank[k,b,m]
        def chunks(k):
            f=frames[k,b,m]
            x=f[['overnight','intraday','fee_drag']].values
            r=array(k)
            exact=np.divide(np.log1p(r),r,out=np.ones_like(r),where=r!=0)
            return x,x*exact[:,None]
        for w in ['full','validation']:
            cut=windows[w]
            n=int(np.ceil(cut.sum()*.05))
            sample=np.flatnonzero(cut)
            ix=sample[np.argsort(array(R)[cut])[:n]]
            shared=-(array(R)[ix]-array('B')[ix])
            gap=-(chunks(R)[0][ix,0]-chunks('B')[0][ix,0])
            own=ratios(array(R)[cut],rf[cut],years(dates[cut]))['daily_es95']-ratios(array('B')[cut],rf[cut],years(dates[cut]))['daily_es95']
            if w=='validation' and b==10:
                assert n==163 and isattack[ix].sum()==29 and len(set(holdings[ix][isattack[ix]]))==13
            for j in range(n):
                d=ix[j]
                taildates.append(dict(window=w,bps=b,date=dates.iloc[d],month=targets[STEP].execution.iloc[holdings[d]],
                  attack=isattack[d],prev_attack=regime[prior[d]]=='attack',rebal=atopen[d],loss_delta=shared[j],overnight=gap[j],after_open=shared[j]-gap[j]))
            for att in (True,False):
                p=isattack[ix]==att;q=(regime[prior[ix]]=='attack')==att
                support.append(dict(window=w,bps=b,attack=att,tail_days=n,days=p.sum(),months=len(set(holdings[ix][p])),
                    contribution=shared[p].sum()/n,gap_prev=gap[q].sum()/n,after_open=(shared[p]-gap[p]).sum()/n,
                    corrected=(gap[q].sum()+(shared[p]-gap[p]).sum())/n,own_date_gap=own))
            for left,right in [(STEP,R),(STEP,MEAN),(STEP,ROOMONLY),(STEP,F),(ROOMONLY,R),(STEP,'B')]:
                u,v=array(left),array(right)
                gross_left,ll=chunks(left);gross_right,lr=chunks(right)
                net=ll-lr
                rlog=np.log1p(u)-np.log1p(v)
                assert abs(net[cut].sum()-rlog[cut].sum())<1e-10
                # A second, exact decomposition separates gross market moves and costs.
                gu=u-gross_left[:,2];gv=v-gross_right[:,2]
                dg=np.log1p(gu)-np.log1p(gv)
                fee=rlog-dg
                saved=dg[cut&(gv<0)].sum()
                on_rise=dg[cut&(gv>=0)].sum()
                assert abs(saved+on_rise+fee[cut].sum()-rlog[cut].sum())<1e-10
                totals.append(dict(window=w,bps=b,key=left,ref=right,log_net=rlog[cut].sum(),down_saved=saved,missed_up=-on_rise,
                    fee_edge=fee[cut].sum(),gap_linked=net[cut,0].sum(),intraday_linked=net[cut,1].sum(),fee_linked=net[cut,2].sum(),
                    fee_usd=frames[left,b,m].fee[cut].sum()-frames[right,b,m].fee[cut].sum()))
                if w!='validation' or left!=STEP or right not in [R,MEAN,F]:continue
                def opens(k):
                    ret=array(k)
                    before=frames[k,b,m].overnight.values[orderdays]
                    op=np.r_[0.,np.log1p(ret).cumsum()][orderdays]+np.log1p(before)
                    return np.diff(np.r_[op,np.log1p(ret).sum()])
                d=opens(left)-opens(right)
                use=yr>=2014
                dev=(abs(targets[left][a.SY]-targets[right][a.SY]).max(axis=1)>1e-8).values
                boundary=rlog[cut].sum()-d[use].sum()
                for j in np.flatnonzero(use):
                    monthly.append(dict(reference=right,bps=b,first=targets[STEP].execution.iloc[j],layer=regime[j],adjusted=dev[j],log_delta=d[j]))
                parts=[]
                for ids in a.event_ids(dev):
                    i=ids[use[ids]]
                    if not len(i):continue
                    parts.append(dict(reference=right,bps=b,first=targets[STEP].execution.iloc[i[0]],
                        through=targets[STEP].execution.iloc[i[-1]+1] if i[-1]<221 else dates.iloc[-1],
                        months=len(i),left_censored=i[0]!=ids[0],right_censored=i[-1]==221,log_delta=d[i].sum()))
                events.extend(sorted(parts,key=lambda z:-z['log_delta']))
                byyear={j:rlog[Y==j].sum() for j in range(2014,2027)}
                best=max(byyear,key=byyear.get)
                largest=max([0]+[v['log_delta'] for v in parts])
                total=rlog[cut].sum()
                influence.append(dict(bps=b,reference=right,net=total,initial_gap=boundary,events=len(parts),year=best,
                    ex_year=total-max(0.,byyear[best]),ex_event=total-largest,ex_2020=total-byyear[2020],ex_2022=total-byyear[2022]))
    for n,rows in [('tail_dates',taildates),('tail_origin',support),('attribution',totals),('adjustments',events),
                   ('monthly_deltas',monthly),('influence',influence)]:save(O/(n+'.csv'),pd.DataFrame(rows))
    return pd.DataFrame(influence)

def decide(x,bo,diag):
    z=x[x.key==STEP].set_index(['window','bps','mode'])
    val=z.loc['validation',10,'regular']
    alt=z.loc['validation',20,'regular']
    top=z.loc['full',10,'regular']
    pred=pd.read_csv(O/'prediction_bootstrap.csv').iloc[0]
    tests=dict(risk=all(z.loc[t,c,m].risk_ok for t in ('full','validation') for c,m in REG),
        returns=all(g.vs_ROOM_cagr>=0 for g in [val,alt]),tail=all(g.vs_ROOM_daily_es95<0 for g in [val,alt]),
        ratios=sum(val['vs_ROOM_'+q]>0 for q in RAT)>=2,
        timing=val.vs_MEAN_daily_es95<0 and val.vs_MEAN_cagr>=0)
    d=diag.query("reference=='ROOM' and bps==10").iloc[0]
    low=bo.query('window=="validation" and bps==10 and reference=="ROOM" and metric=="cagr" and method=="raw"').iloc[0].lo
    stress=dict(prediction=pred.supported,delays=all(z.loc['validation',c,m].risk_ok for c,m in LAG),
         segments=sum(z.loc[t,10,'regular'].vs_ROOM_cagr>0 for t in ('2014-17','2018-21','2022-end'))>=2,
         exclusions=min(d.ex_year,d.ex_event,d.ex_2020,d.ex_2022)>=0,ci=low>0)
    equal=pd.read_csv(O/'matched.csv').query("reference=='ROOM' and mode=='regular' and window=='validation' and bps==10 and method=='matched'").iloc[0]
    prior=dict(full9=top.cagr>=.09,delta25=val.vs_ROOM_cagr>=.0025,equal=equal.delta_cagr>0,beats_B=val.vs_B_cagr>0 and alt.vs_B_cagr>0)
    terminal=dict(SPY=top.cagr>=x.query("key=='SPY' and window=='full' and mode=='regular' and bps==10").iloc[0].cagr,calmar=top.calmar>=.7207)
    boolean=lambda v:{k:bool(i) for k,i in v.items()}
    result=dict(status='STOP' if not all(tests.values()) else 'OBSERVE' if not all(stress.values()) else 'INDEPENDENT_REVIEW',
        strategy=STEP,main=boolean(tests),stress=boolean(stress),previous=boolean(prior),terminal=boolean(terminal),candidate=None,production_change=False)
    js(O/'verdict.json',result)
    print(result)
def main():
    init()
    x=comparisons()
    diag=attribution()
    bo=boot()
    decide(x,bo,diag)
if __name__=='__main__':main()
