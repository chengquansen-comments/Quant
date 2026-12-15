"""Frozen post-selection validation. No new observations."""
from predict956 import pd,np,out,fit,groups
from update import put
def check(x,L):
    n=len(x)
    rng=np.random.default_rng(20261216)
    b=(n+L-1)//L
    ids=(np.arange(n)[:,None]+np.arange(L))%n
    sums=x[ids].sum(axis=1)
    tails=x[ids[:,:n-(b-1)*L]].sum(axis=1)
    total=0
    for i in range(0,499999,10000):
        starts=rng.integers(n,size=(min(10000,499999-i),b))
        stat=sums[starts[:,:-1]].sum(axis=1)+tails[starts[:,-1]]
        passed=stat>=2*x.sum()
        near=np.isclose(stat,2*x.sum(),atol=1e-10,rtol=1e-11)
        if near.any():
            sample=ids[starts[near]].reshape(near.sum(),-1)[:,:n]
            passed[near]=x[sample].mean(axis=1)>=2*x.mean()
        total+=int(passed.sum())
    return (total+1)/500000
def run():
    a=pd.read_csv(".local/long978.csv")
    a=a[(a.event=="FOMC")&a.asset.isin(["Market","Banks"])&(a.h==252)&(a["mode"]=="base")].copy()
    for k in ["origin","end","mature"]:a[k]=pd.to_datetime(a[k],utc=True,format="mixed")
    a["reaction"]=a.risk63
    previous=pd.read_csv("r979/comparisons.csv")
    cols=["U","hold","S","C","Sx","Cx"]
    paths=[];tests=[];summaries=[];states={}
    for k,g in a.groupby(groups):
        z=fit(g)[2];paths.append(z)
        asset=k[1];regime=k[2]
        loss=z[cols].sub(z.truth,axis=0).pow(2)
        values=loss.mean()
        s=previous[(previous.asset==asset)&(previous.regime==regime)&previous.both].iloc[0]
        assert max(abs(values-s[cols].astype(float)))<1e-8 and len(z)==s.n
        rec=loss[z.origin>=pd.Timestamp("2016-10-01",tz="UTC")]
        recent=rec.mean()
        ok=True
        for name in ["S","C"]:
            for other in [name,"U","hold"]:
                d=(loss[other]-loss[name+"x"]).to_numpy()
                for L in [8,16]:
                    p=check(d,L)
                    adj=min(1,p*17496)
                    ok &= bool(adj<=.05 and recent[name+"x"]<recent[other])
                    tests.append(dict(asset=asset,regime=regime,model=name+"x",control=other,L=L,p=p,adjusted=adj))
        summaries.append(dict(asset=asset,regime=regime,n=len(z),independent=int(z.separate.sum()),
            S_gain=float(s.S_gain),C_gain=float(s.C_gain),recent_n=len(rec),recent_C_gain=1-recent.Cx/recent.C,
            recent_S_gain=1-recent.Sx/recent.S,recent=recent.to_dict(),loss=values.to_dict(),ok=ok))
        states[asset]=states.get(asset,True) and ok
    assert len(tests)==48
    paths=pd.concat(paths,ignore_index=True)
    out(paths,".local/validation981.csv")
    status={k:"CONFIRMED" if v else "REJECTED" for k,v in states.items()}
    put("r981/results.json",dict(n=len(paths),status=status,draws=499999,family=17496,summaries=summaries,tests=tests))
    print(status,min(t["p"] for t in tests),min(t["adjusted"] for t in tests),len(paths))
if __name__=="__main__":run()
