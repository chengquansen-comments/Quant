"""Conditional price projection after two staggered publications. Calendar gap is never a regressor."""
from bridge1062 import pd,np,out,Path
from predict956 import nonoverlap
from effects959 import indices,variables
from turn422 import ridge
import gzip
keys=["event","asset","regime","h","model"]
def fit(g,event,model):
    x=g.sort_values("origin")
    o=x.origin.to_numpy(dtype="datetime64[ns]");m=x.mature.to_numpy(dtype="datetime64[ns]")
    assert (o[1:]>o[:-1]).all() and (m[1:]>m[:-1]).all()
    n=np.searchsorted(m,o,side="left")
    at=np.flatnonzero(n>=60)
    assert (m[n[at]-1]<o[at]).all()
    d=x.iloc[at][["event","asset","period","regime","h","mode","origin","end","mature","y"]].copy().rename(columns={"y":"truth"})
    shift=model+"shift"
    s=["rp21","rv21"]+([shift] if event=="output" else [])
    c=s+["rp63","rv63","rp252","rv252","lag1","lag3","prior"]
    extra=shift if event=="payroll" else model+"error"
    assert all(n not in c for n in ["gap","actual","includes_output","next_same",extra])
    assert x[c+[extra]].notna().all().all()
    y=x.y.to_numpy();d["model"]=model;d["side"]=np.sign(x[extra].to_numpy()[at])
    d["separate"]=nonoverlap(d);d["last"]=pd.to_datetime(m[n[at]-1],utc=True);d["n_train"]=n[at]
    d["measure"]="return";d["U"]=[y[:n[i]].mean() for i in at];d["hold"]=0.
    for nm,cols in [("S",s),("C",c),("Sx",s+[extra]),("Cx",c+[extra])]:
        X=x[cols].to_numpy()
        d[nm]=[ridge(X[:n[i]],y[:n[i]],X[i]) for i in at]
    return d
def run():
    a=pd.read_csv(".local/bridge1062.csv")
    for k in ["origin","end","mature"]:a[k]=pd.to_datetime(a[k],utc=True,format="mixed")
    records=[]
    for idx,g in a.groupby(keys[:-1]+["mode"]):
        for model in ["S","C"]:records.append(fit(g,idx[0],model))
    d=pd.concat(records,ignore_index=True)
    assert (d["last"]<d.origin).all() and d.notna().all().all()
    z=d[d["mode"]=="base"]
    path=Path("r1063/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(z.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    later={k:g for k,g in d[d["mode"]=="delay"].groupby(keys)}
    scores=[];pairs=[]
    for asset,x in z.groupby("asset"):
        same=set.intersection(*(set(v.period) for k,v in x.groupby(keys)))
        for k,g in x.groupby(keys):
            info=dict(zip(keys,k))
            result=indices(g,later[k])
            if k[3]==0:result.update(pass_screen=False,outcome="DESCRIPTIVE")
            scores.append(dict(**info,**result))
            r=g[g.period.isin(same)]
            q=r[variables].sub(r.truth,axis=0).pow(2).mean()
            pairs.append(dict(**info,n=len(r),independent=sum(nonoverlap(r)),S_gain=1-q.Sx/q.S,C_gain=1-q.Cx/q.C,
                           avg=r.truth.mean(),**q.to_dict()))
    s=pd.DataFrame(scores)
    out(s,"r1064/metrics.csv")
    out(pd.DataFrame(pairs),"r1064/shared.csv")
    rows=[]
    for (event,asset,h),v in s[s.h>0].groupby(keys[:2]+["h"]):
        assert len(v)==4
        passed=v.pass_screen.all()
        rows.append(dict(id=f"DUAL-{event}-{asset}-{h}",event=event,asset=asset,h=h,n=v.n.min(),independent=v.independent.min(),
            skill=v.C_gain.min(),C_max=v.C_gain.max(),S_min=v.S_gain.min(),passes=v.pass_screen.sum(),pass_screen=passed,
            outcome="BLOCKED" if (v.outcome=="BLOCKED").any() else "EXPLORATORY" if passed else "REJECTED"))
    result=pd.DataFrame(rows)
    out(result,"r1065/scores.csv")
    print(len(z),result.outcome.value_counts(),result[result.passes>0].to_string(index=False))
if __name__=="__main__":run()
