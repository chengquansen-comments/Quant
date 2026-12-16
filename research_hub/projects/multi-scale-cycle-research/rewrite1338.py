"""CREDIT-REWRITE-ASSETS 1.0. Fix every price interval before measuring new vintage contents."""
from assets425 import pd,np,xc,data,out,Path
from reprice1293 import store
calendar=[1,7,30,90,180,365]
trading=[1,5,21,63,126,252]
universe=["HYG_LQD","IWM_SPY","SOXX_SPY","SPY","TLT","GLD","ETH_BTC"]
def run():
    locked=Path("r1331/calendar.csv")
    dates=pd.read_csv(locked if locked.exists() else ".local/week1331/dates.csv").query("series=='NFCICREDIT'")
    days=pd.DatetimeIndex(pd.to_datetime(dates.version))
    ny=xc.get_calendar("XNYS",start="2016-10-01",end="2026-11-01").schedule
    stocks=data()
    for name in ["HYG_LQD","IWM_SPY"]:
        a,b=name.split("_");stocks[name]=stocks[a]-stocks[b]
    rows=[];catalog=[]
    for k in universe:
        coin=k=="ETH_BTC"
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
            if slow<0:continue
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
    out(c,"r1337/clocks.csv")
    out(x.groupby(["asset","clock","delay","h","status"]).size().rename("n").reset_index(),"r1338/support.csv")
    store(x[x.status=="ok"],"r1338/paths.csv.gz")
    print(x.status.value_counts())
if __name__=="__main__":run()
