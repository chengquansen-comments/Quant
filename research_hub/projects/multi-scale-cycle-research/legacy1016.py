"""CREDIT-LEGACY-TRAIN 1.0. Older archive clocks have training weight only."""
from long978 import pd,np,prices,main,out,utc
def records():
    a=pd.read_csv("legacy1015.csv").set_index("quarter")
    b=pd.read_csv("r1003/calendar.csv",index_col="quarter",parse_dates=["updated"])
    c=pd.read_csv("r1004/vintages.csv",index_col="quarter")
    assert a.index.tolist()==pd.period_range("2000Q2","2003Q4",freq="Q").astype(str).tolist()
    x=a.join(b[["updated","page"]]).join(c[["supply_latest","demand_latest"]])
    x["gap_s"]=(x.supply-x.supply_latest).round(6)
    x["gap_d"]=(x.demand-x.demand_latest).round(6)
    x["prior_s"]=x.supply.shift();x["prior_d"]=x.demand.shift()
    x["quarter_end"]=pd.PeriodIndex(x.index,freq="Q").to_timestamp(how="end").normalize()
    assert (x.updated.dt.to_period("Q").astype(str)==x.index).all()
    x["page_day"]=x.updated
    x["deferred"]=x[["quarter_end","updated"]].max(axis=1)+pd.Timedelta(days=31)
    out(x.reset_index(),"r1015/quarters.csv")
    return x.iloc[1:]
def panel():
    a=records()
    prev=pd.read_csv("r976/clock.csv",parse_dates=["ready"]).query("event=='FOMC'").set_index("ready")
    changes=pd.read_csv("r690/actions.csv",parse_dates=["date"]).set_index("date").delta
    rows=[]
    for x,times,bond in prices():
        days=x.index
        for asset in (["DGS2","DGS10"] if bond else ["Market","Banks","Banks_rel","Chips_rel"]):
            f=x[asset].to_numpy()
            r=np.diff(f)
            def rms(u,v):return np.sqrt(np.mean(r[u:v]**2))
            for clock in ["page_day","deferred"]:
                assert a[clock].is_monotonic_increasing and a[clock].is_unique
                for e in a.itertuples():
                    date=getattr(e,clock)
                    ready=utc(date+pd.Timedelta(days=1))
                    i=days.searchsorted(date,side="right")
                    assert times[i]>ready and times[i-1]<ready
                    policy=prev.loc[prev.index<ready].v1.iloc[-1]
                    for regime,lag in [("slow",93),("fast",1)]:
                        k=days.searchsorted(date-pd.Timedelta(days=lag),side="right")-1
                        assert times[k]<ready and k>=252
                        state=dict(clock=clock,event="SLOOS",period=e.Index,asset=asset,regime=regime,ready=ready,control=times[k],
                               prior_s=e.prior_s,prior_d=e.prior_d,supply=e.supply,demand=e.demand,policy=policy)
                        for span in [93,365]:
                            state[f"pol{span}"]=100*changes[(changes.index<=date)&(changes.index>date-pd.Timedelta(days=span))].sum()
                        for length in [21,63,252]:
                            state[f"ret{length}"]=f[k]-f[k-length]
                            state[f"risk{length}"]=np.log(rms(k-length,k))
                        for mode,j in [("base",i),("delay",i+1)]:
                            for h in main:
                                stop=j+h
                                due=times[stop].normalize()+pd.Timedelta(days=94)
                                rows.append(dict(**state,mode=mode,h=h,origin=times[j],end=times[stop],mature=due,
                                         y=round(f[stop]-f[j],10),rms=rms(j,stop)))
    d=pd.DataFrame(rows)
    assert (d[d.h>=5].rms>0).all()
    out(d,".local/legacy1016.csv")
    out(d.groupby(["clock","asset","period"]).agg(ready=("ready","min"),first=("origin","min"),last=("mature","max")).reset_index(),"r1016/timing.csv")
    print(len(d))
if __name__=="__main__":panel()
