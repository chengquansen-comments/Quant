"""TURN-REACTION 1.0. As-of comparisons only, paired dates are retrospective."""
from predict956 import pd,np,out,nonoverlap
import gzip
from pathlib import Path
metrics=["change","positive","risk"]
def paths():
    f=pd.read_csv("r1027/phases.csv")
    y=pd.concat([pd.read_csv(f"r{i}/labels.csv") for i in [1028,1029]],ignore_index=True)
    for k in ["origin","end","mature"]:y[k]=pd.to_datetime(y[k],format="mixed",utc=True)
    z=[]
    sequence=f.set_index(["q","k","band"])
    for (asset,h),g in y.groupby(["asset","h"]):
        d=g.sort_values("origin")
        ix=d.q.to_numpy()
        o=d.origin.to_numpy(dtype="datetime64[ns]")
        m=d.mature.to_numpy(dtype="datetime64[ns]")
        before=m[None,:]<o[:,None]
        assert not np.triu(before).any()
        for metric in metrics:
            if metric=="risk" and h==1:continue
            t=d[metric].to_numpy()
            assert np.isfinite(t).all()
            for (k,b),part in f.groupby(["k","band"]):
                ctx=part.set_index("q").loc[ix]
                stages=ctx.stage.to_numpy()
                phase=ctx.prior.to_numpy()
                mask=(phase[None,:]==phase[:,None])&(stages[None,:]=="other")&before
                for i in np.flatnonzero((stages=="watch")|(stages=="confirm")):
                    a=d.iloc[i]
                    y0=t[before[i]];y1=t[mask[i]]
                    z.append(dict(asset=asset,h=h,k=k,band=b,side=-phase[i],stage=stages[i],measure=metric,
                           q=ix[i],origin=a.origin,end=a.end,mature=a.mature,truth=t[i],past=len(y0),peers=len(y1),
                           unconditional=t[i]-y0.mean() if len(y0)>=4 else np.nan,
                           conditional=t[i]-y1.mean() if len(y1)>=4 else np.nan))
    return pd.DataFrame(z)
def summary(v,col):
    d=v.dropna(subset=[col]).sort_values("origin")
    n=len(d)
    if not n:return dict(n=0)
    r=d[col].to_numpy()
    keep=np.argsort(-abs(r),kind="stable")[2:]
    clean=(d.origin.dt.year>2021)|(d.mature.dt.year<2020)
    dis=nonoverlap(d)
    return dict(n=n,years=d.origin.dt.year.nunique(),avg=r.mean(),median=np.median(r),above=(r>0).sum(),ties=(r==0).sum(),
          trimmed=np.mean(r[keep]) if n>2 else np.nan,clean=d.loc[clean,col].mean(),distinct=sum(dis),separate=r[dis].mean())
def run():
    a=paths()
    path=Path("r1030/observations.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(a.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    cols=["asset","k","band","side","stage","measure"]
    row=[]
    for key,d in a.groupby(cols):
        expected=5 if key[-1]=="risk" else 6
        dates={q for q,n in d.groupby("q").size().items() if n==expected}
        for h,v in d.groupby("h"):
            for scope,s in [("available",v),("same",v[v.q.isin(dates)])]:
                raw=s.truth.to_numpy()
                r=dict(zip(cols,key),h=h,scope=scope,observed=len(s),raw=np.mean(raw) if len(raw) else np.nan)
                for lab in ["unconditional","conditional"]:
                    r.update({lab+"_"+name:value for name,value in summary(s,lab).items()})
                row.append(r)
    table=pd.DataFrame(row)
    out(table,"r1030/summary.csv")
    k=["asset","k","band","side","measure","h"]
    b=a[a.stage=="watch"].copy()
    b["next"]=(pd.PeriodIndex(b.q,freq="Q")+1).astype(str)
    c=a[a.stage=="confirm"].rename(columns={"q":"next"})
    v=b.merge(c,on=k+["next"],suffixes=("","_later"),validate="one_to_one")
    v["overlap"]=v.origin_later<v.end
    v["difference"]=v.truth_later-v.truth
    out(v.groupby(k).agg(n=("q","size"),overlap=("overlap","sum"),early=("truth","mean"),later=("truth_later","mean"),
          delta=("difference","mean"),med=("difference","median")).reset_index(),"r1031/pairs.csv")
    main=table[(table.scope=="available")&(table.band==0)&(table.measure=="change")]
    out(main.groupby(["asset","k","stage"]).agg(min_n=("observed","min"),max_n=("observed","max"),
                    max_clean=("conditional_n","max"),max_distinct=("conditional_distinct","max")).reset_index(),"r1032/support.csv")
    print(len(a),len(row),len(v))
if __name__=="__main__":run()
