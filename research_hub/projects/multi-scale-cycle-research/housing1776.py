"""EA-HOUSING-NEWS 1.0. Forecast macro changes after allowing for observed policy and previous mortgage quotes."""
from quantities1707 import pd,np,Path,features,day,releases,build_panel,ridge,store,out,keys,evaluate
old=["prior_short","prior_long","old_policy","step","since"]
added=["short_move","twist"]
def labels():
    z=pd.read_csv("r1764/combined.csv",parse_dates=["day"]).rename(columns={"day":"origin"})
    z["month_end"]=pd.PeriodIndex(z.period,freq="M").end_time.normalize()
    z["prior_short"]=100*z.short.shift();z["prior_long"]=100*z.long.shift()
    z["twist"]=z.slope.diff()
    mkt=pd.read_csv("r1217/map.csv",parse_dates=["effective"]).set_index("effective").level
    level=mkt.reindex(z.month_end,method="ffill").to_numpy()*100
    z["old_policy"]=np.roll(level,1)
    z["step"]=(level-z.old_policy).round(5)
    z["base_policy"]=level
    t=z[z.origin.between("2007-07-01","2025-10-30")&~z.origin.between("2014-01-01","2014-04-30")].copy()
    t["complete"]=t[added+old[:-1]].notna().all(axis=1)
    out(t,"r1770/inputs.csv")
    t=t[t.complete].copy()
    t["news"]=t.short_move;t["source"]="H"
    i,p,m,c,_,end=releases(corrected=True,save=False)
    v,origin=build_panel(i,p,m,c,t,end)
    x=v.merge(t[["origin","period","month_end","base_policy"]+old[:-1]+added],on="origin",validate="many_to_one")
    x["since"]=(100*x.rate-x.base_policy).round(5)
    assert (x.M<=x.origin).all() and (x.month_end<x.origin).all()
    out(x[x.delay==0].groupby(["target","h"]).agg(n=("origin","size"),distinct=("mature","nunique"),
        start=("origin","min"),end=("origin","max")).reset_index(),"r1771/support.csv")
    store(x,"r1772/labels.csv.gz")
    quantity=pd.read_csv("r1696/long.csv",parse_dates=["day"]).query("axis=='M3'")[["day","period"]]
    timing=t.merge(quantity,on="period",validate="one_to_one")
    timing["after_money"]=(timing.origin-timing.day).dt.days
    out(timing[["period","month_end","day","origin","after_money"]],"r1775/paired.csv")
    return x
def model(g):
    a=g.sort_values("origin")
    assert a.origin.is_unique and a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    ids=np.flatnonzero(n>=36)
    v=a.iloc[ids][keys+["origin","start","mature","truth","carry"]+old+added].copy()
    v["n_train"]=n[ids];v["last"]=a.mature.iloc[n[ids]-1].array
    assert (v["last"]<v.origin).all()
    y=a.truth.to_numpy()
    v["zero"]=0.;v["mean"]=[y[:n[i]].mean() for i in ids]
    for k,core in [("S",features[a.target.iloc[0]]),("C",sum(features.values(),[]))]:
        for extra,suffix in [([],""),(added,"x")]:
            x=a[core+old+extra].to_numpy(float)
            assert np.isfinite(x).all()
            v[k+suffix]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ids]
    return v
def run():
    for n in range(1770,1777):Path("r"+str(n)).mkdir(exist_ok=True)
    d=labels()
    a=pd.concat([model(g) for _,g in d.groupby(keys)],ignore_index=True)
    store(a,"r1773/paths.csv.gz")
    rows=[]
    for key,g in a.groupby(keys):
        least=[min(g[k].gt(0).sum(),g[k].lt(0).sum()) for k in added]
        item=evaluate(g.assign(news=g[added[np.argmin(least)]]))
        if len(g)<80:item.update(support=False,pass_screen=False)
        rows.append(dict(zip(keys,key),**item))
    s=pd.DataFrame(rows)
    s["vs_simple"]=1-s.mse_Cx/s[["mse_zero","mse_mean","mse_carry"]].min(axis=1)
    out(s,"r1774/metrics.csv")
    scores=[]
    for (k,h),g in s.groupby(["target","h"]):
        assert len(g)==2
        r=g[g.delay==0].iloc[0]
        scores.append(dict(id=f"EA-HOUSING-{k}-{h}",asset=k,h=h,n=r.n,independent=r.independent,skill=r.mse_C_full,
           simple=r.mse_S_full,best=r.vs_simple,pass_screen=g.pass_screen.all(),
           outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if g.pass_screen.all() else "REJECTED"))
    z=pd.DataFrame(scores);out(z,"r1776/scores.csv")
    print(z.round(4).to_string(index=False))
if __name__=="__main__":run()
