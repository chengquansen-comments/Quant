"""ECB-ENERGY-REV 1.0. Mature on publication of the next forecast, independent of realization."""
from wedge1589 import pd,np,out,Path,ridge,nonoverlap,compare,store
def sample():
    f=pd.read_csv("r1541/targets.csv",parse_dates=["origin"]).dropna(subset=["origin"])
    d=f.pivot(index="period",columns=["axis","h"],values="value")
    d.columns=[a+str(h) for a,h in d.columns]
    a=f[(f.period>="2002Q1")&f.h.eq(2)][["period","origin","axis","target","hold","value"]]
    future=f[f.h==1][["period","origin","axis","target","value"]].rename(columns={"period":"later","origin":"mature","value":"forecast"})
    a=a.merge(future,how="left",on=["axis","target"],validate="one_to_one")
    a["revision"]=a.forecast-a.value
    a["days"]=(a.mature-a.origin).dt.days
    out(a,"r1596/matches.csv")
    z=a.dropna(subset=["mature"]).copy()
    assert (z.mature>z.origin).all() and (pd.PeriodIndex(z.period,freq="Q")+4==pd.PeriodIndex(z.later,freq="Q")).all()
    z=z.merge(d.reset_index(),on="period").merge(pd.read_csv("r1584/prices.csv"),on="period")
    z["near"]=np.where(z.axis=="HICP",z.HICP1,z.RGDP1)
    for h in ["1","2"]:z["other"+h]=np.where(z.axis=="HICP",z["RGDP"+h],z["HICP"+h])
    dates=pd.read_csv("r1585/calendar.csv",parse_dates=["origin"])
    assert not dates.duplicated(["origin","clock"]).any()
    dates=dates[["origin","period","clock","supplyB3","demandB3","rate","change"]]
    v=z.merge(dates,on=["origin","period"])
    for k in ("public","prior"):
        b=v[v.clock==k]
        assert len(b)==2*(dates.clock==k).sum()
    return v
def predict(g,version):
    a=g.sort_values("origin")
    assert a.origin.is_unique and a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    ix=np.flatnonzero(n>=24)
    z=a.iloc[ix][["axis","period","origin","target","mature","clock","days","paired","aggregate","revision"]].copy()
    z["year"]=z.mature.dt.year
    z["version"]=version
    z["n_train"]=n[ix]
    z["latest"]=a.mature.iloc[n[ix]-1].array
    assert (z.latest<z.origin).all()
    z["zero"]=0.
    z["slope"]=(a.near-a.value).iloc[ix]
    y=a.revision.to_numpy()
    z["U"]=[np.mean(y[:n[i]]) for i in ix]
    z["historical_median"]=[np.median(y[:n[i]]) for i in ix]
    s=["near","value","hold"]
    c=s+["other1","other2","supplyB3","demandB3","change","rate"]
    for k,cols in [("S",s),("C",c),("Sx",s+[version]),("Cx",c+[version])]:
        x=a[cols].to_numpy(float)
        assert np.isfinite(x).all()
        z[k]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    return z
def run():
    for n in range(1596,1601):Path("r"+str(n)).mkdir(exist_ok=True)
    x=sample()
    keys=["axis","clock"]
    a=pd.concat([predict(g,k) for _,g in x.groupby(keys) for k in ["paired","aggregate"]],ignore_index=True)
    store(a,"r1597/paths.csv.gz")
    stats=[];support=[]
    for label,v in a.groupby(keys+["version"]):
        meta=dict(zip(keys+["version"],label))
        r=compare(v.rename(columns={"revision":"error","slope":"unchanged","historical_median":"vote"}))
        r={key.replace("unchanged","slope").replace("vote","historical_median"):val for key,val in r.items()}
        stats.append(dict(**meta,**r))
        sign=np.sign(v.revision)
        support.append(dict(**meta,n=len(v),median=v.days.median(),earliest=v.days.min(),latest=v.days.max(),
            gap=(v.origin-v.latest).dt.days.min(),rises=(sign>0).sum(),falls=(sign<0).sum(),
            episodes_up=((sign>0)&(sign.shift()!=1)).sum(),episodes_down=((sign<0)&(sign.shift()!=-1)).sum(),
            **{k:int((sign*v[k]>0).sum()) for k in ["slope","U","historical_median","S","Sx","C","Cx"]}))
    m=pd.DataFrame(stats)
    out(m,"r1598/models.csv")
    out(pd.DataFrame(support),"r1599/signs.csv")
    scores=[]
    for k,g in m.groupby("axis"):
        a=g.query("clock=='public' & version=='paired'").iloc[0]
        scores.append(dict(id="ENERGY-REVISIONS-"+k,asset=k,n=a.n,independent=a.independent,skill=a.C_full,simple=a.S_full,
            vs_zero=1-a.Cx/a.zero,pass_screen=g.pass_screen.all(),outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if g.pass_screen.all() else "REJECTED"))
    s=pd.DataFrame(scores);out(s,"r1600/scores.csv")
    print(s.to_string(index=False))
if __name__=="__main__":run()
