"""RELEASE-OPEN 1.0. Price controls evolve. Information at a later close is never used to forecast the session."""
from predict956 import pd,np,out,Path,nonoverlap
from effects959 import indices,variables
from long978 import main
import gzip
cols=["prior21","risk21","prior5","prior63","risk5","gap","intraday","v1","v2"]
groups=["event","asset","h","mode"]
keys=["event","asset","h","stage","measure"]
def fit(g):
    g=g.sort_values("origin")
    m=g.mature.to_numpy(dtype="datetime64[ns]");t=g.origin.to_numpy(dtype="datetime64[ns]")
    assert np.all(m[1:]>m[:-1])
    count=np.searchsorted(m,t,side="left")
    ix=np.where(count>=30)[0]
    assert (m[count[ix]-1]<t[ix]).all()
    X=g[cols].to_numpy()
    assert np.isfinite(X).all()
    Y=np.column_stack([g.y,g.y.gt(0)]).astype(float)
    positive=np.r_[0,Y[:,1].cumsum()][count[ix]]
    mu=[];pred=[]
    times=[("content",[]),("open",[5])]
    if g.h.iloc[0]>0:times.append(("close",[5,6]))
    for i in ix:
        n=count[i]
        tr=X[:n];avg=tr.mean(axis=0);sd=tr.std(axis=0);sd[sd<1e-12]=1
        x=(tr-avg)/sd;test=(X[i]-avg)/sd
        a=Y[:n].mean(axis=0);mu.append(a)
        results=[]
        for stage,price in times:
            sets=[[0,1]+price,list(range(5))+price]
            assert not g.h.iloc[0]==0 or all(6 not in s for s in sets)
            four=[]
            for sel in sets+[u+[7,8] for u in sets]:
                v=x[:,sel]
                coef=np.linalg.solve(v.T@v+4*np.eye(len(sel)),v.T@(Y[:n]-a))
                p=a+test[sel]@coef;p[1]=np.clip(p[1],.01,.99)
                four.append(p)
            results.append(four)
        pred.append(results)
    mu=np.array(mu);pred=np.array(pred)
    rows=[]
    for j,metric in enumerate(["return","direction"]):
        use=(positive>=3)&(count[ix]-positive>=3) if j else np.ones(len(ix),bool)
        keep=ix[use]
        z=g.iloc[keep][groups+["period","origin","end","mature","side","stamp"]].copy()
        z["n_train"]=count[keep];z["last"]=pd.to_datetime(m[count[keep]-1],utc=True)
        z["measure"]=metric;z["separate"]=nonoverlap(z)
        z["truth"]=Y[keep,j];z["U"]=mu[use,j];z["hold"]=.5*j
        for k,(lab,_) in enumerate(times):
            d=z.copy()
            d["stage"]=lab
            d[["S","C","Sx","Cx"]]=pred[use,k,:,j]
            rows.append(d)
    return rows
def run():
    a=pd.read_csv(".local/open1043.csv")
    for name in ["origin","end","mature","stamp"]:a[name]=pd.to_datetime(a[name],format="mixed",utc=True)
    d=pd.concat([r for k,g in a.groupby(groups) for r in fit(g)],ignore_index=True)
    assert d.notna().all().all()
    assert (d["last"]<d.origin).all() and (d.stamp<d.origin).all()
    late={k:v for k,v in d[d["mode"]=="delay"].groupby(keys)}
    z=d[d["mode"]=="base"]
    path=Path("r1044/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(z.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    raw=pd.read_csv("r1043/open.csv")
    terms=a[(a["mode"]=="base")&(a.h==1)][["event","asset","period","y"]].rename(columns={"y":"next"})
    g=raw.merge(terms,on=["event","asset","period"],validate="one_to_one")
    rows=[];scores=[];matched=[]
    for (event,asset),v in g.groupby(["event","asset"]):
        for side,group in [("all",v)]+[(str(i),u) for i,u in v.groupby("side")]:
            for tag in ["gap","session","next","total"]:
                y=group[tag]
                rows.append(dict(event=event,asset=asset,side=side,segment=tag,n=len(y),mean=y.mean(),median=y.median(),
                      abs_mean=y.abs().mean(),up=sum(y>0),rank=group.v1.rank().corr(y.rank()) if group.v1.nunique()>1 else None))
    out(pd.DataFrame(rows),"r1045/parts.csv")
    for (event,asset,metric),v in z.groupby(["event","asset","measure"]):
        same=set.intersection(*[set(w.period) for _,w in v.groupby(["stage","h"])])
        assert v.groupby(["stage","h"]).ngroups==20
        for (stage,h),u in v.groupby(["stage","h"]):
            fields=dict(event=event,asset=asset,stage=stage,h=h,measure=metric)
            label=tuple(fields[k] for k in keys)
            assert u.period.is_unique and u.origin.is_monotonic_increasing
            scores.append(dict(**fields,**indices(u,late[label])))
            f=u[u.period.isin(same)]
            e=f[variables].sub(f.truth,axis=0).pow(2).mean()
            matched.append(dict(**fields,n=len(f),independent=sum(nonoverlap(f)),C_gain=1-e.Cx/e.C,S_gain=1-e.Sx/e.S,**e.to_dict()))
    out(pd.DataFrame(matched),"r1046/common.csv")
    s=pd.DataFrame(scores)
    assert s[["C_gain","S_gain"]+variables].notna().all().all()
    out(s,"r1046/comparisons.csv")
    out(s.groupby(["stage","measure","outcome"]).size().rename("tests").reset_index(),"r1047/summary.csv")
    print(len(z),len(s),s.outcome.value_counts())
    print(s[s.pass_screen][keys+["n","S_gain","C_gain"]].to_string(index=False))
if __name__=="__main__":run()
