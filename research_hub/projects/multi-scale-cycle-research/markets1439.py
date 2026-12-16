"""CLAIMS-ASSET-HORIZONS 1.0. Same price inputs and dates before and after adding continued claims."""
from markets1437 import pd,np,root,out,Path
from estimate1401 import regress,keys
from reprice1293 import store
from predict956 import nonoverlap
from hashlib import sha256
import gzip
small=["r21","v21","initial"]
large=small+["r2","r5","r63","v5","v63","season","previous"]
labels=large+["change"]
by=keys+["span"]
def fit(g):
    a=g.sort_values("origin")
    assert a.origin.is_unique and a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.to_numpy(dtype="datetime64[ns]"),a.origin.to_numpy(dtype="datetime64[ns]"),side="left")
    i=np.flatnonzero(n>=104)
    if len(i)==0:return [],np.nan
    X=a[labels].to_numpy(float)
    cols=["target"]+(["vol"] if a.h.iloc[0]>1 else [])
    y=a[cols].to_numpy(float)
    assert np.isfinite(X).all() and np.isfinite(y).all()
    pred,err=regress(X,y,n,i,small,large,labels)
    z=a.iloc[i][by+["day","quarter","origin","end","mature","continuing_raw","regular"]].copy()
    z["change"]=z.continuing_raw
    z=z.drop(columns="continuing_raw")
    z["last"]=a.mature.iloc[n[i]-1].array;z["n_train"]=n[i]
    z["separate"]=nonoverlap(z)
    assert (z["last"]<z.origin).all()
    rows=[]
    for j,k in enumerate(cols):
        f=z.copy()
        f["measure"]=k;f["y"]=y[i,j];f["hold"]=a.v21.to_numpy()[i] if j else 0.
        for key,value in pred.items():f[key]=value[:,j]
        rows.append(f)
    return rows,err
def bind(name):
    p=root/(name+".csv.gz")
    return dict(file=p.name,sha256=sha256(p.read_bytes()).hexdigest(),rows=gzip.decompress(p.read_bytes()).count(b"\n")-1,bytes=p.stat().st_size)
def run():
    x=pd.read_csv(root/"assets.csv.gz")
    d=pd.read_csv("r1436/releases.csv").rename(columns={"end":"asof_week","continuing":"change"})
    a=x.merge(d,on="day")
    assert len(a)==2*len(x) and (a.day>a.prior_day).all()
    for k in ["origin","control","visible","end","mature"]:a[k]=pd.to_datetime(a[k],format="mixed",utc=True)
    assert (a.control<=a.visible).all() and (a.visible<=a.origin).all()
    registry=[bind("assets")]
    log=[];summaries=[]
    for span,section in a.groupby("span"):
        results=[]
        for name,v in section.groupby(keys):
            variants=[("all",v)]
            if name[-1]==0:
                variants+=[("clean",v[(v.origin.dt.year>2021)|(v.mature.dt.year<2020)]),("regular",v[v.regular])]
            for sample,d in variants:
                parts,gap=fit(d)
                log.append(dict(zip(keys,name),span=span,sample=sample,n=len(d),scored=len(parts[0]) if parts else 0,max_diff=gap))
                results.extend(h.assign(sample=sample) for h in parts)
        p=pd.concat(results,ignore_index=True)
        for name,v in p.groupby("sample"):
            key=span+"-"+name
            store(v,root/(key+".csv.gz"))
            registry.append(bind(key))
        h=p[(p.delay==0)&(p["sample"]=="all")].copy()
        factors=["S","C","Sx","Cx","U","hold"]
        h[factors]=h[factors].sub(h.y,axis=0).pow(2)
        q=h.groupby(["asset","span","measure","h","clock","quarter"])
        sums=q[factors].sum()
        sums["n"]=q.size()
        summaries.append(sums.reset_index())
    out(pd.DataFrame(log),"r1438/checks.csv")
    out(pd.DataFrame(registry),"r1439/cache.csv")
    store(pd.concat(summaries,ignore_index=True),"r1439/quarters.csv.gz")
    print(len(a),max(r["max_diff"] for r in log))
if __name__=="__main__":run()
