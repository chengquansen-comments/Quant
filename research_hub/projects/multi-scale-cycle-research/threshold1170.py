"""KNOWN-CUTOFF 1.0. Identify mechanical classification accuracy under independent monthly growth."""
from macro1055 import pd,np,out,history,Path
from math import pi,atan,sqrt
import gzip
def evaluate(d,y,x,method,k,h,actual,individual):
    dates=d.origin.to_numpy(dtype="datetime64[ns]")
    mature=d.mature.to_numpy(dtype="datetime64[ns]")
    n=np.searchsorted(mature,dates,side="left")
    at=np.flatnonzero(n>=60)
    assert np.all(mature[n[at]-1]<dates[at])
    truth=y[:,at];z=x[:,at]
    thresholds={"slower":z,"negative":np.zeros_like(z),"past_median":np.empty_like(z)}
    rates={name:np.empty_like(z) for name in thresholds}
    for j,i in enumerate(at):
        known=y[:,:n[i]]
        thresholds["past_median"][:,j]=np.median(known,axis=1)
        for name in rates:rates[name][:,j]=(known<thresholds[name][:,j,None]).mean(axis=1)
    dfs=[]
    for name,prob in rates.items():
        target=truth<thresholds[name]
        predict=prob>.5
        if method=="observed":
            if name=="slower":
                ref=actual[(actual.asset==k)&(actual.h==h)].set_index("origin")
                assert ref.index.equals(pd.DatetimeIndex(d.origin.iloc[at]))
                assert abs(ref.default.to_numpy()-prob[0]).max()<1e-8
                assert np.array_equal(ref.y.to_numpy(),target[0])
            individual.append(pd.DataFrame(dict(origin=d.origin.iloc[at],mature=d.mature.iloc[at],asset=k,h=h,task=name,n_train=n[at],
                    x=thresholds[name][0],real=truth[0],y=target[0],p=prob[0],forecast=predict[0])))
        scores=dict(accuracy=(predict==target).mean(axis=1),brier=((prob-target)**2).mean(axis=1),
               tp=(predict&target).sum(axis=1),fp=(predict&~target).sum(axis=1),fn=(~predict&target).sum(axis=1),
               tn=(~predict&~target).sum(axis=1),mean=prob.mean(axis=1),rate=target.mean(axis=1),extreme=((prob<.1)|(prob>.9)).mean(axis=1))
        dfs.append(pd.DataFrame(dict(asset=k,h=h,task=name,method=method,n=len(at),draw=np.arange(len(y)),**scores)))
    return dfs
def run():
    x=pd.read_csv("r1159/panel.csv",parse_dates=["origin","mature"]).query("regime=='fast'")
    ref=pd.read_csv("r1161/paths.csv.gz",parse_dates=["origin"]).query("task=='slower' and regime=='fast'")
    rng=np.random.default_rng(20261216)
    frames=[];individual=[];settings=[]
    for k,src in [("I","ipt"),("P","pcpi")]:
        f=history(src)
        months=pd.period_range("2004-01","2026-09",freq="M")
        rates=np.array([f.loc[u,u+1]-f.loc[u-1,u+1] for u in months])
        rates=rates[np.isfinite(rates)]
        info=dict(asset=k,n=len(rates),mean=np.mean(rates),std=np.std(rates),low=np.min(rates),high=np.max(rates))
        settings.append(info)
        calendar=pd.period_range("2004-01","2027-12",freq="M")
        for mode in ["observed","iid","normal"]:
            if mode!="observed":
                sample=rng.choice(rates,size=(2000,len(calendar))) if mode=="iid" else rng.normal(size=(2000,len(calendar)))
                cum=np.column_stack([np.zeros(2000),sample.cumsum(axis=1)])
            for h in [3,6,12]:
                d=x[(x.asset==k)&(x.h==h)].dropna(subset=["realized","single","preceding","earlier"]).sort_values("origin").reset_index(drop=True)
                if mode=="observed":
                    y=d.realized.to_numpy()[None,:]/h
                    past=d.carry.to_numpy()[None,:]/h
                else:
                    q=calendar.get_indexer(d.origin.dt.to_period("M"))
                    assert min(q)>=3 and max(q)+h+1<=len(calendar)
                    y=(cum[:,q+h+1]-cum[:,q+1])/h
                    past=(cum[:,q]-cum[:,q-3])/3
                frames.extend(evaluate(d,y,past,mode,k,h,ref,individual))
            print(k,mode,flush=True)
    a=pd.concat(frames,ignore_index=True)
    o=pd.concat(individual,ignore_index=True)
    out(o,"r1165/origins.csv")
    out(a[a.method=="observed"],"r1166/metrics.csv")
    q=o[o.task=="slower"].copy()
    q["span"]=pd.cut(q.p,np.linspace(0,1,11),include_lowest=True)
    out(q.groupby(["asset","h","span"],observed=True).agg(n=("p","size"),p=("p","mean"),actual=("y","mean")).reset_index(),"r1166/calibration.csv")
    out(pd.DataFrame(settings),"r1167/inputs.csv")
    path=Path("r1167/draws.csv.gz")
    path.write_bytes(gzip.compress(a.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    normal=[];tables=[]
    for (asset,h,task),v in a.groupby(["asset","h","task"]):
        observed=v[v.method=="observed"].iloc[0]
        for method in ["iid","normal"]:
            g=v[v.method==method]
            if method=="normal" and task=="slower":
                ideal=.5+atan(sqrt(h/3))/pi
                normal.append(dict(asset=asset,h=h,oracle=ideal,simulation=g.accuracy.mean(),median=g.accuracy.median(),
                                   actual=observed.accuracy))
            for metric in ["accuracy","brier","extreme"]:
                s=g[metric]
                tables.append(dict(asset=asset,h=h,task=task,method=method,metric=metric,observed=observed[metric],
                              p05=s.quantile(.05),mid=s.median(),p95=s.quantile(.95),at_least=(s>=observed[metric]).mean()))
    out(pd.DataFrame(normal),"r1168/analytic.csv")
    out(pd.DataFrame(tables),"r1169/compare.csv")
    clean=[]
    for (k,h,t),d in o.groupby(["asset","h","task"]):
        left=d.origin.dt.year;right=d.mature.dt.year
        for event,v in [("all",d),("exclude",d[(left>2021)|(right<2020)]),("central",d[d.p.between(.1,.9)])]:
            clean.append(dict(asset=k,h=h,task=t,scope=event,n=len(v),accuracy=(v.y==v.forecast).mean(),brier=((v.y-v.p)**2).mean()))
    out(pd.DataFrame(clean),"r1170/checks.csv")
if __name__=="__main__":run()
