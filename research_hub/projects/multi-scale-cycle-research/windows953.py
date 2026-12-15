"""Post-publication close paths, not executable trades. Venue calendars and staleness are explicit."""
from turn422 import pd,np,out
from weekly541 import assets
from assets425 import data
import exchange_calendars as xc
main=[1,5,21,63,126,252]
alt=[7,30,90,180,365]
cut=pd.Timestamp("2026-12-16",tz="Asia/Shanghai").tz_convert("UTC")
def run():
    events=pd.read_csv("r949/events.csv",parse_dates=["first","ready"]).query("chosen").copy()
    ny=xc.get_calendar("XNYS",start="2016-09-01",end="2028-06-01").schedule
    usd=ny.index.tz_localize(None)
    days=pd.date_range("2016-09-01","2028-06-01")
    x=data()
    old,_=assets()
    catalogs=[("ETF",{k:x[k] for k in ["SPY","QQQ","SOXX","SOXX_SPY","TLT","IEF","HYG","GLD","DBC","UUP"]},usd,pd.DatetimeIndex(ny.close)),
          ("spot",{"BTC_spot":x["BTCUSDT"],"ETH_spot":x["ETHUSDT"],"ETH_BTC_spot":x["ETH_BTC"]},
           days,days.tz_localize("UTC")+pd.Timedelta(days=1)-pd.Timedelta(milliseconds=1)),
          ("utc20",old,days,days.tz_localize("UTC")+pd.Timedelta(hours=20))]
    rows=[];starts=[]
    for city,group,ix,times in catalogs:
        horizons=main if city=="ETF" else sorted(main+alt)
        time=times.asi8
        assert times.is_monotonic_increasing and times.is_unique
        for k,value in group.items():
            series=100*value.reindex(ix)
            v=series.to_numpy()
            seam=ix.searchsorted(pd.Timestamp("2025-09-04"))
            basket=k in ["ALT","BTC_ALT"]
            first=ix.get_loc(series.first_valid_index());last=ix.get_loc(series.last_valid_index())
            missing=np.r_[0,np.cumsum(~np.isfinite(v))]
            d=np.diff(v);square=np.r_[0,np.cumsum(np.nan_to_num(d,nan=0.)**2)]
            def valid(i,j):
                return first<=i<j<=last and not (basket and i<seam<=j) and missing[j+1]==missing[i]
            def change(i,j):return v[j]-v[i] if valid(i,j) else None
            def rms(i,j):return float(np.sqrt(max(0,square[j]-square[i])/(j-i))) if valid(i,j) else None
            for e in events.itertuples():
                left=times.searchsorted(e.first,side="right")
                ready=times.searchsorted(e.ready,side="right")
                assert times[left-1]<=e.first<times[left] and times[ready-1]<=e.ready<times[ready]
                event_return=None if e.timing=="date_end" else change(left-1,left)
                origin_time=times[ready]
                reg="all" if not basket else "two" if ready<seam else "three"
                common=dict(event=e.event,period=e.period,asset=k,venue=city,regime=reg,side=e.side)
                starts.append(dict(**common,announce=e.first,usable=e.ready,first_close=times[left],origin=origin_time,
                                   wait_closes=ready-left,event_return=event_return,entry_available=np.isfinite(v[ready])))
                # Announced: path only. Base: first usable close. Delay: one further close.
                for mode,i in [("release",left),("base",ready),("delay",ready+1)]:
                    anchor=left if mode=="release" else ready
                    if basket:common["regime"]="two" if i<seam else "three"
                    lag=anchor-1
                    state=dict(**common,mode=mode,origin=times[i],v1=e.v1,v2=e.v2,
                       prior5=change(lag-5,lag),prior21=change(lag-21,lag),prior63=change(lag-63,lag),
                       risk5=rms(lag-5,lag),risk21=rms(lag-21,lag),reaction=change(anchor-1,anchor))
                    if basket and lag<seam<=i:state["reaction"]=None
                    for h in horizons:
                        j=i+h
                        why="ok"
                        if i<first:why="not_started"
                        elif j>last:why="incomplete"
                        elif basket and i<seam<=j:why="seam"
                        elif not valid(i,j):why="gap"
                        mature=times[j].normalize()+pd.Timedelta(days=3)
                        if mature>=cut and why=="ok":why="immature"
                        assert times[j]>times[i]
                        rows.append(dict(**state,h=h,status=why,end=times[j],mature=mature,
                                y=change(i,j) if why=="ok" else None,rms=rms(i,j) if why=="ok" else None))
    s=pd.DataFrame(starts)
    out(s,"r951/starting.csv")
    f=pd.DataFrame(rows)
    out(f,".local/windows953.csv")
    keys=["event","asset","regime","mode","h"]
    z=f[f.status=="ok"].copy()
    assert z.y.notna().all() and z.rms.notna().all() and not z.duplicated(keys+["period"]).any()
    out(f.groupby(keys+["status"]).size().rename("n").reset_index(),"r951/coverage.csv")
    def groups(z):
        return z.groupby(keys+["side"]).agg(n=("y","size"),years=("origin",lambda r:r.dt.year.nunique()),
          average=("y","mean"),median=("y","median"),up=("y",lambda v:(v>0).sum()),
          trimmed=("y",lambda v:v.drop(v.nlargest(2).index).mean()),risk=("rms","mean")).reset_index()
    out(groups(z[z["mode"].isin(["base","release"])]),"r952/direction.csv")
    out(s.dropna(subset=["event_return"]).groupby(["event","asset","regime","side"]).agg(n=("event_return","size"),
           avg=("event_return","mean"),med=("event_return","median"),up=("event_return",lambda v:v.gt(0).sum())).reset_index(),"r952/event.csv")
    a=z[z.h.isin(main)&z["mode"].eq("base")].sort_values(["event","asset","regime","period","h"]).copy()
    by=a.groupby(["event","asset","regime","period"])
    a["increment"]=a.y-by.y.shift(fill_value=0)
    a["previous"]=by.h.shift(fill_value=0)
    assert all(zip_pair in list(zip([0]+main[:-1],main)) for zip_pair in zip(a.previous,a.h))
    out(a.groupby(["event","asset","regime","side","previous","h"]).agg(n=("increment","size"),
          avg=("increment","mean"),med=("increment","median"),up=("increment",lambda v:(v>0).sum())).reset_index(),"r953/marginal.csv")
    out(a[["event","period","asset","regime","origin","h","end","mature","side","y","rms","increment"]],
           "r953/windows.csv")
    print(len(f),len(z),len(a))
if __name__=="__main__":run()
