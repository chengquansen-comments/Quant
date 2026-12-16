"""FX-CLOCK-ATTRIBUTION 1.0. No forecast is dated before its own input or training cutoff."""
from eurofx1510 import pd,np,out,windows,fit,ridge
models=["S","C","Sx","Cx","U","hold"]
def score(g):
    loss=g[models].sub(g.truth,axis=0).pow(2)
    means=loss.mean()
    info=dict(n=len(g),**means.to_dict())
    for b in ["S","C"]:
        x=loss[b]-loss[b+"x"]
        info[b+"_gain"]=x.sum()/loss[b].sum()
        info[b+"_points"]=x.mean()
        info[b+"_wins"]=int((x>0).sum())
    return info
def paired(a,b):
    both=a.merge(b,on="period",suffixes=("_day","_quarter"),validate="one_to_one").sort_values("period").dropna(subset=["prev_s_day","prev_s_quarter"])
    values=both.vol_quarter.to_numpy();rows=[]
    s=["prev_s","prev_d","standards","demand","r21","v21"]
    c=s+["r63","v63","rate","prior"]
    extra=["forecast_s","forecast_d"]
    no_now=["prev_s","prev_d","r21","v21","r63","v63","rate","prior"]
    for i,(_,q) in enumerate(both.iterrows()):
        count=(both.mature_quarter<q.origin_day).sum()
        if count<24:continue
        assert count<=i and both.mature_quarter.iloc[count-1]<q.origin_day<=q.origin_quarter
        y=values[:count]
        for clock in ["day","quarter"]:
            info=dict(period=q.period,decision=q["origin_"+clock],start=q.origin_quarter,end=q.end_quarter,clock=clock,
                    last=both.mature_quarter.iloc[count-1],n_train=count,truth=values[i],U=y.mean(),hold=q["v21_"+clock])
            for label,cols in [("S",s),("C",c),("Sx",s+extra),("Cx",c+extra),("no_now",no_now),("no_actual",no_now+extra)]:
                x=both[[k+"_"+clock for k in cols]].to_numpy(dtype=float)
                info[label]=ridge(x[:count],y,x[i])
            rows.append(info)
    paths=pd.DataFrame(rows)
    out(paths,"r1513/paired.csv")
    loss=[]
    for clock,g in paths.groupby("clock"):
        e=g[models+["no_now","no_actual"]].sub(g.truth,axis=0)
        for p in [1,2]:
            q=e.abs().pow(p)
            loss.append(dict(clock=clock,n=len(q),loss=p,**q.mean().to_dict()))
    out(pd.DataFrame(loss),"r1514/comparison.csv")
    results=[]
    for label in models+["no_now","no_actual"]:
        e=paths.pivot(index="period",columns="clock",values=label)
        y=paths[paths.clock=="day"].set_index("period").truth.reindex(e.index)
        error=e.sub(y,axis=0).pow(2)
        gap=error.day-error.quarter
        keep=~gap.index.isin(gap.nlargest(2).index)
        results.append(dict(model=label,n=len(y),late_better=gap.gt(0).sum(),early_better=gap.lt(0).sum(),
             ms_early=error.day.mean(),ms_late=error.quarter.mean(),gain=gap.sum()/error.day.sum(),
             trim=gap[keep].sum()/error.day[keep].sum()))
    out(pd.DataFrame(results),"r1515/updates.csv")
def run():
    v=windows().query("asset=='EURUSD' & delay==0 & h==5").copy()
    a=v[v.clock=="known"].sort_values("origin")
    b=v[v.clock=="conservative"].sort_values("origin")
    z=b[b.period.isin(a.period)]
    def resolve(g):return list(fit(g))[-1]
    first,all_end,restricted=map(resolve,[a,b,z])
    old=pd.read_csv("r1511/main.csv").query("delay==0")
    for frame in [first,all_end]:
        prior=old[old.clock==frame.clock.iloc[0]].set_index("period")
        assert prior.index.equals(frame.set_index("period").index)
        assert np.allclose(prior[models],frame[models],atol=1e-9,rtol=0)
    common=set(first.period)&set(all_end.period)&set(restricted.period)
    rows=[dict(kind="quarter_original",**score(all_end)),dict(kind="day_original",**score(first))]
    for k,g in [("quarter_matched",all_end),("quarter_retrained",restricted),("day_matched",first)]:
        t=g[g.period.isin(common)]
        assert len(t)==len(common)
        rows.append(dict(kind=k,**score(t)))
    out(pd.DataFrame(rows),"r1512/scope.csv")
    q=a[a.period.isin(common)].merge(b,on="period",suffixes=("_day","_late"),validate="one_to_one")
    assert (q.end_day<q.origin_late).all()
    out(q[["period","origin_day","end_day","origin_late","end_late"]],"r1513/intervals.csv")
    paired(a,b)
if __name__=="__main__":run()
