"""ECB-ENERGY-BRIDGE 1.0. Future survey paths enter only after the initial forecast."""
from wedge1589 import pd,np,out,Path
def assemble():
    v=pd.read_csv("r1586/paths.csv.gz").query("clock=='public' & version=='paired' & h==2")
    a=pd.read_csv("r1542/measurements.csv")
    keys=["period","axis","origin","mature"]
    first=v.merge(a[a.h==2][keys+["target","y"]],on=keys,validate="one_to_one")
    k=["axis","target","mature","y"]
    second=a[a.h==1][k+["origin","period","value"]].rename(columns=dict(origin="interim",period="later",value="updated"))
    z=first.merge(second,on=k,validate="one_to_one")
    assert len(v)==len(first)==len(z)
    z["revision"]=z.updated-z.value
    z["remaining"]=z.y-z.updated
    assert np.allclose(z.revision+z.remaining,z.error,atol=1e-9)
    assert (z.origin<z.interim).all() and (z.interim<z.mature).all()
    for k in ["origin","interim","mature"]:z[k]=pd.to_datetime(z[k])
    z["until_revision"]=(z.interim-z.origin).dt.days
    z["until_outcome"]=(z.mature-z.interim).dt.days
    z["quarter"]=pd.PeriodIndex(z.period,freq="Q").asi8
    z["shift"]=pd.PeriodIndex(z.later,freq="Q").asi8-z.quarter
    out(z[["axis","period","later","target","origin","interim","mature","shift","until_revision","until_outcome",
           "value","updated","y","paired","revision","remaining","error"]],"r1591/bridge.csv")
    return z
terms=["error","revision","remaining"]
def corr(x,y):
    return x.round(9).rank().corr(y.round(5).rank())
def run():
    for n in range(1591,1596):Path("r"+str(n)).mkdir(exist_ok=True)
    v=assemble();covs=[];trends=[];offsets=[];results=[]
    for axis,g in v.groupby("axis"):
        z=g.sort_values("quarter").set_index("quarter")
        assert z.index.is_unique
        y=z.year
        d=z[["paired"]+terms]
        x=d.paired
        scale=(d-d.mean())[terms].mul(x-x.mean(),axis=0)/(len(d)-1)
        assert np.allclose(scale.error,scale.revision+scale.remaining,atol=1.e-9)
        annual=scale.groupby(y).sum()
        covs.extend(dict(axis=axis,year=k,**r.to_dict()) for k,r in annual.iterrows())
        clean=~y.between(2020,2023)
        for t in terms:
            fav=annual[t].nlargest(2)
            assert min(fav)>0
            keep=~y.isin(fav.index)
            results.append(dict(axis=axis,component=t,n=len(z),rho=corr(x,d[t]),covariance=scale[t].sum(),
                   first=fav.index[0],second=fav.index[1],removed=fav.sum(),rho_rest=corr(x[keep],d.loc[keep,t]),
                   cov_rest=x[keep].cov(d.loc[keep,t]),rho_clean=corr(x[clean],d.loc[clean,t]),
                   first_days=z.until_revision.median(),second_days=z.until_outcome.median()))
            for lag in [1,4]:
                old=d.reindex(d.index-lag);old.index=d.index
                change=d-old
                year0=y.reindex(y.index-lag);year0.index=y.index
                for name,mask in [("all",change.paired.notna()),("clean",change.paired.notna()&((year0>2023)|(y<2020)))]:
                    a=change[mask]
                    trends.append(dict(axis=axis,component=t,sample=name,lag=lag,n=len(a),rho=corr(a.paired,a[t])))
            cur=d[[t,"paired"]].copy()
            cur["before"]=x.reindex(x.index-1).to_numpy()
            cur["future"]=x.reindex(x.index+1).to_numpy()
            cur=cur.dropna()
            w=cur-cur.groupby(y).transform("mean")
            offsets.append(dict(axis=axis,component=t,n=len(cur),lag=corr(cur.before,cur[t]),
                    current=corr(cur.paired,cur[t]),future_forbidden=corr(cur.future,cur[t]),demeaned_forbidden=corr(w.paired,w[t])))
    out(pd.DataFrame(covs),"r1592/by_year.csv")
    out(pd.DataFrame(trends),"r1593/changes.csv")
    out(pd.DataFrame(offsets),"r1594/placebo.csv")
    a=pd.DataFrame(results)
    out(a,"r1595/summary.csv")
    print(a.round(4).to_string(index=False))
if __name__=="__main__":run()
