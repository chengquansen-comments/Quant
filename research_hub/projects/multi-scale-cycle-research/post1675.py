"""EA-NEWS-ASSETS 1.0. Same old macro state and same price clock in each baseline pair."""
from assets1674 import pd,np,keys,out,store,Path,hashlib,cache,features
def fit(g):
    a=g.sort_values("release")
    assert a.mature.is_monotonic_increasing and a.release.is_unique and a.origin.is_unique
    n=np.searchsorted(a.mature.values,a.release.values,side="left")
    use=np.flatnonzero(n>=24)
    if not len(use):return []
    outputs=["change","risk"] if a.h.iloc[0]>=5 else ["change"]
    basic=["r21","v21"]+features[a.source.iloc[0]]
    complete=["r21","v21","r5","v5","r63","v63","fx"]+sum(features.values(),[])
    x=a[complete+["news"]].to_numpy(float);y=a[outputs].to_numpy(float)
    assert np.isfinite(x).all() and np.isfinite(y).all()
    v=a.iloc[use][keys+["release","origin","day","end","mature","news"]].copy()
    v["last"]=a.mature.iloc[n[use]-1].array;v["trained"]=n[use]
    assert (v["last"]<v.release).all()
    ids=[[complete.index(k) for k in cols]+extra for extra in ([],[-1]) for cols in (basic,complete)]
    results=[]
    for i in use:
        size=n[i]
        mean=x[:size].mean(axis=0)
        std=x[:size].std(axis=0);std[std<1e-12]=1
        z=(x[:size]-mean)/std;current=(x[i]-mean)/std
        gram=z.T@z+4*np.eye(len(mean))
        mu=y[:size].mean(axis=0);rhs=z.T@(y[:size]-mu)
        estimates=[mu+current[idx]@np.linalg.solve(gram[np.ix_(idx,idx)],rhs[idx]) for idx in ids]
        results.append([y[i],mu,np.array([0.,x[i,1]])[:len(outputs)]]+estimates)
    paths=np.array(results)
    frames=[]
    for j,t in enumerate(outputs):
        h=v.copy();h["measure"]=t
        h[["truth","U","hold","S","C","Sx","Cx"]]=paths[:,:,j]
        frames.append(h)
    return frames
def run():
    Path("r1675").mkdir(exist_ok=True)
    d=pd.read_csv(cache/"labels.csv.gz")
    for k in ["release","origin","mature","end"]:d[k]=pd.to_datetime(d[k],utc=True,format="mixed")
    a=pd.concat([t for _,g in d.groupby(keys) for t in fit(g)],ignore_index=True)
    a["shared"]=a.groupby(["asset","source","schedule","regime","measure","release"]).h.transform("size").eq(np.where(a.measure=="risk",5,6))
    store(a,cache/"predictions.csv.gz")
    out(pd.DataFrame([dict(file=k,n=len(x),sha256=hashlib.sha256((cache/k).read_bytes()).hexdigest())
       for k,x in [("labels.csv.gz",d),("predictions.csv.gz",a)]]),"r1675/check.csv")
    print(len(a),a.groupby("source").size())
if __name__=="__main__":run()
