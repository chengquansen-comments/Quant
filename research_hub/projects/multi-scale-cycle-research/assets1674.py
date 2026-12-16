"""EA-NEWS-ASSETS 1.0. Compare labelled daily closes after European disclosure across market calendars."""
from markets1625 import day,clock,data,pd,np,out,Path,hashlib,cut,store
from news1667 import features
from fx1216 import rates
cache=Path(".local/ea1674")
keys=["source","asset","regime","schedule","h"]
def build():
    a=pd.read_csv("r1672/information.csv",parse_dates=["origin"]).query("delay==0").rename(columns={"origin":"day"})
    a["release"]=(a.day+day).dt.tz_localize("Europe/Luxembourg").dt.tz_convert("UTC")
    a["late"]=(a.day+2*day).dt.tz_localize("Europe/Luxembourg").dt.tz_convert("UTC")
    s=rates().EURUSD
    ii=s.index.searchsorted(a.day)-1
    assert (s.index[ii]<a.day).all()
    a["fx"]=s.to_numpy()[ii]-s.to_numpy()[ii-21]
    logs=data()
    rows=[];clocks=[];support=[]
    for asset,v,ts,hs in clock(logs):
        basket=asset in ["ALT","BTC_ALT"]
        seam=v.index.searchsorted(pd.Timestamp("2025-09-04"))
        p=v.to_numpy()*100
        gaps=np.r_[0,np.cumsum(~np.isfinite(p))]
        def valid(i,j):return 0<=i<=j<len(ts) and gaps[j+1]==gaps[i] and not (basket and i<seam<=j)
        def vol(i,j):return np.log(np.sqrt(np.mean(np.diff(p[i:j+1])**2)))
        for r in a.itertuples():
            i=ts.searchsorted(r.release,side="right")
            if i<=0 or i>=len(ts):continue
            b=ts.searchsorted(r.late,side="right")
            j=ts.searchsorted(r.release,side="left")-1
            common=dict(source=r.source,asset=asset,day=r.day,release=r.release)
            clocks.append(dict(**common,first=ts[i],next_close=ts[i+1] if i+1<len(ts) else pd.NaT,
                               next_day=ts[b] if b<len(ts) else pd.NaT,overlap=b==i+1))
            ok=valid(j-63,j)
            if ok:
                fields={k:getattr(r,k) for k in sum(features.values(),[])+["news","fx"]}
                for length in [5,21,63]:
                    fields["r"+str(length)]=p[j]-p[j-length]
                    fields["v"+str(length)]=vol(j-length,j)
            for schedule,idx in [("first",i),("close",i+1),("day",b)]:
                regime="all" if not basket else ("two" if idx<seam else "three")
                for h in hs:
                    end=idx+h
                    label=dict(**common,regime=regime,schedule=schedule,h=h)
                    if not ok:why="history"
                    elif end>=len(ts) or ts[end]+3*day>=cut:why="end"
                    elif basket and j<seam<=end:why="seam"
                    elif not valid(idx,end):why="gap"
                    else:
                        rows.append(dict(**label,**fields,control=ts[j],origin=ts[idx],end=ts[end],mature=ts[end]+3*day,
                                         change=p[end]-p[idx],risk=vol(idx,end) if h>=5 else np.nan))
                        why="ok"
                    support.append(dict(**label,status=why))
    x=pd.DataFrame(rows)
    assert (x.control<x.release).all() and (x.release<x.origin).all()
    assert not x.duplicated(keys+["origin"]).any()
    assert x[x.h>=5].risk.notna().all()
    store(pd.DataFrame(clocks),"r1673/timing.csv.gz")
    out(pd.DataFrame(support).groupby(keys+["status"]).size().reset_index(name="n"),"r1674/coverage.csv")
    store(x,cache/"labels.csv.gz")
    print(len(x),pd.DataFrame(clocks).groupby("asset").overlap.agg(["sum","size"]))
if __name__=="__main__":
    for n in [1673,1674]:Path("r"+str(n)).mkdir(exist_ok=True)
    build()
