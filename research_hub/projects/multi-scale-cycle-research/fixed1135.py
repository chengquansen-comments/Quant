"""FIXED-END 1.0. Frozen and refreshed forecasts have the same remaining target."""
from panel1129 import rates,axes,pd,np,out,last
from cross1130 import sources
from functools import lru_cache
targets=["Market","Banks_rel","Chips_rel","DGS10","DGS2","SOXX_SPY","TLT","GLD","BTCUSDT","ETHUSDT"]
def clock():
    grid=pd.read_csv("r1128/panel.csv",index_col="date",parse_dates=["date"]+["asof"+k for k in axes])
    missing=pd.read_csv("r1128/omitted.csv",parse_dates=["date"]).date
    states=pd.read_csv("r1073/states.csv",parse_dates=["day"]).query("credit==2")
    limits=pd.DatetimeIndex(pd.concat([states.loc[~states.valid,"day"],missing]).sort_values())
    cal=grid.index
    vc={k:grid["new"+k].to_numpy() for k in axes+["Demand"]}
    stamp={k:grid["asof"+k].where(grid["flag"+k]==0,grid.index.to_series()).to_list() for k in axes}
    counts={k:grid["flag"+k].cumsum().to_numpy() for k in axes}
    @lru_cache(None)
    def snapshot(t,d):
        if d>last:return "data_end",{}
        if limits.searchsorted(d,side="right")>limits.searchsorted(t,side="right"):return "publication_gap",{}
        i=cal.get_loc(t);j=cal.searchsorted(d,side="right")-1
        assert 0<=i<=j
        if any((d-stamp[k][j]).days>rates[k] for k in axes):return "stale",{}
        extras={"news"+k:int(counts[k][j]>counts[k][i]) for k in axes}
        extras.update({"revision"+k:round(vc[k][j]-vc[k][i],10) for k in axes+["Demand"]})
        extras["count"]=j-i
        return "ok",extras
    return snapshot
def run():
    snap=clock()
    p=pd.read_csv(".local/cross1130.csv",parse_dates=["date"])
    p=p[p.asset.isin(targets)&(p["mode"]=="base")]
    for lab in ["origin","end","mature"]:p[lab]=pd.to_datetime(p[lab],format="mixed",utc=True)
    observations=[]
    for venue,ts,times,lag,_ in sources():
        review=[7,30,90] if venue=="spot" else [5,21,63]
        endpoints=[30,90,180] if venue=="spot" else [21,63,126]
        local=times.tz_convert("America/New_York").tz_localize(None).normalize()-pd.Timedelta(days=1)
        cutoff=times.normalize()-pd.Timedelta(days=lag)
        visible=times.searchsorted(cutoff,side="left")-1
        for k in ts:
            if k not in targets:continue
            x=ts[k].to_numpy()
            for r in p[(p.asset==k)&p.h.isin(endpoints)].itertuples():
                i=times.get_loc(r.origin)
                stop=i+r.h
                assert times[stop]==r.end and abs(x[stop]-x[i]-r.y)<1e-8
                for wait in review:
                    if wait>=r.h:continue
                    for delay in [0,1]:
                        j=i+wait+delay
                        status,info=snap(r.date,local[j])
                        assert i<j<stop and r.date<=local[j]
                        v=j if r.clock=="fast" else visible[j]
                        ret=vol=0.
                        if v>i:
                            ret=x[v]-x[i]
                            vol=np.sqrt(np.mean(np.diff(x[i:v+1])**2))
                        observations.append(dict(asset=k,date=r.date,clock=r.clock,h=r.h,wait=wait,delay=delay,
                           origin=r.origin,review=times[j],end=r.end,mature=r.mature,through=local[j],status=status,
                           y=x[stop]-x[j],elapsed=x[j]-x[i],realized=ret,vol=vol,available=int(v>i),**info))
    a=pd.DataFrame(observations)
    assert np.isfinite(a.y).all() and (a.review<a.end).all()
    out(a,".local/fixed1135.csv")
    out(a.groupby(["asset","clock","h","wait","delay","status"]).size().rename("n").reset_index(),"r1135/status.csv")
    print(len(a),a.status.value_counts())
if __name__=="__main__":run()
