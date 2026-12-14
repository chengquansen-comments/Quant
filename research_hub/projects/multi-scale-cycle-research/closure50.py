from policy35 import results,prices,write,Path,np,pd,C,HAR,ridge
from stress31 import sample
def calendar():
    s=pd.read_csv("r49/dates.csv",parse_dates=["day","published"])
    assert (s.published.dt.year<s.day.dt.year).all()
    assert s.day.is_unique and s.day.dt.dayofweek.lt(5).all()
    us=prices["SOXX"].index
    work=pd.bdate_range("2018-01-01",us[-1])
    closed=work.difference(us)
    planned=pd.DatetimeIndex(s.day)
    assert planned.intersection(us).empty
    unplanned=closed.difference(planned)
    print(len(s),len(closed),unplanned,(s.day-s.published).dt.days.min())
    write(pd.DataFrame({"missing_session_outside_plan":unplanned}),"r49/other.csv")
    return planned
def forecast(k,dates):
    f=sample(k)
    f=f[f.end>="2018-01-01"].copy()
    f["scheduled"]=f.end.isin(dates).astype(float)
    days=["d_"+str(j) for j in range(7)]
    parts=[]
    for q,g in f[f.end<"2024"].groupby(lambda t:t.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["end","y","scheduled"]].copy()
        for name,cols in [("C",C),("HAR",HAR)]:
            z[name]=ridge(tr,g,cols+days)
            z[name+"plus"]=ridge(tr,g,cols+days+["scheduled"])
        parts.append(z)
    return pd.concat(parts)
if __name__=="__main__":
    dates=calendar()
    rows=[]
    matched=[]
    support=[]
    for k in ["BTCUSDT","ETHUSDT"]:
        z=forecast(k,dates)
        z.to_csv(f".local/r50-{k}.csv",lineterminator="\n")
        for y,g in z.groupby(z.end.dt.year):
            support.append(dict(asset=k,year=y,n=len(g),scheduled=int(g.scheduled.sum())))
        r=results(k,z)
        r["closures"]=r.pop("meetings")
        rows.append(r)
        for col in ("C","HAR"):
            v=z.set_index("end")
            e=v.y-v[col]
            delta=pd.Timedelta(days=7)
            t=e.index.intersection(dates)
            neighbors=pd.concat([e.reindex(t-delta).set_axis(t),e.reindex(t+delta).set_axis(t)],axis=1)
            d=(e.loc[t]-neighbors.mean(axis=1,skipna=False)).dropna()
            improve=(v.y-v[col]).pow(2)-(v.y-v[col+"plus"]).pow(2)
            matched.append(dict(asset=k,model=col,n=len(d),negative=(d<0).sum(),median=d.median(),
                mean=d.mean(),days_won=(improve.loc[t]>0).sum(),dates=len(t)))
    Path("r50").mkdir(exist_ok=True)
    write(pd.DataFrame(support),"r49/support.csv")
    write(pd.DataFrame(matched),"r50/paired.csv")
    out=pd.DataFrame(rows)
    write(out,"r50/scores.csv")
    print(out[["asset","n","closures","C_skill","C_on","C_off","C_min_year","C_omit2","HAR_skill","outcome"]].to_string(index=False))
    print(pd.DataFrame(matched).to_string(index=False))
