"""EA-NEWS-MATRIX 1.0. Marginal information by release, horizon and target clock."""
from news1667 import pd,np,out,Path,store,features,day
from eurofx1510 import ridge,nonoverlap
groups=["source","target","h","delay"]
def expand(g):
    a=g.sort_values("origin")
    assert a.origin.is_unique and a.mature.is_monotonic_increasing
    n=np.searchsorted(a.mature.values,a.origin.values,side="left")
    idx=np.flatnonzero(n>=24)
    v=a.iloc[idx][groups+["origin","mature","truth","news","carry","start"]].copy()
    v["n_train"]=n[idx]
    v["latest"]=a.mature.iloc[n[idx]-1].array
    assert (v.latest<v.origin).all()
    simple=features[a.target.iloc[0]]+features[a.source.iloc[0]]
    full=sum(features.values(),[])
    y=a.truth.to_numpy()
    v["mean"]=[y[:n[i]].mean() for i in idx]
    v["zero"]=0.
    for k,f in [("S",simple),("C",full),("Sx",simple+["news"]),("Cx",full+["news"])]:
        x=a[f].to_numpy(float)
        assert np.isfinite(x).all()
        v[k]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in idx]
    return v
def evaluate(g):
    g=g.sort_values("origin").reset_index(drop=True)
    sep=nonoverlap(g.assign(end=g.mature+day))
    y=g.origin.dt.year;end=g.mature.dt.year
    i,j=np.where(g.mature.values[:,None]<g.origin.values[None,:])
    least=min(g.news.gt(1.e-10).sum(),g.news.lt(-1.e-10).sum())
    ok=len(g)>=60 and y.nunique()>=10 and sep.sum()>=20 and least>=12
    result=dict(n=len(g),labels=g.mature.nunique(),independent=sep.sum(),least=least,years=y.nunique(),support=ok)
    for p,label in [(1,"mae"),(2,"mse")]:
        loss=g[["zero","mean","carry","S","C","Sx","Cx"]].sub(g.truth,axis=0).abs().pow(p)
        mean=loss.mean()
        grouped=loss.groupby(g.mature).mean().mean()
        result.update({label+"_"+k:v for k,v in mean.items()})
        for k in ["S","C"]:
            delta=(loss[k]-loss[k+"x"]).to_numpy()
            def gain(mask):
                den=loss.loc[mask,k].sum()
                return delta[mask].sum()/den if den>0 else np.nan
            pick=np.argmax(delta[i]+delta[j])
            checks=dict(full=gain(y.notna()),equal=1-grouped[k+"x"]/grouped[k],split=gain(sep),
                        trim=gain(~np.isin(np.arange(len(g)),[i[pick],j[pick]])),
                        year=min(gain((end<t)|(y>t)) for t in range(y.min(),end.max()+1)),
                        pandemic=gain((end<2020)|(y>2021)),energy=gain((end<2022)|(y>2023)))
            ok &= mean[k+"x"]<mean.iloc[:3].min() and (p==1 or checks["full"]>=.01) and all(q>0 for q in checks.values())
            result.update({label+"_"+k+"_"+f:q for f,q in checks.items()})
    return dict(**result,pass_screen=bool(ok))
def run(*,corrected):
    for n in range(1668,1672):Path("r"+str(n)).mkdir(exist_ok=True)
    v=pd.read_csv("r1672/labels.csv.gz" if corrected else "r1667/labels.csv.gz",parse_dates=["origin","mature","start"])
    z=pd.concat([expand(g) for _,g in v.groupby(groups)],ignore_index=True)
    store(z,"r1672/forecasts.csv.gz" if corrected else "r1668/forecasts.csv.gz")
    table=pd.DataFrame([dict(zip(groups,key),**evaluate(g)) for key,g in z.groupby(groups)])
    out(table,"r1672/metrics.csv" if corrected else "r1669/metrics.csv")
    main=table[table.delay==0].copy()
    main["beyond"]=1-main.mse_Cx/main[["mse_zero","mse_mean","mse_carry"]].min(axis=1)
    out(main[groups+["n","labels","independent","least","mse_S_full","mse_C_full","mse_C_equal","mae_C_full","beyond","mse_C_split","mse_C_trim"]],"r1672/primary.csv" if corrected else "r1670/primary.csv")
    scores=[]
    for (s,t,h),g in table.groupby(groups[:3]):
        r=g[g.delay==0].iloc[0]
        assert len(g)==2
        passed=g.pass_screen.all()
        scores.append(dict(id=f"EA-NEWS-{s}-{t}-{h}",asset=t,source=s,h=h,n=r.n,independent=r.independent,skill=r.mse_C_full,simple=r.mse_S_full,
           pass_screen=passed,outcome="BLOCKED" if not g.support.all() else "EXPLORATORY" if passed else "REJECTED"))
    a=pd.DataFrame(scores)
    out(a,"r1671/revised.csv" if corrected else "r1671/scores.csv")
    print(len(z),a.outcome.value_counts())
    print(main.nlargest(7,"mse_C_full")[["source","target","h","n","labels","independent","least","mse_S_full","mse_C_full","mae_C_full","beyond","mse_C_trim"]].round(4).to_string(index=False))
if __name__=="__main__":run(corrected=False)
