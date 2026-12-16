"""PAYROLL-RELEASE 1.0. Mature expanding forecasts, contemporaneous slices and pandemic refits."""
from predict956 import pd,np,out,nonoverlap,Path
from effects959 import indices,variables
from turn422 import ridge
from long978 import main
import gzip
features=["rp21","rv21","rp63","rv63","rp252","rv252","prior","center","v1","v2"]
labels=["asset","regime","h","measure","sample"]
def forecasts(g,sample):
    g=g.sort_values("origin")
    if sample=="clean":g=g[(g.day.dt.year>2021)|(g.mature.dt.year<2020)]
    o=g.origin.to_numpy(dtype="datetime64[ns]");m=g.mature.to_numpy(dtype="datetime64[ns]")
    assert (o[1:]>o[:-1]).all() and (m[1:]>m[:-1]).all()
    count=np.searchsorted(m,o,side="left")
    at=np.flatnonzero(count>=60)
    assert (m[count[at]-1]<o[at]).all()
    rv=g.h.iloc[0]>1 and not (g.asset.iloc[0]=="DGS2" and g.h.iloc[0]==5)
    y=g.y.to_numpy()
    Y=np.column_stack([y,(y>0).astype(float)]+([np.log(g.rms.to_numpy())] if rv else []))
    X=g[features].to_numpy()
    assert np.isfinite(X).all() and np.isfinite(Y).all()
    mu=[];estimates=[]
    for i in at:
        n=count[i]
        v=X[:n];w=Y[:n];a=v.mean(axis=0);b=v.std(axis=0);b[b<1.e-12]=1
        z=(v-a)/b;target=(X[i]-a)/b
        mean=w.mean(axis=0);mu.append(mean)
        values=[]
        for subset in [[0,1],list(range(8)),[0,1,8,9],list(range(10))]:
            design=z[:,subset]
            proj=np.linalg.solve(design.T@design+4*np.eye(len(subset)),design.T@(w-mean))
            pred=mean+target[subset]@proj
            if i==at[-1]:
                assert abs(pred[0]-ridge(v[:,subset],w[:,0],X[i,subset]))<1e-8
            pred[1]=np.clip(pred[1],.01,.99)
            values.append(pred)
        estimates.append(values)
    est=np.array(estimates);means=np.array(mu)
    pos=np.r_[0,Y[:,1].cumsum()][count[at]]
    rows=[]
    for j,tag in enumerate(["return","direction","risk"][:Y.shape[1]]):
        ok=(pos>=3)&(count[at]-pos>=3) if j==1 else np.ones(len(at),bool)
        ix=at[ok]
        v=g.iloc[ix][["asset","regime","period","origin","end","mature","mode","side","h"]].copy()
        v["measure"]=tag;v["sample"]=sample
        v["n_train"]=count[ix];v["last"]=pd.to_datetime(m[count[ix]-1],utc=True)
        v["truth"]=Y[ix,j];v["U"]=means[ok,j]
        v["hold"]=[0.,.5,g.rv21.to_numpy()[ix]][j]
        v[["S","C","Sx","Cx"]]=est[ok,:,j]
        v["separate"]=nonoverlap(v)
        rows.append(v)
    return rows
def score(d):
    delays={k:g for k,g in d[d["mode"]=="delay"].groupby(labels)}
    z=d[d["mode"]=="base"]
    summaries=[];checks=[]
    for k,g in z.groupby([i for i in labels if i!="h"]):
        named=dict(zip([i for i in labels if i!="h"],k))
        horizons=main if named["measure"]!="risk" else ([h for h in main if h>5] if named["asset"]=="DGS2" else main[1:])
        same=set.intersection(*(set(g[g.h==h].period) for h in horizons))
        for h,v in g.groupby("h"):
            info=dict(**named,h=h)
            delayed=delays[tuple(info[x] for x in labels)]
            result=indices(v,delayed)
            summaries.append(dict(**info,**result))
            y1=v.origin.dt.year;y2=v.end.dt.year
            groups={"shared":v.period.isin(same),"past":y2<1990,"middle":(y1>=1990)&(y2<2010),"recent":y1>=2010,
                   "bridge":((y1<1990)&(y2>=1990))|((y1<2010)&(y2>=2010))}
            for name,mask in groups.items():
                a=v[mask]
                if not len(a):continue
                loss=a[variables].sub(a.truth,axis=0).pow(2).mean()
                checks.append(dict(**info,window=name,n=len(a),independent=sum(nonoverlap(a)),S_gain=1-loss.Sx/loss.S,
                     C_gain=1-loss.Cx/loss.C,**loss.to_dict()))
    s=pd.DataFrame(summaries)
    out(s,"r1039/metrics.csv")
    out(pd.DataFrame(checks),"r1040/eras.csv")
    rows=[]
    for (k,h,m),v in s.groupby(["asset","h","measure"]):
        assert len(v)==4
        passed=v.pass_screen.all()
        rows.append(dict(id=f"PAYROLL-{k}-{h}-{m}",asset=k,h=h,measure=m,n=v.n.min(),independent=v.independent.min(),
                  combo_pass=v.pass_screen.sum(),skill=v.C_gain.min(),best=v.C_gain.max(),S_min=v.S_gain.min(),
                  pass_screen=passed,outcome="BLOCKED" if (v.outcome=="BLOCKED").any() else "EXPLORATORY" if passed else "REJECTED"))
    f=pd.DataFrame(rows)
    out(f,"r1041/scores.csv")
    print(len(s),f.outcome.value_counts(),f[f.combo_pass>0].to_string(index=False))
def run():
    x=pd.read_csv(".local/jobs1037.csv")
    for k in ["day","origin","end","mature"]:x[k]=pd.to_datetime(x[k],utc=True,format="mixed")
    parts=[]
    for sample in ["all","clean"]:
        for keys,v in x.groupby(["asset","regime","h","mode"]):
            parts.extend(forecasts(v,sample))
        print(sample,len(parts),flush=True)
    d=pd.concat(parts,ignore_index=True)
    assert (d["last"]<d.origin).all()
    out(d,".local/jobs1038.csv")
    path=Path("r1038/origins.csv.gz");path.parent.mkdir(exist_ok=True)
    v=d[d["mode"]=="base"]
    path.write_bytes(gzip.compress(v.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    print(len(v),path.stat().st_size,flush=True)
    score(d)
if __name__=="__main__":run()
