from basket248 import process,sample,Path,switch,write,pd,np,separate
from fund247 import predict
from update import put
def block(d,L):
    n=len(d)
    ids=np.random.default_rng(20261214).integers(0,n,size=(19999,(n+L-1)//L))
    delta=d-d.mean()
    total=np.r_[0.,np.cumsum(np.tile(delta,2))]
    lengths=np.full(ids.shape[1],L)
    lengths[-1]=n-(ids.shape[1]-1)*L
    avg=(total[ids+lengths]-total[ids]).sum(axis=1)/n
    p=(1+(avg>=d.mean()).sum())/20000
    return dict(raw=p,adjusted=min(1.,32*p))
def both():
    data={}
    preds={}
    for mode,q in process().items():
        f=sample("Z2ALTUSDT",q)
        f=f[f.end<switch]
        data[mode]=f
        z,cols=predict(f)
        preds[mode]=z
    base,alt=data["strict"],data["observed"]
    diff=alt.index.difference(base.index)
    common=alt.loc[base.index]
    assert base.drop(columns=["by","gap"]).equals(common.drop(columns=["by","gap"]))
    delta=(base[["by","gap"]]-common[["by","gap"]]).abs().max().max()
    assert delta<1e-16
    from fund246 import pages
    from decimal import Decimal
    # Both scenarios use exactly the same SOL settlements on all common windows.
    v=pages("SOLUSDT")[0]
    daily={d:sum(Decimal(str(r)) for r in g.values) for d,g in v.groupby(v.index.normalize()) if list(g.index.hour)==[0,8,16]}
    actual=v.resample("D").sum()
    strict=actual.where(actual.index.isin(daily))
    check=[m.rolling(7).sum().shift(freq="D") for m in [actual,strict]]
    for t in base.index:
        days=[t-pd.Timedelta(days=i) for i in range(1,8)]
        exact=float(sum(daily[d] for d in days))
        assert all(abs(u[t]-exact)<1e-16 for u in check)
    print("max float input deviation",delta)
    a=preds["strict"]
    b=preds["observed"].loc[a.index]
    assert (b.n_train-a.n_train).eq(len(diff)).all()
    assert diff.max()<a.index.min()
    z=a[["y","end"]+cols].join(b[cols].add_prefix("alt_"))
    return z,diff
if __name__=="__main__":
    z,diff=both()
    Path("r250").mkdir(exist_ok=True)
    z.drop(columns="end").to_csv(".local/r250.csv",index_label="day")
    se=separate(z)
    loss=z.drop(columns=["y","end"]).sub(z.y,axis=0).pow(2)
    stats={}
    for prefix in ["","alt_"]:
        for k in ["S","C"]:
            for base in [prefix+k,k+"0"]:
                x=prefix+k+"x"
                d=(loss[base]-loss[x]).values
                for L in (28,84):
                    stats[prefix+base.removeprefix("alt_")+"_"+str(L)]=dict(
                        skill=1-loss[x].mean()/loss[base].mean(),**block(d,L))
    assert len(stats)==16 and se.y.sum()<30
    put("r250/results.json",dict(freeze="dbf660a26140ac4000cda64afd5ed181e002e0c7",n=len(z),status="BLOCKED",
        extra=len(diff),first_extra=str(diff.min().date()),last_extra=str(diff.max().date()),
        separated=len(se),separated_events=int(se.y.sum()),loss=loss.mean().to_dict(),tests=stats))
    print(len(z),len(diff),diff.min(),diff.max(),pd.DataFrame(stats).T)
