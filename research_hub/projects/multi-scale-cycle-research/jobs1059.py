"""EMPLOYMENT-TO-REAL 1.0. Avoid hindsight transformations and horizon pooling."""
from macro1055 import pd,np,Path,out,terms
from turn422 import ridge
from itertools import product
import gzip
inputs=["lag1","lag3","prior","last","center","dispersion","v1","v2"]
models=["S","C","Sx","Cx","first_only","revision_only"]
def path(z,trim,sample):
    g=z.dropna(subset=inputs+["y","hold"]).sort_values("origin")
    if sample=="clean":g=g[(g.mature.dt.year<2020)|(g.origin.dt.year>2021)]
    start=g.origin.array.asi8
    n=np.searchsorted(g.mature.array.asi8,start,side="left")
    test=np.flatnonzero(n>=60)
    y=g.y.to_numpy()
    x=g[inputs].to_numpy()
    rows=[]
    for i in test:
        t=n[i]
        train=x[:t].copy()
        a=x[i].copy()
        if trim:
            lo,hi=np.quantile(train[:,6:],[.01,.99],axis=0)
            train[:,6:]=np.clip(train[:,6:],lo,hi)
            a[6:]=np.clip(a[6:],lo,hi)
        preds=[]
        for cols in [[0,1,2],list(range(6)),[0,1,2,6,7],list(range(8)),list(range(7)),list(range(6))+[7]]:
            preds.append(ridge(train[:,cols],y[:t],a[cols]))
        rows.append(preds+[y[:t].mean()])
    v=g.iloc[test][["asset","origin","h","start","end","mature","y","hold","side"]].copy()
    v[models+["U"]]=np.array(rows)
    v["n_train"]=n[test];v["last"]=g.mature.iloc[n[test]-1].values
    assert (v["last"]<v.origin).all()
    v["transform"]="cap" if trim else "raw";v["sample"]=sample
    return v
def audit(v):
    start=v.start.array.asi8
    stop=v.end.array.asi8
    years=v.origin.dt.year.to_numpy()
    final=v.mature.dt.year.to_numpy()
    positive=sum(v.side>0);negative=sum(v.side<0)
    separate=np.zeros(len(v),bool);last=-1
    for j,q in enumerate(start):
        if q>last:separate[j]=True;last=stop[j]
    i,j=np.where(stop[:,None]<start[None,:])
    info=dict(n=len(v),independent=sum(separate),positive=positive,negative=negative,years=len(np.unique(years)))
    support=len(v)>=60 and min(positive,negative)>=10 and sum(separate)>=20 and info["years"]>=8
    v=v.copy();v["separate"]=separate
    ok=True
    for power in [2,1]:
        err=v[models+["U","hold"]].sub(v.y,axis=0).abs().pow(power)
        means=err.mean()
        suffix="_abs" if power==1 else ""
        info.update({k+suffix:n for k,n in means.items()})
        for b in ["S","C"]:
            ref=err[b].to_numpy()
            gap=ref-err[b+"x"].to_numpy()
            def gain(mask):return gap[mask].sum()/ref[mask].sum()
            pair=np.argmax(gap[i]+gap[j])
            keep=~np.isin(np.arange(len(v)),[i[pair],j[pair]])
            stats=dict(gain=gap.sum()/ref.sum(),drop=gain(keep),separate=gain(separate),
                       year=min(gain((years>t)|(final<t)) for t in range(years.min(),final.max()+1)),
                       clean=gain((years>2021)|(final<2020)))
            ok &= all(n>0 for n in stats.values()) and (power==1 or stats["gain"]>=.01)
            ok &= means[b+"x"]<min(means.U,means.hold)
            info.update({b+"_"+k+suffix:n for k,n in stats.items()})
    info.update(support=support,stable=ok,pass_screen=bool(support and ok))
    return v,info
def run():
    a=pd.read_csv("r1055/labels.csv")
    for col in ["origin","mature","start","end"]:a[col]=pd.PeriodIndex(a[col],freq="M")
    metrics=[];paths=[];parts=[]
    for (k,h),z in a.groupby(["asset","h"]):
        for sample,cap in product(["all","clean"],[False,True]):
            v,r=audit(path(z,cap,sample));paths.append(v)
            meta=dict(asset=k,h=h,sample=sample,transform=v["transform"].iloc[0])
            metrics.append(dict(**meta,**r))
            parts.append(dict(**meta,n=len(v),joint=r["C_gain"],first=1-r["first_only"]/r["C"],revision=1-r["revision_only"]/r["C"],
                              extra_revision=1-r["Cx"]/r["first_only"],extra_first=1-r["Cx"]/r["revision_only"]))
        print(k,h,flush=True)
    s=pd.DataFrame(metrics)
    d=pd.concat(paths,ignore_index=True)
    location=Path("r1056/paths.csv.gz");location.parent.mkdir(exist_ok=True)
    location.write_bytes(gzip.compress(d.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    out(s,"r1057/metrics.csv")
    same=[]
    for (sample,transform),v in d.groupby(["sample","transform"]):
        common=set.intersection(*[set(g.origin) for _,g in v.groupby(["asset","h"])])
        for (asset,h),g in v.groupby(["asset","h"]):
            q=g[g.origin.isin(common)]
            m=q[models+["U","hold"]].sub(q.y,axis=0).pow(2).mean()
            same.append(dict(sample=sample,transform=transform,asset=asset,h=h,n=len(q),S_gain=1-m.Sx/m.S,C_gain=1-m.Cx/m.C,**m.to_dict()))
    out(pd.DataFrame(same),"r1058/shared.csv")
    out(pd.DataFrame(parts),"r1059/components.csv")
    rows=[]
    for (k,h),g in s[s.h>0].groupby(["asset","h"]):
        ready=g.support.all();passed=g.pass_screen.all()
        rows.append(dict(id=f"JOBSMACRO-{k}-{h}",asset=k,h=h,n=g.n.min(),independent=g.independent.min(),skill=g.C_gain.min(),
                best=g.C_gain.max(),S_min=g.S_gain.min(),passes=g.pass_screen.sum(),pass_screen=passed,
                outcome="BLOCKED" if not ready else "EXPLORATORY" if passed else "REJECTED"))
    results=pd.DataFrame(rows)
    out(results,"r1059/scores.csv")
    print(len(d),results.outcome.value_counts(),results[results.passes>0])
if __name__=="__main__":run()
