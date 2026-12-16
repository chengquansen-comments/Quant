"""BRENT-POST 1.0. Matrix ridge forecasts using only targets fully observed before vintage-day cutoff."""
from markets1625 import pd,np,out,cache,Path,store,hashlib
groups=["asset","regime","delay","age","h"]
simple=["r21","v21","dbc5","oil4"]
full=simple+["r5","v5","r63","v63","dbc21","oil13","I","P","M","credit","credit13"]
def estimate(g):
    g=g.sort_values("release")
    n=np.searchsorted(g.mature.values,g.release.values,side="left")
    assert g.mature.is_monotonic_increasing and g.release.is_unique and g.origin.is_unique
    use=np.flatnonzero(n>=104)
    if not len(use):return []
    cols=["change","risk"] if g.h.iloc[0]>=5 else ["change"]
    y=g[cols].to_numpy()
    x=g[full+["impulse"]].to_numpy(float)
    assert np.isfinite(x).all() and np.isfinite(y).all()
    z=g.iloc[use][groups+["day","release","origin","end","mature","impulse"]].copy()
    z["last"]=g.mature.iloc[n[use]-1].array
    z["n_train"]=n[use]
    assert (z["last"]<z.release).all()
    result=[]
    for i in use:
        count=n[i]
        mu=x[:count].mean(axis=0)
        sd=x[:count].std(axis=0)
        sd[sd<1e-12]=1
        a=(x[:count]-mu)/sd
        row=(x[i]-mu)/sd
        mean=y[:count].mean(axis=0)
        gram=a.T@a+4*np.eye(a.shape[1])
        b=a.T@(y[:count]-mean)
        prices=[]
        for extra in (False,True):
            for base in (simple,full):
                ids=list(range(len(base)))+([-1] if extra else [])
                prices.append(mean+row[ids]@np.linalg.solve(gram[np.ix_(ids,ids)],b[ids]))
        result.append(np.array([y[i],mean,np.array([0.,x[i,1]])[:len(cols)]]+prices))
    v=np.array(result)
    outputs=[]
    for j,kind in enumerate(cols):
        u=z.copy()
        u["measure"]=kind
        u[["truth","U","hold","S","C","Sx","Cx"]]=v[:,:,j]
        outputs.append(u)
    return outputs
def run():
    Path("r1626").mkdir(exist_ok=True)
    d=pd.read_csv(cache/"labels.csv.gz",parse_dates=["day","release","origin","end","mature"])
    for t in ["release","origin","end","mature"]:d[t]=pd.to_datetime(d[t],utc=True,format="mixed")
    z=pd.concat([v for _,g in d.groupby(groups) for v in estimate(g)],ignore_index=True)
    z["shared"]=z.groupby(["asset","regime","delay","age","measure","release"]).h.transform("size").eq(np.where(z.measure=="change",6,5))
    store(z,cache/"forecasts.csv.gz")
    records=[dict(file=k,n=len(a),sha256=hashlib.sha256((cache/k).read_bytes()).hexdigest()) for k,a in [("labels.csv.gz",d),("forecasts.csv.gz",z)]]
    out(pd.DataFrame(records),"r1626/check.csv")
    print(records)
if __name__=="__main__":run()
