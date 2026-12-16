"""GDP-NOW-ASSETS 1.0. Fix every price interval before measuring new vintage contents."""
from assets425 import pd,np,xc,data,out,Path
from reprice1293 import store
calendar=[1,7,30,90,180,365]
trading=[1,5,21,63,126,252]
universe=["SPY","IWM_SPY","SOXX_SPY","TLT","HYG","GLD","DBC","UUP","BTCUSDT","ETHUSDT","ETH_BTC"]
coins=universe[-3:]
def releases():
    x=pd.read_csv("r1390/calendar.csv",parse_dates=["day","quarter_end"])
    m=pd.read_csv("r1389/mapping.csv",parse_dates=["day"])
    a=x.merge(m[["day","quarter","status"]],on=["day","quarter"],validate="one_to_one").sort_values("day")
    g=a.groupby("quarter")
    a["prior"]=g.estimate.shift()
    a["prior_day"]=g.day.shift()
    a["prior_update"]=g.change.shift().fillna(0.)
    a["first_update"]=g.change.shift().isna().astype(int)
    a["paired"]=a.status.eq("rounding")&g.status.shift().eq("rounding")
    a["same"]=a[[k+"_same" for k in "IPMCB"]].any(axis=1)
    a["covered"]=a[[k+"_coverage" for k in "IPMCB"]].all(axis=1)
    a["isolated"]=a.covered&~a.same
    a["distance"]=(a.quarter_end-a.day).dt.days
    a["interval"]=(a.day-a.prior_day).dt.days
    b=a[a.eligible&a.change.notna()]
    assert len(b)==786 and (b.day>b.prior_day).all() and np.allclose(b.estimate-b.prior,b.change)
    fields=["day","quarter","prior_day","prior","estimate","change","prior_update","first_update","interval","distance","paired","covered","same","isolated"]
    out(b[fields],"r1398/releases.csv")
    return pd.DatetimeIndex(b.day)
def markets(days,clock_path,coverage_path,cache):
    ny=xc.get_calendar("XNYS",start="2016-10-01",end="2026-11-01").schedule
    stocks=data()
    for name in ["HYG_LQD","IWM_SPY"]:
        a,b=name.split("_");stocks[name]=stocks[a]-stocks[b]
    rows=[];catalog=[]
    for k in universe:
        coin=k in coins
        s=100*stocks[k];values=s.to_numpy()
        if coin:times=s.index.tz_localize("UTC")+pd.Timedelta(days=1)-pd.Timedelta(milliseconds=1)
        else:
            assert s.index.equals(ny.loc[:"2026-10-21"].index)
            times=pd.DatetimeIndex(ny.loc[s.index].close)
        readiness=times.normalize()+pd.Timedelta(days=3)
        gaps=np.r_[0,np.cumsum(~np.isfinite(values))]
        dif=np.diff(values)
        def valid(i,j):
            return i>=0 and i<j<len(values) and gaps[j+1]==gaps[i]
        def metrics(i,j):
            if not valid(i,j):return np.nan,np.nan
            vol=np.sqrt(np.mean(dif[i:j]**2))
            return values[j]-values[i],np.log(vol) if vol>0 else np.nan
        for day in days:
            prior=day.tz_localize("America/New_York").tz_convert("UTC")
            released=(day+pd.Timedelta(days=1)).tz_localize("America/New_York").tz_convert("UTC")
            i=times.searchsorted(released,side="right")
            if i==0 or i>=len(times):
                catalog.append(dict(asset=k,day=day,status="no_history" if i==0 else "source_end"));continue
            j=times.searchsorted(prior,side="left")-1
            assert times[i-1]<=released<times[i]
            slow=readiness.searchsorted(times[i],side="left")-1
            if slow<0:
                catalog.append(dict(asset=k,day=day,status="no_slow_history"));continue
            assert readiness[slow]<times[i] and times[slow]<times[i]
            event=metrics(j,i)[0]
            catalog.append(dict(asset=k,day=day,status="ok" if valid(j,i) else "gap",release_end=released,prior=times[j] if j>=0 else None,
                         visible=times[i],slow=times[slow],prior_ready=readiness[slow],reaction=event,closes=i-j))
            for clock,a in [("fast",i),("slow",slow)]:
                info=dict(asset=k,day=day,visible=times[i],clock=clock,control=times[a],reaction=event)
                for n in [2,5,21,63]:
                    info["r"+str(n)],info["v"+str(n)]=metrics(a-n,a)
                good=np.isfinite(sum(info["r"+str(n)]+info["v"+str(n)] for n in [2,5,21,63]))
                for delay in [0,1]:
                    origin=i+delay
                    if origin>=len(times):continue
                    for h in (calendar if coin else trading):
                        end=origin+h
                        target,risk=metrics(origin,end)
                        status="end" if end>=len(times) else "gap" if not np.isfinite(target) else "controls" if not good else "ok"
                        rows.append(dict(**info,delay=delay,h=h,status=status,origin=times[origin],
                          end=times[end] if end<len(times) else None,mature=readiness[end] if end<len(times) else None,
                          target=target,vol=risk))
    c=pd.DataFrame(catalog);x=pd.DataFrame(rows)
    c["retained"]=c.visible.notna()&~c.duplicated(["asset","visible"],keep="last")
    x=x.merge(c[["asset","day","retained"]],on=["asset","day"],validate="many_to_one")
    x.loc[~x.retained,"status"]="duplicate_origin"
    assert not x[x.status=="ok"].duplicated(["asset","clock","delay","h","origin"]).any()
    out(c,clock_path)
    out(x.groupby(["asset","clock","delay","h","status"]).size().rename("n").reset_index(),coverage_path)
    store(x[x.status=="ok"],cache)
    print(x.status.value_counts())
def run():
    markets(releases(),"r1399/clocks.csv","r1399/support.csv",".local/gdpAssets/paths.csv.gz")
if __name__=="__main__":run()
