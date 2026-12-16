"""UPDATE-ATTRIBUTION. Predictions do not depend on same-month future input availability."""
from insurance1449 import pd,np,out,axes,store
from turn422 import ridge
times=["mid","end","refresh"]
def path(a,k,tag):
    common=[k,k+"prior"];full=common+[u for u in axes if u!=k]+["spread","slope"]
    claims=["initial","season","continuing"]
    frames={t:a[a["mode"]==t].sort_values("origin").set_index("origin") for t in times}
    valid={t:f[full+claims].notna().all(axis=1)&f.ok for t,f in frames.items()}
    # Every decision runs on the current clock's available dates.
    keep={}
    for t,f in frames.items():
        keep[t]=set(f.index[valid[t]])
    trainable=set.intersection(*keep.values())
    all_dates=sorted(set.union(*keep.values()))
    label=frames["mid"].reindex(all_dates)
    h=int(label.h.iloc[0])
    good=label.y.notna()
    if tag=="clean":good&=(label.index.year>2021)|(label.mature.dt.year<2020)
    train=[t for t in all_dates if t in trainable and good.loc[t]]
    planned=label.loc[train]
    y=planned.y.to_numpy()
    n=np.searchsorted(planned.mature.array.asi8,pd.PeriodIndex(all_dates,freq="M").asi8,side="left")
    outrows=[]
    for j,date in enumerate(all_dates):
        size=n[j]
        if size<60:continue
        assert planned.mature.iloc[size-1]<date
        origin=dict(origin=date,n_train=size,last=planned.mature.iloc[size-1],target=k,h=h,sample=tag,
           y=label.at[date,"y"],eligible=bool(good.at[date]),U=y[:size].mean())
        # Later data only enter their own forecasts and conditional attribution, never the midmonth prediction.
        for t in times:
            origin[t+"_known"]=date in keep[t]
        outrows.append(origin)
    z=pd.DataFrame(outrows).set_index("origin")
    for labelname,base in [("S",common),("C",full)]:
        for term,keys in [("0",base),("x",base+claims)]:
            name=labelname+term
            for t in times:
                train_x=frames[t].loc[train,keys].to_numpy(float)
                for u in ([t,times[times.index(t)+1]] if t!="refresh" else [t]):
                    field=name+"_"+t+("_new" if u!=t else "")
                    points=frames[u].reindex(z.index)[keys].to_numpy(float)
                    pred=[]
                    for i,(date,r) in enumerate(z.iterrows()):
                        count=int(r.n_train)
                        pred.append(ridge(train_x[:count],y[:count],points[i]) if date in keep[u] and date in keep[t] else np.nan)
                    z[field]=pred
            if term=="0":
                assert np.nanmax(abs(z[name+"_mid"]-z[name+"_end"]))<1e-10
                assert np.nanmax(abs(z[name+"_mid"]-z[name+"_mid_new"]))<1e-10
    return z.reset_index()
def run():
    x=pd.read_csv("r1444/panel.csv")
    x.origin=pd.PeriodIndex(x.origin,freq="M")
    y=pd.read_csv("r1191/outcomes.csv")[["origin","target","h","mature","y"]]
    for k in ["origin","mature"]:y[k]=pd.PeriodIndex(y[k],freq="M")
    parts=[]
    for (k,h),g in y.groupby(["target","h"]):
        for span,f in x.groupby("span"):
            a=f.merge(g,on="origin",how="left",validate="many_to_one")
            for tag in ["all","clean"]:
                z=path(a,k,tag)
                parts.append(z.assign(span=span))
    p=pd.concat(parts,ignore_index=True)
    store(p,"r1450/paths.csv.gz")
    actual=p[p.eligible & p.mid_known & p.end_known & p.refresh_known].copy()
    actual["common"]=actual.groupby(["target","h","origin"]).origin.transform("size")==4
    historical=pd.read_csv("r1446/paths.csv.gz").query("common")
    kept=historical[["target","h","origin"]].drop_duplicates()
    kept.origin=pd.PeriodIndex(kept.origin,freq="M")
    actual=actual.merge(kept.assign(prior_scope=True),how="left",on=["target","h","origin"],validate="many_to_one")
    rows=[];by_year=[]
    for key,g in actual.groupby(["target","h","span","sample"]):
        for sample,v in [("own",g),("common",g[g.common]),("prior",g[g.common&g.prior_scope.eq(True)])]:
            truth=v.y
            for model in ["S0","C0","Sx","Cx"]:
                for start,end,step in [("mid","end","weekly"),("end","refresh","macro")]:
                    a=(v[model+"_"+start]-truth)**2;b=(v[model+"_"+start+"_new"]-truth)**2;c=(v[model+"_"+end]-truth)**2
                    assert a.notna().all() and b.notna().all() and c.notna().all()
                    delta=a-c
                    first=(a-b).mean()/a.mean();second=(b-c).mean()/a.mean()
                    assert abs(first+second-(1-c.mean()/a.mean()))<1e-10
                    keep=~v.index.isin(delta.nlargest(2).index)
                    info=dict(zip(["target","h","span","sample"],key),comparison=sample,model=model,step=step)
                    yr=v.origin.dt.year
                    q=delta.groupby(yr).sum()
                    rows.append(dict(**info,n=len(v),before=a.mean(),input_only=b.mean(),after=c.mean(),U=((v.U-truth)**2).mean(),
                          input_gain=first,refit_gain=second,total=delta.sum()/a.sum(),trim=delta[keep].sum()/a[keep].sum(),
                          best_year=q.idxmax(),worst_year=q.idxmin(),positive_years=(q>0).sum(),years=len(q)))
                    if sample in ["common","prior"]:
                        for t,w in q.items():
                            by_year.append(dict(**info,year=t,n=yr.eq(t).sum(),improvement=w))
    results=pd.DataFrame(rows)
    out(results,"r1451/parts.csv")
    out(pd.DataFrame(by_year),"r1452/years.csv")
    short=results.query("sample=='all' & span=='current' & comparison=='common' & model=='Cx'")
    out(short,"r1453/overview.csv")
    print(len(p),len(actual),short[short.h==1][["target","step","n","input_gain","refit_gain","total"]].round(5).to_string(index=False))
if __name__=="__main__":run()
