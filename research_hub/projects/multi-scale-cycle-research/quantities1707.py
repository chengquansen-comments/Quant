"""EA-QUANTITY-NEWS 1.0. Value of money growth, conditional on the state before publication."""
from news1667 import pd,np,out,Path,build_panel,releases,features,day,store
from matrix1671 import ridge,evaluate
keys=["target","h","delay"]
old=["old_M1","old_M3"]
new=["current_change_M1","current_change_M3"]
restate=["restated_M1","restated_M3"]
def labels():
    d=pd.read_csv("r1696/long.csv",parse_dates=["day"])
    t=d.pivot(index="day",columns="axis",values=["current_change","old","restated"]).sort_index()
    t.columns=[u+"_"+v for u,v in t.columns]
    t=t.loc["2007-07-01":"2025-10-30"]
    t=t[~((t.index>=pd.Timestamp("2014-01-01"))&(t.index<=pd.Timestamp("2014-04-30")))]
    assert t.notna().all().all() and t.index.is_unique
    a=t.reset_index().rename(columns={"day":"origin"})
    a["source"]="Q";a["news"]=a.current_change_M3
    i,p,m,c,_,cap=releases(corrected=True,save=False)
    v,records=build_panel(i,p,m,c,a,cap)
    out(records.merge(t,left_on="origin",right_index=True),"r1701/inputs.csv")
    z=v.merge(t,left_on="origin",right_index=True)
    store(z,"r1702/labels.csv.gz")
    out(z[z.delay==0].groupby(["target","h"]).agg(n=("origin","size"),labels=("mature","nunique"),first=("origin","min"),
        last=("origin","max"),end=("mature","max")).reset_index(),"r1702/support.csv")
    return z
def fit(g):
    a=g.sort_values("origin")
    assert a.origin.is_unique and a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    ix=np.flatnonzero(n>=24)
    v=a.iloc[ix][keys+["origin","start","mature","truth","carry"]+new+restate].copy()
    v["n_train"]=n[ix];v["last"]=a.mature.iloc[n[ix]-1].array
    assert (v["last"]<v.origin).all()
    y=a.truth.to_numpy()
    v["zero"]=0.;v["mean"]=[y[:n[i]].mean() for i in ix]
    for k,base in [("S",features[a.target.iloc[0]]),("C",sum(features.values(),[]))]:
        for code,spec in [("raw",[]),("",old),("x",old+new),("r",old+restate),("rx",old+restate+new)]:
            x=a[base+spec].to_numpy(float)
            assert np.isfinite(x).all()
            v[k+code]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    return v
def run():
    for n in range(1701,1708):Path("r"+str(n)).mkdir(exist_ok=True)
    d=labels()
    a=pd.concat([fit(g) for _,g in d.groupby(keys)],ignore_index=True)
    store(a,"r1703/predictions.csv.gz")
    out(a.groupby(keys).agg(n=("origin","size"),minimum=("n_train","min"),maximum=("n_train","max"),
        labels=("mature","nunique"),first=("origin","min"),last=("origin","max")).reset_index(),"r1704/coverage.csv")
    rows=[]
    for key,g in a.groupby(keys):
        for name,before,after in [("fresh","","x"),("controlled","r","rx"),("old","raw",""),("revision","","r")]:
            z=g.copy()
            for lab in ["S","C"]:
                z[lab]=g[lab+before]
                z[lab+"x"]=g[lab+after]
            counts=[min((g[k]>0).sum(),(g[k]<0).sum()) for k in new]
            z["news"]=g[new[np.argmin(counts)]]
            rows.append(dict(zip(keys,key),version=name,**evaluate(z)))
    x=pd.DataFrame(rows)
    out(x,"r1705/comparison.csv")
    main=x[x.delay==0].copy()
    main["best"]=1-main.mse_Cx/main[["mse_zero","mse_carry","mse_mean"]].min(axis=1)
    out(main[["target","h","version","n","labels","independent","mse_S_full","mse_C_full","mae_C_full","best"]],"r1706/information.csv")
    scores=[]
    for (k,h),g in x[x.version.isin(["fresh","controlled"])].groupby(["target","h"]):
        assert len(g)==4
        q=g.query("delay==0 & version=='fresh'").iloc[0]
        scores.append(dict(id=f"EA-MONEY-TO-{k}-{h}",asset=k,h=h,n=q.n,independent=q.independent,skill=q.mse_C_full,
           simple=q.mse_S_full,pass_screen=g.pass_screen.all(),outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if g.pass_screen.all() else "REJECTED"))
    z=pd.DataFrame(scores)
    out(z,"r1707/scores.csv")
    print(z.outcome.value_counts())
    print(main[main.version=="fresh"].nlargest(5,"mse_C_full")[["target","h","n","independent","mse_C_full","mse_S_full","best"]].round(4).to_string(index=False))
if __name__=="__main__":run()
