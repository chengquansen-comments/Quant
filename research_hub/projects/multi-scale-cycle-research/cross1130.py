"""All exposures begin strictly after the publication date. No execution model."""
from long978 import prices,pd,np,out,main
from assets425 import data,xc
def sources():
    stock,rates=prices()
    vals,times,_=stock
    yield "industry",vals[["Market","Banks_rel","Chips_rel"]],times,93,main
    for k in ["DGS2","DGS10"]:
        v=pd.read_csv(f".local/{k}186.csv",index_col=0,parse_dates=True).loc["1992":"2026-10"].dropna()*-100
        times=(v.index+pd.Timedelta(hours=23)).tz_localize("America/New_York").tz_convert("UTC")
        yield "rates",v,times,93,main
    x=data()
    a=pd.DataFrame({k:100*x[k] for k in ["SPY","SOXX_SPY","TLT","HYG","GLD","UUP"]})
    b=pd.DataFrame({k:100*x[k] for k in ["BTCUSDT","ETHUSDT","ETH_BTC"]})
    ny=xc.get_calendar("XNYS",start="2016-09-01",end="2026-11-01").schedule
    yield "etf",a,pd.DatetimeIndex(ny.loc[a.index].close),2,main
    yield "spot",b,b.index.tz_localize("UTC")+pd.Timedelta(days=1)-pd.Timedelta(milliseconds=1),2,[1,7,30,90,180,365]
def run():
    events=pd.read_csv("r1128/panel.csv",parse_dates=["date"])
    sequence=pd.read_csv("r1128/dates.csv",parse_dates=["date"])
    end_date=pd.Timestamp("2026-12-15",tz="UTC")
    boundary=(events.date+pd.Timedelta(days=1)).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    next_seen=pd.DatetimeIndex((sequence.date+pd.Timedelta(days=1)).dt.tz_localize("America/New_York")).tz_convert("UTC")
    data=[];issues=[];dup=[]
    for venue,ts,times,delay,window in sources():
        assert ts.index.is_unique and len(ts)==len(times)
        idx=times.searchsorted(boundary,side="right")
        # At the same outcome origin only retain the most recent information date.
        repeat=np.r_[idx[:-1]==idx[1:],False]&(idx>0)&(idx<len(ts))
        for k in ts:
            p=ts[k].to_numpy()
            missing=np.r_[0,np.cumsum(~np.isfinite(p))]
            r=np.diff(p)
            def has(i,j):return 0<=i<j<len(p) and missing[i]==missing[j+1]
            for n,q in enumerate(events.date):
                i=idx[n]
                if repeat[n]:
                    dup.append(dict(asset=k,date=q,origin=times[i],retained=events.date.iloc[n+1]))
                    continue
                if not 0<i<len(ts):continue
                assert times[i-1]<=boundary.iloc[n]<times[i]
                for clock,lag in [("fast",0),("slow",delay)]:
                    # Exclude every quote timestamped on the release's New York date.
                    cap=(q-pd.Timedelta(days=lag)).tz_localize("America/New_York").tz_convert("UTC")
                    j=times.searchsorted(cap,side="left")-1
                    item=dict(asset=k,venue=venue,date=q,clock=clock,ready=boundary.iloc[n])
                    if not has(j-252,j):
                        issues.append(dict(**item,reason="past"));continue
                    assert times[j]<cap
                    vals={}
                    for h in [21,63,252]:
                        vals["r"+str(h)]=p[j]-p[j-h]
                        vals["v"+str(h)]=np.sqrt(np.mean(r[j-h:j]**2))
                    if min(vals["v"+str(h)] for h in [21,63,252])<=0:
                        issues.append(dict(**item,reason="flat_history"));continue
                    for mode,start in [("base",i),("delay",i+1)]:
                        for h in window:
                            stop=start+h
                            meta=dict(**item,mode=mode,h=h)
                            if not has(start,stop):
                                issues.append(dict(**meta,reason="endpoint_or_gap"));continue
                            due=times[stop].normalize()+pd.Timedelta(days=delay+1)
                            if due>=end_date:
                                issues.append(dict(**meta,reason="immature"));continue
                            overlap=np.nan
                            if times[stop]<=next_seen[-1]:
                                overlap=next_seen.searchsorted(times[stop],side="right")-next_seen.searchsorted(times[start],side="right")
                            data.append(dict(**meta,origin=times[start],end=times[stop],mature=due,control=times[j],
                                  y=round(p[stop]-p[start],10),risk=np.sqrt(np.mean(r[start:stop]**2)),more=overlap,**vals))
    f=pd.DataFrame(data)
    assert not f.duplicated(["asset","clock","mode","h","origin"]).any()
    assert (f.mature>f.end).all() and (f.origin>f.ready).all()
    out(f,".local/cross1130.csv")
    out(pd.DataFrame(issues).groupby(["asset","clock","reason"]).size().rename("n").reset_index(),"r1130/failures.csv")
    out(pd.DataFrame(dup,columns=["asset","date","origin","retained"]),"r1130/duplicate.csv")
    out(f.groupby(["asset","clock","mode","h"]).agg(n=("y","size"),first=("date","min"),last=("date","max"),
         flat=("risk",lambda v:(v==0).sum())).reset_index(),"r1130/coverage.csv")
    print(len(f),len(dup),f[(f.h>=5)&(f.risk==0)].groupby(["asset","h"]).size())
if __name__=="__main__":run()
