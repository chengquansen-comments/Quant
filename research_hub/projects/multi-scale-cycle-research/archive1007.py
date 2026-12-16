"""CREDIT-ARCHIVE 1.0. Keep the date evidence and the value evidence independent."""
from long978 import pd,np,json,Path,sha256,out,utc,xc,main
def calendar():
    early=pd.read_csv("sloos1003.csv")
    later=pd.read_csv("sloos949.csv")
    later["quarter"]=pd.PeriodIndex(later.survey_month,freq="M").asfreq("Q").astype(str)
    later["precision"]="exact"
    later=later.rename(columns={"release_ny":"embargo_ny","source":"document"})
    d=pd.concat([early,later],ignore_index=True).sort_values("quarter").set_index("quarter")
    assert d.index.to_list()==list(pd.period_range("1997Q1","2026Q3",freq="Q").astype(str))
    d["reported"]=pd.to_datetime(d.embargo_ny,format="mixed")
    d["updated"]=pd.to_datetime(d.updated)
    d["delay_days"]=(d.updated-d.reported.dt.normalize()).dt.days
    d["known"]=d.reported
    only=d.precision=="date_only"
    d.loc[only,"known"]+=pd.Timedelta(days=1)
    assert d.known.isna().equals(d.precision.eq("update_only"))
    d["ready"]=d.known.dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    assert (d.reported.dropna().dt.to_period("Q").astype(str)==d.reported.dropna().index).all()
    out(d.reset_index(),"r1003/calendar.csv")
    return d
def values(d):
    archive=pd.read_csv("sloosvalues1003.csv").set_index("quarter")
    assert archive.index.is_unique
    registry=json.loads(Path("r411/inputs.json").read_text())
    versions=pd.read_csv("r188/vintages.csv")
    for k,v in [("DRTSCILM","supply"),("DRSDCILM","demand")]:
        file=Path(f".local/{k}411.csv")
        assert sha256(file.read_bytes()).hexdigest()==registry[file.name]["sha256"]
        today=pd.read_csv(file,index_col=0,parse_dates=True).iloc[:,0]
        today.index=today.index.to_period("Q").astype(str)
        d[v+"_latest"]=today
        d[v]=archive[v]
        d[v+"_gap"]=(d[v]-d[v+"_latest"]).round(8)
        d[v+"_qend"]=np.nan
        for t in versions[(versions.series==k)&(versions.status=="OK")].itertuples():
            if t.quarter not in d.index:continue
            p=Path(f".local/survey188/{t.quarter}-{k}.csv")
            assert sha256(p.read_bytes()).hexdigest()==t.sha256
            a=pd.read_csv(p,index_col=0,parse_dates=True).iloc[:,0].dropna()
            if str(a.index[-1].to_period("Q"))==t.quarter:d.loc[t.quarter,v+"_qend"]=a.iloc[-1]
        for t in archive.index:
            assert -100<=d.loc[t,v]<=100
    d["source"]=archive.source
    d["usable"]=d.ready.notna()&d.supply.notna()&d.demand.notna()
    d["overlap"]=d.supply_qend.notna()&d.demand_qend.notna()
    d["different"]=(d.supply_gap.abs()>1e-7)|(d.demand_gap.abs()>1e-7)
    out(d.reset_index()[["quarter","source","supply","demand","supply_qend","demand_qend","supply_latest","demand_latest",
                "supply_gap","demand_gap","usable","overlap","different"]],"r1004/vintages.csv")
    print(d.groupby(["precision","usable","overlap","different"]).size())
    return d
def coincide(d):
    schedules=pd.read_csv("r289/clock.csv").query("Unscheduled==0").date_time.map(utc)
    dates=pd.DatetimeIndex(schedules)
    ny=xc.get_calendar("XNYS",start="1997-01-01",end="2028-06-01").schedule
    times=pd.DatetimeIndex(ny.close)
    rows=[];events=[]
    releases=pd.DatetimeIndex(d.ready.dropna())
    for q,v in d.dropna(subset=["ready"]).iterrows():
        r=v.ready
        assert r<dates[-1]
        i=dates.searchsorted(r)
        prior=dates[i-1];nxt=dates[i]
        j=times.searchsorted(r,side="right")
        assert prior<r<nxt and times[j-1]<=r<times[j]
        info=dict(quarter=q,ready=r,origin=times[j],exact=v.precision=="exact",usable=v.usable)
        events.append(dict(**info,prior=prior,next=nxt,days_since=(r-prior).total_seconds()/86400,days_until=(nxt-r).total_seconds()/86400))
        for h in main:
            end=times[j+h]
            meetings=int(((dates>times[j])&(dates<=end)).sum()) if end<=dates[-1] else None
            future=pd.period_range(pd.Period(q)+1,pd.Period(end.tz_convert("America/New_York").strftime("%Y-%m"),freq="M").asfreq("Q"),freq="Q")
            complete=end<=releases[-1] and all(str(t) in d.index and pd.notna(d.at[str(t),"ready"]) for t in future)
            other=int(((releases>times[j])&(releases<=end)).sum()) if complete else None
            rows.append(dict(**info,h=h,end=end,meetings=meetings,surveys=other))
    out(pd.DataFrame(events),"r1005/calendar.csv")
    x=pd.DataFrame(rows)
    out(x,"r1006/windows.csv")
    stats=[]
    for h,g in x[x.usable&x.exact].groupby("h"):
        for s in ["meetings","surveys"]:
            z=g[s].dropna()
            stats.append(dict(h=h,source=s,n=len(z),missing=len(g)-len(z),any_count=z.gt(0).sum(),median=z.median(),max=z.max()))
    out(pd.DataFrame(stats),"r1007/support.csv")
if __name__=="__main__":coincide(values(calendar()))
