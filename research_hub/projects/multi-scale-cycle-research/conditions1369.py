"""Forecast the interaction, retaining both unconditional columns and the predetermined credit phase."""
from conditions1367 import pd,np,store,out,etf,coins,events,h1,h2
from predict956 import nonoverlap
base=["event","asset","regime","h"]
S=["prior21","risk21","v1","v2","phase"]
C=S+["prior5","prior63","risk5","reaction","credit","risk","credit13","risk13"]
X=C+["interaction"]
def data():
    a=pd.read_csv(".local/windows953.csv")
    d=a[a.event.isin(events)&a.status.eq("ok")&a["mode"].isin(["base","delay"])&
       ((a.asset.isin(etf)&a.h.isin(h1))|(a.asset.isin(coins)&a.h.isin(h2)))].copy()
    for k in ["origin","mature","end"]:d[k]=pd.to_datetime(d[k],utc=True,format="mixed")
    s=pd.read_csv("r1366/inputs.csv")
    cols=["event","period","phase","delay","episode","version","timing","v1","v2","credit","risk","credit13","risk13","interaction"]
    variants=[]
    for name,lag,mode in [("main",0,"base"),("late",0,"delay"),("lag",7,"base"),("exact",0,"base")]:
        x=d[d["mode"]==mode].merge(s[s.delay.eq(lag)][cols],on=["event","period"],suffixes=("","_confirm"),validate="many_to_one")
        if name=="exact":x=x[x.timing.eq("timestamp")]
        assert np.allclose(x.v1,x.v1_confirm) and np.allclose(x.v2,x.v2_confirm)
        variants.append(x.assign(scenario=name))
    return pd.concat(variants,ignore_index=True).dropna(subset=X)
def fit(g):
    v=g.sort_values("origin")
    assert v.mature.is_monotonic_increasing and v.origin.is_unique
    n=np.searchsorted(v.mature.to_numpy(dtype="datetime64[ns]"),v.origin.to_numpy(dtype="datetime64[ns]"),side="left")
    ix=np.flatnonzero(n>=30)
    if not len(ix):return []
    z=v.iloc[ix][base+["period","scenario","phase","side","episode","origin","mature","end","version"]].copy()
    z["n_train"]=n[ix];z["last"]=v.mature.iloc[n[ix]-1].array
    assert (z["last"]<z.origin).all()
    z["separate"]=nonoverlap(z)
    y=np.column_stack([v.y.to_numpy()]+([np.log(v.rms.to_numpy())] if v.h.iloc[0]>=5 else []))
    assert np.isfinite(y).all()
    m=v[X].to_numpy()
    results=[]
    for i in ix:
        u=n[i];train=m[:u];target=y[:u]
        sd=train.std(axis=0);sd[sd<1e-12]=1;avg=train.mean(axis=0);mu=target.mean(axis=0)
        r=(train-avg)/sd;test=(m[i]-avg)/sd
        a=r.T@r+4*np.eye(r.shape[1]);b=r.T@(target-mu)
        pred=[]
        for columns in [S,C,S+["interaction"],X]:
            j=[X.index(k) for k in columns]
            pred.append(mu+test[j]@np.linalg.solve(a[np.ix_(j,j)],b[j]))
        results.append(np.column_stack([y[i],mu]+pred))
    p=np.stack(results)
    rows=[]
    for j,label in enumerate(["return","risk"][:y.shape[1]]):
        f=z.copy()
        f["measure"]=label
        f[["truth","U","S","C","Sx","Cx"]]=p[:,j,:]
        f["hold"]=np.log(v.risk21.to_numpy()[ix]) if j else 0.
        rows.append(f)
    return rows
def run():
    v=data()
    rows=[];log=[]
    for name,g in v.groupby(base+["scenario"]):
        outrows=fit(g)
        rows+=outrows
        log.append(dict(zip(base+["scenario"],name),eligible=len(g),n=len(outrows[0]) if outrows else 0))
    a=pd.concat(rows,ignore_index=True)
    out(pd.DataFrame(log),"r1368/coverage.csv")
    for k,f in a.groupby("measure"):
        store(f,f"r1369/{k}.csv.gz")
    print(a.groupby(["measure","scenario"]).size())
if __name__=="__main__":run()
