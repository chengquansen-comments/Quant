"""GDP-NOW-STAGES 1.0. Separate clocks, benchmark info sets and common comparisons."""
from atl1390 import series,pd,np,out
from expect429 import survey
stages=["month1","month2","end","plus10","plus20"]
models=["estimate","initial","previous","history","survey_prior","survey_now","current_previous"]
def features():
    v=pd.read_csv("r1387/nowcasts.csv",parse_dates=["day","edition"])
    v.quarter=pd.PeriodIndex(v.quarter,freq="Q")
    g=pd.read_csv("r1387/gdp.csv",parse_dates=["edition"])
    g.quarter=pd.PeriodIndex(g.quarter,freq="Q")
    first=g[g["first"]].set_index("quarter")
    spf=survey()
    raw=series()["GDPC1"]
    snapshots=pd.DatetimeIndex(sorted(raw))
    rows=[];final=[]
    for q in pd.period_range(v.quarter.min(),v.quarter.max(),freq="Q"):
        updates=v[v.quarter==q].sort_values("day")
        dt=first.at[q,"edition"] if q in first.index else pd.NaT
        y=first.at[q,"annualized"] if q in first.index else np.nan
        if pd.notna(dt):
            last=updates[updates.day<dt]
            if not last.empty:final.append(dict(quarter=q,actual=dt,last=last.day.iloc[-1],gap=(dt-last.day.iloc[-1]).days,
                     estimate=last.estimate.iloc[-1],truth=y,n=len(last)))
        end=q.end_time.normalize()
        deadlines=[(q.asfreq("M","start")+j).end_time.normalize() for j in [0,1,2]]+[end+pd.Timedelta(days=h) for h in [10,20]]
        for stage,t in zip(stages,deadlines):
            for delay in [0,1]:
                day=t-pd.Timedelta(days=delay)
                info=dict(quarter=q,stage=stage,delay=delay,origin=t,first_publication=dt,truth=y)
                if t>pd.Timestamp("2026-12-15"):
                    rows.append(dict(**info,status="future_cut"));continue
                if pd.notna(dt) and dt<=t:
                    rows.append(dict(**info,status="already_known"));continue
                ref=updates[updates.day<=day]
                if ref.empty:
                    rows.append(dict(**info,status="unavailable"));continue
                last=ref.iloc[-1]
                issued=snapshots[snapshots.searchsorted(t,side="right")-1]
                x=raw[issued]
                known=first[first.edition<=t]
                previous=known.at[q-1,"annualized"] if q-1 in known.index else np.nan
                current=100*((x[q-1]/x[q-2])**4-1) if (q-1 in x.index and q-2 in x.index) else np.nan
                prior=spf.at[q-1,"gnext"] if q-1 in spf.index else np.nan
                now=spf.at[q,"gnow"] if t>=end and q in spf.index else np.nan
                assert last.day<=day and issued<=t
                rows.append(dict(**info,status="ok" if pd.notna(dt) else "pending",version=last.day,estimate=last.estimate,
                   n_updates=len(ref),latest_gdp=issued,age=(t-last.day).days,initial=ref.estimate.iloc[0],
                   lead=(dt-t).days if pd.notna(dt) else None,previous=previous,current_previous=current,
                   history=known.annualized.mean() if len(known)>=8 else np.nan,n_train=len(known),
                   survey_prior=prior,survey_now=now))
    z=pd.DataFrame(rows)
    out(z,"r1391/available.csv")
    out(pd.DataFrame(final),"r1391/expost.csv")
    print(z.groupby(["delay","status"]).size())
    return z
def run():
    z=features()
    v=z[z.status.eq("ok")].copy()
    a=v.dropna(subset=models[:5])
    match=set(a.groupby(["quarter"]).size().loc[lambda x:x==10].index)
    metrics=[];directions=[];corrections=[];checks=[];exclusions=[]
    for (stage,delay),d in v.groupby(["stage","delay"]):
        for sample,f in [("available",d),("common",d[d.quarter.isin(match)])]:
            for key in models:
                b=f.dropna(subset=[key])
                if not len(b):continue
                info=dict(stage=stage,delay=delay,sample=sample,model=key)
                e=b[key]-b.truth
                metrics.append(dict(**info,n=len(b),first=b.quarter.min(),last=b.quarter.max(),lead=b.lead.median(),
                    bias=e.mean(),mae=e.abs().mean(),median=e.abs().median(),rmse=np.sqrt(e.pow(2).mean())))
                for name,anchor in [("negative",pd.Series(0.,index=b.index)),("slower",b.previous)]:
                    ok=anchor.notna()
                    y=b.truth[ok]<anchor[ok];p=b[key][ok]<anchor[ok]
                    directions.append(dict(**info,label=name,n=len(y),cases=y.sum(),hits=(p&y).sum(),miss=((~p)&y).sum(),
                       false=(p&(~y)).sum(),correct=(p==y).sum(),balanced=.5*(p[y].mean()+(~p[~y]).mean()) if y.any() and not y.all() else np.nan))
                if key=="estimate":continue
                loss=e.pow(2)
                gain=loss-(b.estimate-b.truth).pow(2)
                def ratio(mask):
                    den=loss[mask].sum()
                    return gain[mask].sum()/den if den else np.nan
                best=gain.nlargest(2).index
                masks=dict(all=b.quarter.notna(),trim=~b.index.isin(best),clean=~b.quarter.dt.year.isin([2020,2021]),
                     regular=~b.quarter.astype(str).isin(["2025Q3","2025Q4"]))
                checks.append(dict(**info,n=len(b),top_1=b.at[best[0],"quarter"],top_2=b.at[best[1],"quarter"],
                              **{k:ratio(mask) for k,mask in masks.items()}))
                for condition,mask in masks.items():
                    error=(b.estimate-b.truth)[mask]
                    exclusions.append(dict(**info,subset=condition,n=len(error),mae=error.abs().mean(),against=e[mask].abs().mean(),
                            rmse=np.sqrt(error.pow(2).mean()),benchmark_rmse=np.sqrt(loss[mask].mean())))
            eligible=f.dropna(subset=["previous","current_previous"])
            original=eligible.truth<eligible.previous
            changed=eligible.truth<eligible.current_previous
            corrections.append(dict(stage=stage,delay=delay,sample=sample,n=len(eligible),slower_first=original.sum(),slower_current=changed.sum(),
                 label_flips=original.ne(changed).sum(),predict_flips=(eligible.estimate.lt(eligible.previous)!=eligible.estimate.lt(eligible.current_previous)).sum()))
    out(pd.DataFrame(metrics),"r1392/errors.csv")
    out(pd.DataFrame(directions),"r1393/directions.csv")
    out(pd.DataFrame(corrections),"r1394/edits.csv")
    out(pd.DataFrame(checks),"r1395/attribution.csv")
    out(pd.DataFrame(exclusions),"r1396/periods.csv")
    print("shared",len(match))
if __name__=="__main__":run()
