"""ACTIVITY-MARKET 1.0. Calendar estimates and full pandemic exclusion refits."""
from predict956 import pd,np,Path,nonoverlap,out
from effects959 import indices,variables
from turn422 import ridge
import gzip
keys=["asset","h","regime","sample","measure"]
def fit(v,label):
    d=v.sort_values("origin")
    if label=="clean":d=d[(d.mature.dt.year<2020)|(d.day.dt.year>2021)]
    o=d.origin.to_numpy(dtype="datetime64[ns]");m=d.mature.to_numpy(dtype="datetime64[ns]")
    assert (m[1:]>m[:-1]).all() and (o[1:]>o[:-1]).all()
    n=np.searchsorted(m,o,side="left");at=np.flatnonzero(n>=60)
    assert (m[n[at]-1]<o[at]).all()
    y=d.y.to_numpy()
    Y=np.column_stack([y]+([np.log(d.rms.to_numpy())] if d.h.iloc[0]>1 else []))
    X=d[["r21","v21","earlier","older","r63","v63","job","ip","v1","v2"]].to_numpy()
    assert np.isfinite(X).all() and np.isfinite(Y).all()
    pred=[];mean=[]
    for i in at:
        x=X[:n[i]]
        avg=x.mean(axis=0);sd=x.std(axis=0);sd[sd<1e-12]=1
        t=(X[i]-avg)/sd;tr=(x-avg)/sd
        z=Y[:n[i]];mu=z.mean(axis=0);mean.append(mu)
        models=[]
        for cols in [list(range(4)),list(range(8)),[0,1,2,3,8,9],list(range(10))]:
            a=tr[:,cols]
            p=mu+t[cols]@np.linalg.solve(a.T@a+4*np.eye(len(cols)),a.T@(z-mu))
            if i==at[0] or i==at[-1]:assert abs(p[0]-ridge(x[:,cols],z[:,0],X[i,cols]))<1e-7
            models.append(p)
        pred.append(models)
    result=[]
    for j,task in enumerate(["return","risk"][:Y.shape[1]]):
        p=d.iloc[at][["asset","period","origin","day","end","mature","side","h","regime","mode"]].copy()
        p["last"]=pd.to_datetime(m[n[at]-1]);p["n_train"]=n[at]
        p["sample"]=label;p["measure"]=task
        p["separate"]=nonoverlap(p)
        p["truth"]=Y[at,j];p["U"]=np.array(mean)[:,j]
        p["hold"]=0 if j==0 else np.log(d.v21.to_numpy()[at])
        p[["S","C","Sx","Cx"]]=np.array(pred)[:,:,j]
        result.append(p)
    return result
def run():
    d=pd.read_csv(".local/chi1243.csv",parse_dates=["origin","day","end","mature"])
    f=pd.concat([p for k,v in d.groupby(["asset","h","regime","mode"]) for lab in ["all","clean"] for p in fit(v,lab)],ignore_index=True)
    assert f.notna().all().all() and (f["last"]<f.origin).all()
    path=Path("r1244/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(f.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    meetings=pd.DatetimeIndex(pd.read_csv("r1243/events.csv",parse_dates=["day"]).day)
    z=d[d["mode"].eq("base")&d.regime.eq("fast")].copy()
    z["known"]=z.end.le(meetings[-1])
    z["additional"]=meetings.searchsorted(z.end,side="right")-meetings.searchsorted(z.origin,side="right")
    response=[]
    for (asset,h),v in z.groupby(["asset","h"]):
        b=v[v.known]
        response.append(dict(asset=asset,h=h,n=len(v),contemporaneous=v.v1.rank().corr(v.response.rank()),
                    forward=v.v1.rank().corr(v.y.rank()),known=len(b),additional=sum(b.additional>0),median=b.additional.median()))
    out(pd.DataFrame(response),"r1245/calendar.csv")
    late={k:v for k,v in f[f["mode"]=="delay"].groupby(keys)}
    items=[]
    for k,v in f[f["mode"]=="base"].groupby(keys):
        info=dict(zip(keys,k))
        items.append(dict(**info,**indices(v,late[k])))
    scores=pd.DataFrame(items)
    out(scores,"r1246/metrics.csv")
    summaries=[]
    for (asset,h,task),g in scores.groupby(["asset","h","measure"]):
        assert len(g)==4
        passed=g.pass_screen.all()
        summaries.append(dict(id=f"ACTIVITY-{asset}-{h}-{task}",asset=asset,h=h,measure=task,n=g.n.min(),independent=g.independent.min(),
              skill=g.C_gain.min(),best=g.C_gain.max(),passes=g.pass_screen.sum(),pass_screen=passed,
              outcome="BLOCKED" if g.outcome.eq("BLOCKED").any() else "EXPLORATORY" if passed else "REJECTED"))
    r=pd.DataFrame(summaries)
    out(r,"r1247/scores.csv")
    print(len(f),r.outcome.value_counts(),r[r.passes>0].round(4).to_string(index=False))
if __name__=="__main__":run()
