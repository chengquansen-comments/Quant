"""GDP-NOW-ASSETS 1.0. Cumulative sufficient statistics and independent scalar checks."""
from assets1399 import pd,np,store,out,Path
from predict956 import nonoverlap
from turn422 import ridge
S=["prior","interval","distance","r21","v21"]
C=S+["r5","r63","v5","v63","r2","prior_update","first_update"]
features=C+["change"]
keys=["asset","h","clock","delay"]
def regress(x,y,n,i,S=S,C=C,features=features):
    a=x[i]
    # Sum only strictly mature prefixes ordered by completion dates.
    length=n[i]
    xx=np.einsum("ij,ik->ijk",x,x).cumsum(axis=0)[length-1]
    xy=np.einsum("ij,ik->ijk",x,y).cumsum(axis=0)[length-1]
    xm=x.cumsum(axis=0)[length-1]/length[:,None]
    ym=y.cumsum(axis=0)[length-1]/length[:,None]
    xx-=np.einsum("ij,ik,i->ijk",xm,xm,length)
    xy-=np.einsum("ij,ik,i->ijk",xm,ym,length)
    scale=np.sqrt(np.maximum(0.,np.diagonal(xx,axis1=1,axis2=2)/length[:,None]))
    scale[scale<1e-10]=1.
    gram=xx/(scale[:,:,None]*scale[:,None,:])+4*np.eye(x.shape[1])
    target=xy/scale[:,:,None]
    test=(a-xm)/scale
    pred={"U":ym}
    checks=[]
    for name,cols in [("S",S),("C",C),("Sx",S+["change"]),("Cx",features)]:
        j=[features.index(k) for k in cols]
        beta=np.linalg.solve(gram[:,j,:][:,:,j],target[:,j,:])
        value=ym+np.einsum("ij,ijk->ik",test[:,j],beta)
        pred[name]=value
        for q in sorted({0,len(i)//2,len(i)-1}):
            end=length[q]
            for t in range(y.shape[1]):
                ref=ridge(x[:end,j],y[:end,t],a[q,j])
                checks.append(abs(ref-value[q,t]))
    assert max(checks)<1e-6,max(checks)
    return pred,max(checks)
def fit(v):
    a=v.sort_values("origin")
    assert a.origin.is_unique and a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.to_numpy(dtype="datetime64[ns]"),a.origin.to_numpy(dtype="datetime64[ns]"),side="left")
    ix=np.flatnonzero(n>=104)
    if not len(ix):return [],np.nan
    X=a[features].to_numpy(dtype=float)
    cols=["target"]+(["vol"] if a.h.iloc[0]>1 else [])
    y=a[cols].to_numpy(dtype=float)
    assert np.isfinite(X).all() and np.isfinite(y).all()
    est,gap=regress(X,y,n,ix)
    z=a.iloc[ix][keys+["day","quarter","origin","end","mature","change","same","paired"]].copy()
    z["last"]=a.mature.iloc[n[ix]-1].array;z["n_train"]=n[ix]
    z["separate"]=nonoverlap(z)
    assert (z["last"]<z.origin).all()
    output=[]
    for j,field in enumerate(cols):
        p=z.copy()
        p["measure"]=field;p["y"]=y[ix,j]
        p["hold"]=a.v21.to_numpy()[ix] if j else 0.
        for name,value in est.items():p[name]=value[:,j]
        output.append(p)
    return output,gap
def run():
    z=pd.read_csv(".local/gdpAssets/paths.csv.gz")
    g=pd.read_csv("r1398/releases.csv")
    a=z.merge(g,on="day",validate="many_to_one")
    for k in ["visible","control","origin","end","mature"]:a[k]=pd.to_datetime(a[k],format="mixed",utc=True)
    assert len(a)==len(z) and (a.control<=a.visible).all() and (a.visible<=a.origin).all()
    rows=[];checks=[]
    for name,v in a.groupby(keys):
        trials=[("all",v)]
        if name[-1]==0:
            trials += [("clean",v[(v.origin.dt.year>2021)|(v.mature.dt.year<2020)]),("pair",v[v.paired]),("isolated",v[v.isolated])]
        for tag,d in trials:
            paths,err=fit(d)
            rows.extend([p.assign(sample=tag) for p in paths])
            checks.append(dict(zip(keys,name),sample=tag,available=len(d),n=len(paths[0]) if paths else 0,gap=err))
    c=pd.DataFrame(checks)
    out(c,"r1400/scalar.csv")
    df=pd.concat(rows,ignore_index=True)
    for (measure,tag),d in df.groupby(["measure","sample"]):
        store(d,f".local/gdpAssets/{measure}-{tag}.csv.gz")
    print(c.gap.max(),df.groupby(["measure","sample"]).size())
if __name__=="__main__":run()
