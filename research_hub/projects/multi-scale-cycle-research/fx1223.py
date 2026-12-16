"""EURO-POLICY-RELEASE 1.0. Separate policy-window observations and delayed reference rates."""
from euro1220 import pd,np,out,Path,nonoverlap
from effects959 import indices,variables
from turn422 import ridge
import gzip
keys=["asset","window","sample","h","measure"]
def forecast(g,name):
    v=g.sort_values("origin")
    if name=="exclude":v=v[v.period!="2014-09-04"]
    s=["recent","risk"]
    c=s+["short","risk5","medium","risk63","move","currency"]
    m=v.mature.to_numpy(dtype="datetime64[ns]");o=v.origin.to_numpy(dtype="datetime64[ns]")
    n=np.searchsorted(m,o,side="left")
    ix=np.flatnonzero(n>=60)
    assert (m[1:]>m[:-1]).all() and (m[n[ix]-1]<o[ix]).all()
    labels=["return"] if g.h.iloc[0]==1 else ["return","risk"]
    y=v.y.to_numpy()
    Y=np.column_stack([y]+([np.log(v.rms.to_numpy())] if len(labels)==2 else []))
    estimates={}
    for label,features in [("S",s),("C",c),("Sx",s+["v1","v2"]),("Cx",c+["v1","v2"])]:
        X=v[features].to_numpy()
        preds=[]
        for i in ix:
            train=X[:n[i]]
            mu=train.mean(axis=0);sd=train.std(axis=0);sd[sd<1e-12]=1
            z=(train-mu)/sd;t=Y[:n[i]]
            p=t.mean(axis=0)+(X[i]-mu)/sd@np.linalg.solve(z.T@z+4*np.eye(z.shape[1]),z.T@(t-t.mean(axis=0)))
            if i==ix[0] or i==ix[-1]:assert abs(p[0]-ridge(train,t[:,0],X[i]))<1e-8
            preds.append(p)
        estimates[label]=np.array(preds)
    rows=[]
    for j,tag in enumerate(labels):
        a=v.iloc[ix][["period","asset","window","h","mode","origin","end","mature","side"]].copy()
        a["last"]=pd.to_datetime(m[n[ix]-1]);a["n_train"]=n[ix]
        a["measure"]=tag;a["sample"]=name
        a["truth"]=Y[ix,j];a["U"]=[Y[:n[i],j].mean() for i in ix]
        a["hold"]=0 if j==0 else np.log(v.risk.to_numpy()[ix])
        for key,q in estimates.items():a[key]=q[:,j]
        a["separate"]=nonoverlap(a)
        rows.append(a)
    return rows
def run():
    x=pd.read_csv(".local/ea1220.csv",parse_dates=["origin","end","mature"])
    d=pd.concat([p for k,g in x.groupby(["asset","h","window","mode"]) for label in ["full","exclude"] for p in forecast(g,label)],ignore_index=True)
    assert (d["last"]<d.origin).all() and d.notna().all().all()
    path=Path("r1221/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(d.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    late={k:v for k,v in d[d["mode"].eq("delay")].groupby(keys)}
    summaries=[];eras=[]
    for k,g in d[d["mode"].eq("base")].groupby(keys):
        info=dict(zip(keys,k));assert g.origin.is_monotonic_increasing
        r=indices(g,late[k])
        summaries.append(dict(**info,**r))
        for period,v in [("old",g[g.end<pd.Timestamp("2022-07-01")]),("new",g[g.period>="2022-07-01"])]:
            a=v[variables].sub(v.truth,axis=0).pow(2).mean()
            eras.append(dict(**info,era=period,n=len(v),independent=nonoverlap(v).sum(),S_gain=1-a.Sx/a.S,C_gain=1-a.Cx/a.C,**a.to_dict()))
    z=pd.DataFrame(summaries)
    out(z,"r1222/comparisons.csv");out(pd.DataFrame(eras),"r1223/eras.csv")
    results=[]
    for (k,h,measure),v in z.groupby(["asset","h","measure"]):
        assert len(v)==4
        supported=not v.outcome.eq("BLOCKED").any()
        passed=v.pass_screen.all()
        results.append(dict(id=f"EA-FX-{k}-{h}-{measure}",asset=k,h=h,measure=measure,n=v.n.min(),
                independent=v.independent.min(),passes=v.pass_screen.sum(),skill=v.C_gain.min(),best=v.C_gain.max(),
                pass_screen=passed,outcome="BLOCKED" if not supported else "EXPLORATORY" if passed else "REJECTED"))
    a=pd.DataFrame(results)
    out(a,"r1222/scores.csv")
    print(len(d),a.outcome.value_counts(),z[z.pass_screen][keys+["C_gain","S_gain"]])
if __name__=="__main__":run()
