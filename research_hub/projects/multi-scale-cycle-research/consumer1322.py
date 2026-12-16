"""CONSUMER-CREDIT-CLOCK 1.0. Separate conditional attribution from common forecasts."""
from banks1316 import pd,np,out,nonoverlap,ridge,store,assess
def fit(v,j,k):
    other="firm" if j=="home" else "home"
    small=[k,k+"_prior",other+"_acc"]
    large=small+["income","sales"]+[q for q in ["I","P"] if q!=k]+["M","C","spread","slope","money","home_prior","firm_prior"]
    a=v.sort_values("origin").dropna(subset=large+[j+"_acc","hold","y"])
    assert a.origin.is_unique and a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.array.asi8,a.origin.array.asi8,side="left")
    ix=np.flatnonzero(n>=60)
    z=a.iloc[ix][["origin","start","end","mature","history","lag","target","h","y","hold"]].copy()
    z["source"]=j;z["n_train"]=n[ix];z["last"]=a.mature.iloc[n[ix]-1].values
    assert (z["last"]<z.origin).all()
    z["side"]=np.sign(a[j+"_acc"].to_numpy()[ix])
    z["separate"]=nonoverlap(z.assign(origin=z.start.dt.to_timestamp(),end=z.end.dt.to_timestamp(how="end")))
    y=a.y.to_numpy()
    z["U"]=[y[:n[i]].mean() for i in ix]
    for label,b in [("S",small),("C",large),("Sx",small+[j+"_acc"]),("Cx",large+[j+"_acc"])]:
        X=a[b].to_numpy()
        z[label]=[ridge(X[:n[i]],y[:n[i]],X[i]) for i in ix]
    return z
def run():
    a=pd.read_csv("r1318/inputs.csv")
    d=pd.read_csv("r1319/labels.csv")
    v=d.merge(a,on=["origin","lag"],validate="many_to_one")
    for k in ["origin","start","end","mature"]:v[k]=pd.PeriodIndex(v[k],freq="M")
    rows=[];paths=[]
    for (lag,k,h),g in v.groupby(["lag","target","h"]):
        for sample,r in [("all",g),("published",g[g.history=="published"])]:
            for j in ["home","firm"]:
                z=fit(r,j,k)
                z["sample"]=sample
                paths.append(z)
                rows.append(dict(lag=lag,source=j,target=k,h=h,sample=sample,**assess(z)))
    p=pd.concat(paths,ignore_index=True)
    same=p.groupby(["lag","target","h","sample","origin"])[["Sx","Cx"]]
    assert same.size().eq(2).all() and (same.max()-same.min()).abs().max().max()<1e-9
    store(p,"r1320/paths.csv.gz")
    m=pd.DataFrame(rows)
    out(m,"r1321/metrics.csv")
    summary=[];details=[]
    for (j,k,h),g in m.groupby(["source","target","h"]):
        assert len(g)==4
        a=g[(g["sample"]=="all")&(g.lag==3)].iloc[0]
        enough=g.outcome.ne("BLOCKED").all()
        ok=g.pass_screen.all()
        summary.append(dict(id=f"CONSUMER-{j}-{k}-{h}",asset=k,source=j,h=h,n=a.n,independent=a.full_span,public_n=g.n.min(),
            skill=a.C_gain,simple=a.S_gain,passed=g.pass_screen.sum(),pass_screen=ok,
            outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED"))
        v=p[(p.source==j)&(p.target==k)&(p.h==h)&(p["sample"]=="all")]
        q=v[v.groupby("origin").lag.transform("size")==2]
        for t,x in q.groupby("lag"):
            delta=(x.C-x.y)**2-(x.Cx-x.y)**2
            by_year=delta.groupby(x.origin.dt.year).sum()
            details.append(dict(source=j,target=k,h=h,lag=t,n=len(x),gain=delta.sum()/((x.C-x.y)**2).sum(),
               best=by_year.idxmax(),best_sum=by_year.max(),worst=by_year.idxmin(),worst_sum=by_year.min(),
               total=by_year.sum(),positive_years=(by_year>0).sum(),years=len(by_year)))
    out(pd.DataFrame(summary),"r1321/scores.csv");out(pd.DataFrame(details),"r1322/matched.csv")
    print(m.groupby(["sample","outcome"]).size(),len(p))
if __name__=="__main__":run()
