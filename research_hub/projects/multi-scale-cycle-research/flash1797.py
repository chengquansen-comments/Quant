"""EA-FLASH-INNOVATION 1.0. Compare local-model forecast errors at different horizons after public announcements."""
from markets1625 import pd,np,Path,clock,data,cut,day,store,hashlib,out
from production1787 import consumer
cache=Path(".local/flash1797")
keys=["asset","regime","h","delay","version"]
def dates():
    a=pd.read_csv("r1724/history.csv.gz").query("cut==25 & wait==0").rename(columns={"target":"month","latest":"anchor"})
    b=pd.read_csv("r1790/forecasts.csv.gz").query("h==0 & delay==0 & energy==0").rename(columns={"main":"anchor"})
    c=consumer()
    v=c[c.release=="FIN"].set_index("period")
    y=c[c.release=="FLS"].set_index("period")
    rows=[]
    for label,z in [("late",a),("early",b)]:
        for r in z.itertuples():
            prev=v.loc[str(pd.Period(r.month,freq="M")-1)]
            actual=y.loc[r.month]
            t=pd.Timestamp(r.mature)
            assert actual.day==t and max(pd.Timestamp(r.origin),prev.day)<t and pd.Timestamp(r.last)<pd.Timestamp(r.origin)
            if r.month in ("2026-01","2026-02","2026-03"):continue
            predicted=r.anchor+r.Sx
            assert abs(r.anchor+r.truth-actual.value)<1.e-8
            rows.append(dict(version=label,month=r.month,estimate=pd.Timestamp(r.origin),day=t,previous=prev.value,
                       original=predicted,current=actual.value,known=prev.day,days=(t-pd.Timestamp(r.origin)).days,
                       expected=predicted-prev.value,error=actual.value-predicted,raw=actual.value-prev.value))
    d=pd.DataFrame(rows)
    d=d[d.groupby("month").day.transform("size").eq(2)].copy()
    assert d.groupby("month").day.nunique().eq(1).all()
    d["ready"]=(d.day+day).dt.tz_localize("Europe/Luxembourg").dt.tz_convert("UTC")
    assert np.allclose(d.expected+d.error,d.raw)
    out(d,"r1795/signals.csv")
    return d
def windows(a):
    rows=[];statuses=[];arrival=[]
    for asset,s,ts,horizons in clock(data()):
        p=100*s.to_numpy()
        missing=np.r_[0,np.cumsum(~np.isfinite(p))]
        basket=asset in ("ALT","BTC_ALT")
        seam=s.index.searchsorted(pd.Timestamp("2025-09-04"))
        def valid(i,j):return 0<=i<=j<len(p) and missing[i]==missing[j+1] and not (basket and i<seam<=j)
        def vol(i,j):return np.log(np.sqrt(np.mean(np.diff(p[i:j+1])**2)))
        for r in a.to_dict("records"):
            i=ts.searchsorted(r["ready"],side="right")
            if i==0 or i>=len(ts):continue
            j=s.index.searchsorted(r["day"],side="left")-1
            if j<0:continue
            assert ts[j]<r["ready"]<ts[i] and s.index[j]<r["day"]<=s.index[i]
            ok=valid(j-63,i)
            meta=dict(r,asset=asset,prior_date=ts[j],first=ts[i])
            if ok:
                meta["arrival"]=p[i]-p[j]
                for h in [5,21,63]:
                    meta["r"+str(h)]=p[j]-p[j-h]
                    meta["v"+str(h)]=vol(j-h,j)
                arrival.append(meta)
            for delay in [0,1]:
                m=i+delay;regime=("two" if m<seam else "three") if basket else "all"
                for h in horizons:
                    end=m+h
                    if not ok:status="history"
                    elif end>=len(ts) or ts[end]+3*day>=cut:status="incomplete"
                    elif basket and j<seam<=end:status="seam"
                    elif not valid(m,end):status="missing"
                    else:
                        status="ok"
                        rows.append(dict(meta,h=h,regime=regime,delay=delay,origin=ts[m],end=ts[end],mature=ts[end]+3*day,
                              change=p[end]-p[m],risk=vol(m,end) if h>=5 else np.nan))
                    statuses.append(dict(version=r["version"],asset=asset,h=h,delay=delay,regime=regime,status=status))
    d=pd.DataFrame(rows)
    assert d[d.h>=5].risk.notna().all()
    store(pd.DataFrame(arrival),"r1796/arrival.csv.gz")
    out(pd.DataFrame(statuses).groupby(keys+["status"]).size().reset_index(name="n"),"r1797/coverage.csv")
    store(d,cache/"labels.csv.gz")
    print(len(d),len(arrival),a.month.nunique())
if __name__=="__main__":
    for n in [1795,1796,1797]:Path("r"+str(n)).mkdir(exist_ok=True)
    windows(dates())
