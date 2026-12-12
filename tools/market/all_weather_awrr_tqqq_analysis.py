"""Continuous-account diagnostics; all returns and labels on common dates."""
import numpy as np
import pandas as pd
from tools.market import all_weather_awrr_tqqq as a
from tools.market.all_weather_awrr_tqqq import V,O,FIX,SC,TQ,QA,QQ,DEFAULT,save,years,metrics,js

def riskdates(r,d,base):
    x=np.r_[1.,np.cumprod(1.+r)]
    u=1-x/np.maximum.accumulate(x)
    t=int(np.argmax(u))
    p=int(np.argmax(x[:t+1]))
    rec=np.flatnonzero(x[t:]>=x[p])
    return dict(peak=d[p-1] if p else base,trough=d[t-1] if t else base,recovery=d[t+rec[0]-1] if len(rec) and t else 'open')
def main():
    a.data()
    year=a.days.str[:4].astype(int).to_numpy()
    windows={'full':year>=2012,'initial':year<2017,'rolling':year>=2017,**{str(y):year==y for y in range(2012,2027)}}
    target=pd.read_csv(O/'targets.csv')
    rows=[];edges=[];risks=[];paired=[];events=[];influence=[];bootstrap=[]
    daily={}
    for k in V.index:
        f=pd.read_csv(O/f'daily/{k}.csv.gz',float_precision='round_trip')
        z=target[target.key==k]
        for fee,mode in SC:
            d=f[(f.fee==fee)&(f['mode']==mode)].reset_index(drop=True)
            r=metrics.returns(d)
            daily[k,fee,mode]=r
            prev=np.r_[1e5,d.nav.to_numpy()[:-1]]
            terms=d[['pnl_SPY','pnl_QQQ','pnl_TQQQ','pnl_TLT','pnl_IEF','pnl_GLD','pnl_DBC','reserve_pnl','cost']].values/prev[:,None]
            terms[:,-1]*=-1
            np.testing.assert_allclose(terms.sum(1),r,atol=2e-12,rtol=0)
            terms*=np.divide(np.log1p(r),r,out=np.ones_like(r),where=r!=0)[:,None]
            for label,i in windows.items():
                if label.isnumeric() and mode!='regular':continue
                s=d[i]
                n=years(s.date)
                q=z[z.execution.between(s.date.iloc[0],s.date.iloc[-1])]
                stat=metrics.risk_metrics(r[i],a.rf[i],n)
                pos=np.flatnonzero(i)[0]
                base=a.days.iloc[pos-1] if pos else 'initial'
                result=dict(key=k,version=V.at[k,'version'],window=label,fee=fee,mode=mode,first=s.date.iloc[0],last=s.date.iloc[-1],
                    sessions=len(s),**stat,**riskdates(r[i],s.date.tolist(),base),
                    turnover=d.turnover.values[i].sum()/n,turnover_ex_initial=d.turnover.values[i&(np.arange(len(i))>0)].sum()/n,
                    fees=s.cost.sum(),stock=s.stock.mean(),qqq=s.w_QQQ.mean(),tqqq=s.w_TQQQ.mean(),bill=s.w_BIL.mean(),exposure=s.exposure.mean(),max_exposure=s.exposure.max(),
                    stock_drift_over65=int((s.stock>.65+1e-9).sum()),max_abs_drift=s.drift.abs().max(),
                    beta_spy=np.cov(r[i],a.m.returns[a.m.start:,0][i])[0,1]/a.m.returns[a.m.start:,0][i].var(ddof=1),
                    beta_qqq=np.cov(r[i],a.m.returns[a.m.start:,5][i])[0,1]/a.m.returns[a.m.start:,5][i].var(ddof=1),
                    targets=len(q),fallback=(q.steps>0).sum(),k_down=((q.k>q.actual_k)&(q.actual_k>0)).sum(),
                    b_down=(q.actual_b<q.budget).sum(),bill_fallback=q.kind.isin(['cash','B-bill']).sum(),breach=q.breach.notna().sum(),
                    planned_rc=q.rc.mean(),predicted_vol=q.sigma.mean())
                rows.append(result)
                if mode=='regular' and fee==10 and not label.isnumeric():
                    tail=np.argsort(r[i])[:int(np.ceil(.05*i.sum()))]
                    p=terms[i].sum(0)/n
                    for j,name in enumerate(['SPY','QQQ','TQQQ','TLT','IEF','GLD','DBC','BIL','fee']):
                        log=terms[i,j]
                        risks.append(dict(key=k,window=label,component=name,annual_log=p[j],worst5_mean_log_loss=-log[tail].mean()))
                    assert abs(p.sum()-np.log1p(stat['cagr']))<1e-11
    x=pd.DataFrame(rows)
    ix=['window','fee','mode']
    x=x.merge(x[x.key.eq('A0')][ix+['daily_es95']].rename(columns={'daily_es95':'a0_es'}),on=ix)
    x=x.merge(x[x.key.eq('SPY')][ix+['cagr']].rename(columns={'cagr':'spy_cagr'}),on=ix)
    x['es_limit']=x.a0_es*1.05
    x['risk_ok']=(x.max_drawdown<=.157748)&(x.daily_es95<=x.es_limit)
    x['terminal']=x.risk_ok&(x.calmar>=.7207)&(x.cagr>=x.spy_cagr)&(x.breach==0)
    save(O/'comparison.csv',x[~x.window.str.isnumeric()])
    save(O/'annual.csv',x[x.window.str.isnumeric()])
    save(O/'contribution.csv',pd.DataFrame(risks))
    for window in ['rolling','full','initial']:
        i=windows[window]
        rf=a.rf[i];n=years(a.days[i])
        count=i.sum()
        L=63
        length=np.minimum(L,count-np.arange(0,count,L))
        idx=np.random.default_rng(3103).integers(0,count,size=(10000,len(length)))
        def draw(v):
            c=np.r_[0.,np.cumsum(np.tile(np.log1p(v),2))]
            return np.expm1((c[idx+length]-c[idx]).sum(axis=1)/n)
        for fee,mode in SC:
            for k in [TQ,*FIX]:
                r=daily[k,fee,mode][i]
                refs=['B','TQ-THIRD',QQ,QA,DEFAULT,'ROOM','A0'] if k==TQ else ['B','QQ-B'+str(int(V.at[k,'budget'])),'TQ-THIRD']
                for ref in refs:
                    v=daily[ref,fee,mode][i]
                    delta=metrics.cagr(r,n)-metrics.cagr(v,n)
                    pair=metrics.same_risk(r,v,rf,n)
                    paired.append(dict(key=k,reference=ref,window=window,fee=fee,mode=mode,delta=delta,**pair))
                    if k!=TQ or mode!='regular' or window=='initial':continue
                    difference=np.log1p(r)-np.log1p(v)
                    y=year[i]
                    pieces={j:difference[y==j].sum() for j in sorted(set(y))}
                    top=max(pieces,key=pieces.get)
                    for j,contrib in pieces.items():
                        kept=(y!=j)
                        influence.append(dict(window=window,fee=fee,reference=ref,excluded=j,top=j==top,contribution=contrib,
                          retained_log=difference[kept].sum(),delta_on_retained=metrics.cagr(r[kept],kept.sum()*n/count)-metrics.cagr(v[kept],kept.sum()*n/count)))
                    for lab,ar,av in [('raw',r,v),('matched',rf+pair['equal_risk_scale']*(r-rf),rf+pair['equal_risk_reference_scale']*(v-rf))]:
                        diff=draw(ar)-draw(av)
                        bootstrap.append(dict(window=window,fee=fee,reference=ref,method=lab,delta=metrics.cagr(ar,n)-metrics.cagr(av,n),
                          block=L,draws=10000,seed=3103,lo=np.quantile(diff,.025),hi=np.quantile(diff,.975),positive=(diff>0).mean()))
    for name,rec in [('pairs',paired),('influence',influence),('bootstrap',bootstrap)]:save(O/(name+'.csv'),pd.DataFrame(rec))
    perf=x.query('window=="rolling" and mode=="regular" and fee==10')
    print(perf[perf.key.isin([TQ,'B','TQ-THIRD',QQ,QA,DEFAULT,'ROOM','SPY','A0'])][['key','cagr','max_drawdown','daily_es95','risk_ok','breach','fallback','beta_spy']].round(5).to_string(index=False))
if __name__=='__main__':main()
