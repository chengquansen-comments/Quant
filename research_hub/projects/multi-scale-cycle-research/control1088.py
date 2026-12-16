"""PRICE-CONTROL-AUDIT 1.0. Matched group levels and out-of-sample scores answer different questions."""
from validate1085 import pd,np,out
def build():
    x=pd.read_csv("r1085/primary.csv",parse_dates=["origin","limit","mature"])
    x=x.set_index("origin",drop=False)
    rows=[];edges=[]
    for t,r in x.iterrows():
        prior=x[x.mature<t]
        same=prior[(~prior.turn)&(prior.side==r.side)&(prior.target_state==r.target_state)&(prior.known==r.known)]
        for label in ["nearest","five_year","age_free","training"]:
            if label=="training":
                candidates=prior.index.to_list()
                chosen=candidates
            else:
                pool=same[same.origin>=t-pd.DateOffset(years=5)] if label=="five_year" else same
                dates=sorted(pool.index,key=lambda j:(abs(x.at[j,"age"]-r.age),-j.value))
                candidates=dates if label=="age_free" else dates[:5]
                if label=="age_free":chosen=candidates
                else:
                    chosen=[]
                    for j in candidates:
                        if all(j>=x.at[k,"limit"] or x.at[j,"limit"]<=k for k in chosen):chosen.append(j)
            fitted=len(chosen)>=3
            guess=x.loc[chosen,"y"].mean() if fitted else np.nan
            if label=="nearest" and r.turn:
                assert len(chosen)==r.n
                if chosen:assert r.controls=="|".join(str(q.date()) for q in chosen)
                if fitted:
                    assert abs(guess-r.base)<1e-8
                    for j in chosen:
                        edges.append(dict(event=t,control=j,weight=1/len(chosen),y=x.at[j,"y"],side=r.side,state=r.target_state))
            rows.append(dict(origin=t,side=r.side,method=label,turn=r.turn,y=r.y,matched=fitted,estimate=guess,gap=r.y-guess,
                             n=len(chosen),known=r.known,scored=pd.notna(r.Cx)))
    e=pd.DataFrame(edges)
    out(e,"r1086/links.csv")
    w=e.groupby("control").agg(uses=("y","size"),weight=("weight","sum"),actual=("y","first")).reset_index()
    out(w,"r1086/reuse.csv")
    qty=[]
    for k,v in [("all",x),("other",x[~x.turn]),("turn",x[x.turn]),("matched",x[x.n>=3]),("without",x[x.turn&(x.n<3)])]:
        qty.append(dict(group=k,n=len(v),yes=v.y.sum(),rate=v.y.mean(),distinct=v.target_date.nunique()))
    out(pd.DataFrame(qty),"r1086/groups.csv")
    report=pd.DataFrame(rows)
    out(report,"r1087/dates.csv")
    all_dates=set.intersection(*(set(v.origin) for _,v in report[report.matched].groupby("method")))
    summaries=[]
    for (label,turn),v in report[report.matched].groupby(["method","turn"]):
        for scope,t in [("available",v),("shared",v[v.origin.isin(all_dates)]),("scored",v[v.scored])]:
            if len(t):
                summaries.append(dict(method=label,turn=turn,scope=scope,n=len(t),observed=t.y.mean(),reference=t.estimate.mean(),
                     diff=t.gap.mean(),brier=(t.gap**2).mean()))
    out(pd.DataFrame(summaries),"r1087/comparison.csv")
    rows=[]
    a=x[x.Cx.notna()]
    for window,v in [("full",a),("past",a[a.limit.dt.year<2017]),("recent",a[a.origin.dt.year>=2017])]:
        for k,z in [("all",v),("other",v[~v.turn]),("turn",v[v.turn]),("match",v[v.n>=3])]:
            for model in ["U","S","C","Sx","Cx"]:
                pred=z[model]
                rows.append(dict(era=window,group=k,model=model,n=len(z),mean=pred.mean(),fraction=z.y.mean(),
                          low=sum(pred<=.01000001),high=sum(pred>=.98999999),brier=((pred-z.y)**2).mean()))
    out(pd.DataFrame(rows),"r1088/calibration.csv")
    print(len(e),len(w),w.uses.max(),w.weight.sum()**2/(w.weight**2).sum(),w.actual.mean())
if __name__=="__main__":build()
