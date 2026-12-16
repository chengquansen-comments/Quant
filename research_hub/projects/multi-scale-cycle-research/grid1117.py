"""MACRO-SPOT-RISK 1.0. Existing research observations only. No order signals."""
from intraday1111 import pd,np,out,assets
groups={"am":["US_CPI","JOBS","MBOS"],"pm":["FOMC","SLOOS"]}
spans=[6,12,72,288,2016]
def times():
    z=pd.read_csv("r1109/calendar.csv",parse_dates=["stamp"])
    events=z[z.event.isin(["FOMC","SLOOS","MBOS"])][["event","stamp"]].copy()
    labor=pd.read_csv("r156/releases.csv").query("verified").copy()
    labor["stamp"]=(pd.to_datetime(labor.day)+pd.Timedelta(hours=8,minutes=30)).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    labor["event"]=labor.name.map({"cpi":"US_CPI","jobs":"JOBS"})
    e=pd.concat([events,labor[events.columns]],ignore_index=True)
    calendars=[]
    for lab,hh,mm,end in [("am",8,30,"2026-02-19"),("pm",14,0,"2026-08-03")]:
        dates=pd.bdate_range("2017-08-17",end)
        stamps=(dates+pd.Timedelta(hours=hh,minutes=mm)).tz_localize("America/New_York").tz_convert("UTC")
        v=pd.DataFrame(dict(clock=lab,date=dates,stamp=stamps,dow=dates.dayofweek,summer=(stamps.hour==hh+4).astype(int)))
        for i in range(1,5):v["weekday"+str(i)]=(v.dow==i).astype(int)
        for name in groups[lab]:
            seen=e[e.event==name].stamp
            assert seen.is_unique and set(seen[seen.between(stamps[0],stamps[-1])])<=set(stamps)
            v[name]=v.stamp.isin(seen).astype(int)
        v["ordinary"]=v[groups[lab]].sum(axis=1)==0
        calendars.append(v)
    x=pd.concat(calendars,ignore_index=True).fillna(0)
    out(x.groupby(["clock","dow"]).agg(n=("stamp","size"),ordinary=("ordinary","sum"),
        **{k:(k,"sum") for a in groups.values() for k in a}).reset_index(),"r1116/support.csv")
    out(x,"r1116/dates.csv")
    return x
def run():
    prices=assets();cal=times()
    raw=[]
    for (asset,p) in prices.items():
        idx=p.index
        x=p.to_numpy()
        gaps=np.r_[0,np.cumsum(~np.isfinite(x))]
        sq=np.r_[0,np.cumsum(np.nan_to_num(np.diff(x))**2)]
        for clock,g in cal.groupby("clock"):
            loc=idx.get_indexer(g.stamp)
            assert (loc>=0).all()
            for delay in [0,1]:
                for h in spans:
                    start=loc+1+delay;end=start+h
                    assert end.max()<len(p)
                    use=(loc>=2016)&(gaps[end+1]==gaps[np.maximum(loc-2016,0)])&(sq[end]>sq[start])
                    i=loc[use];j=start[use];k=end[use]
                    v=g[use].copy()
                    v["asset"]=asset;v["mode"]="delay" if delay else "base";v["h"]=h;v["minutes"]=h*5
                    v["origin"]=idx[j];v["end"]=idx[k]
                    v["mature"]=(idx[k]-pd.Timedelta(microseconds=1)).normalize()+pd.Timedelta(days=3)
                    v["truth"]=.5*np.log((sq[k]-sq[j])/h)
                    for length in [12,288,2016]:
                        v["rv"+str(length)]=.5*np.log((sq[i]-sq[i-length])/length)
                    v["first"]=x[i+1]-x[i]
                    v["abs"]=v["first"].abs()
                    v["move"]=x[i]-x[i-288]
                    v=v[np.isfinite(v[["rv12","rv288","rv2016"]]).all(axis=1)].copy()
                    v["seasonal"]=np.nan
                    for day,t in v.groupby("dow"):
                        m=t.mature.to_numpy(dtype="datetime64[ns]")
                        o=t.origin.to_numpy(dtype="datetime64[ns]")
                        stop=np.searchsorted(m,o,side="left")
                        eligible=stop>=4
                        past=stop[eligible,None]-np.arange(1,5)
                        assert (m[past[:,0]]<o[eligible]).all()
                        v.loc[t.index[eligible],"seasonal"]=t.truth.to_numpy()[past].mean(axis=1)
                    raw.append(v)
    d=pd.concat(raw,ignore_index=True)
    old=pd.read_csv(".local/intraday1110.csv",parse_dates=["stamp"])
    old=old[old.h.isin(spans)]
    verify=d.merge(old,on=["asset","stamp","mode","h"],validate="one_to_one",suffixes=("","_prev"))
    assert abs(verify.truth-np.log(verify.rms)).max()<1e-6
    assert abs(verify["first"]-verify.first_prev).max()<1e-8
    out(d,".local/grid1117.csv")
    d["full"]=d.seasonal.notna()
    out(d.groupby(["asset","clock","mode","minutes"]).agg(n=("truth","size"),full=("full","sum"),
         first=("origin","min"),last=("origin","max")).reset_index(),"r1117/support.csv")
    print(len(d),len(verify),abs(verify.truth-np.log(verify.rms)).max())
if __name__=="__main__":run()
