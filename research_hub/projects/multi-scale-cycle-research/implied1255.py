"""ACTIVITY-IMPLIED 1.0. Match published volatility with each economic report."""
from chi1243 import pd,np,Path,out,markets
from hashlib import sha256
from update import put
def run():
    z=pd.read_csv(".local/chi1243.csv")
    x=z[(z.asset=="Market")&z.h.gt(1)].copy()
    for k in ["origin","end","day","mature"]:x[k]=pd.to_datetime(x[k])
    f=Path(".local/VIX.csv")
    digest=sha256(f.read_bytes()).hexdigest()
    assert digest=="78d57dbee431ece410b33312b85854152107f072e2ccf743a3a12abe3112eb06"
    vix=pd.read_csv(f,index_col=0,parse_dates=True).CLOSE
    assert vix.index.is_unique and vix.index.is_monotonic_increasing and (vix>0).all()
    market=next(p for key,p in markets() if key=="Market")
    base=x[x.h==21].copy()
    dates=market.index
    origin=dates.get_indexer(base.origin)
    limit=base.origin+pd.Timedelta(days=30)
    end=dates.searchsorted(limit,side="right")-1
    assert (end>origin).all() and (limit<dates.max()).all()
    r=np.diff(market.to_numpy())
    base["sessions"]=end-origin
    base["end"]=dates[end]
    base["mature"]=limit+pd.Timedelta(days=94)
    base["rms"]=[np.sqrt(np.mean(r[i:j]**2)) for i,j in zip(origin,end)]
    base["h"]=30
    base=base[base.mature<pd.Timestamp("2026-12-16")]
    x["sessions"]=x.h
    a=pd.concat([x,base],ignore_index=True)
    assert not a.duplicated(["regime","mode","h","origin"]).any()
    before=vix.index.searchsorted(a.day,side="left")-1
    now=vix.index.searchsorted(a.day,side="right")-1
    for label,j in [("prior",before),("buffer",before-2),("close",now)]:
        a[label+"_at"]=vix.index[j]
        a[label]=np.log(vix.iloc[j].to_numpy()/np.sqrt(252))
        assert (a[label+"_at"]<=a.day).all()
    assert (a["prior_at"]<a.day).all() and (a.day<a.origin).all() and (a.rms>0).all()
    a["truth"]=np.log(a.rms);a["hold"]=np.log(a.v21)
    out(a,".local/vol1254.csv")
    out(a[a["mode"].eq("base")&a.regime.eq("fast")&a.h.eq(30)][["period","day","origin","end","sessions","mature","buffer_at","prior_at","close_at"]],
                       "r1254/clock.csv")
    put("r1254/inputs.json",dict(sha256=digest,url="https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv",
                first=str(vix.index.min().date()),last=str(vix.index.max().date())))
    out(a.groupby(["h","regime","mode"]).agg(n=("period","size"),min_sessions=("sessions","min"),
       max_sessions=("sessions","max"),first=("origin","min"),last=("origin","max")).reset_index(),"r1255/support.csv")
    print(len(a),base.sessions.value_counts())
if __name__=="__main__":run()
