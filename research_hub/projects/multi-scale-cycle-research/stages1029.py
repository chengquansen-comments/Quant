"""TURN-REACTION 1.0. Never select initial warnings using the next vintage."""
from quantity743 import all_clocks,pd,np,bands,out
from assets425 import data
from long978 import prices,main,utc,xc
def states():
    panels=all_clocks()
    rows=[]
    for width in bands:
        z=panels["HH",2,width].copy()
        seen=z.prior.ne(0)&z.valid
        z["stage"]=np.select([~seen,z.turn,z.sign*z.prior<0],["init","confirm","watch"],default="other")
        z["side"]=-z.prior
        following=z.groupby("k").stage.shift(-1)
        prev=z.groupby("k").stage.shift()
        watch=z.stage=="watch"
        z["outcome"]=np.select([~watch,following.isna()|following.eq("init"),following.eq("confirm")],
                             ["na","pending","confirm"],default="no")
        assert prev[z.turn].eq("watch").all()
        assert (z.turn==z.stage.eq("confirm")).all()
        assert z[z.turn].side.eq(z[z.turn].phase).all()
        rows.append(z)
    f=pd.concat(rows,ignore_index=True)
    out(f,"r1027/phases.csv")
    out(f.groupby(["band","k","stage","side","outcome"]).size().rename("count").reset_index(),"r1027/support.csv")
    return f
def outcomes():
    state=states()
    raw=prices()
    x=data()
    calendar=xc.get_calendar("XNYS",start="2016-09-01",end="2026-10-21").schedule
    us=pd.DataFrame({k:100*x[k] for k in ["SPY","SOXX","SOXX_SPY","TLT","HYG","GLD","DBC","UUP"]}).reindex(calendar.index)
    coins=pd.DataFrame({k:100*x[k] for k in ["BTCUSDT","ETHUSDT","ETH_BTC"]})
    utc_midnight=coins.index.tz_localize("UTC")+pd.Timedelta(days=1)-pd.Timedelta(milliseconds=1)
    specs=[("industry",raw[0][0][["Market","Banks","Banks_rel","Chips_rel"]],raw[0][1],main,94),
        ("rates",raw[1][0],raw[1][1],main,94),
        ("etf",us,pd.DatetimeIndex(calendar.close),main,3),
        ("spot",coins,pd.DatetimeIndex(utc_midnight),[1,7,30,90,180,365],3)]
    rows=[];check=[]
    for venue,v,times,horizons,lag in specs:
        assert len(v)==len(times) and times.is_monotonic_increasing and times.is_unique
        for asset in v:
            p=v[asset].to_numpy()
            start=np.where(np.isfinite(p))[0][0]
            for q in sorted(state.q.unique()):
                t=utc((q+1).start_time)
                i=times.searchsorted(t,side="right")
                for h in horizons:
                    j=i+h
                    info=dict(asset=asset,venue=venue,q=q,ready=t,h=h)
                    reason="ok"
                    if i<start or i==0:reason="early"
                    elif j>=len(times):reason="end"
                    elif not np.isfinite(p[i:j+1]).all():reason="gap"
                    elif times[j].normalize()+pd.Timedelta(days=lag)>=pd.Timestamp("2026-12-15",tz="UTC"):reason="immature"
                    check.append(dict(**info,reason=reason))
                    if reason!="ok":continue
                    assert times[i-1]<=t<times[i]
                    series=np.diff(p[i:j+1]);y=round(p[j]-p[i],10)
                    assert abs(series.sum()-y)<1e-8
                    rms=np.sqrt((series**2).mean())
                    rows.append(dict(**info,origin=times[i],end=times[j],mature=times[j].normalize()+pd.Timedelta(days=lag),
                        change=y,positive=int(y>0),risk=np.log(rms) if h>=5 and rms>0 else np.nan,zero_rms=rms==0))
    a=pd.DataFrame(rows)
    for i,venues in [(1028,["industry","rates"]),(1029,["etf","spot"])]:
        v=pd.DataFrame(check)
        out(v[v.venue.isin(venues)].groupby(["asset","venue","h","reason"]).size().rename("count").reset_index(),f"r{i}/coverage.csv")
        out(a[a.venue.isin(venues)],f"r{i}/labels.csv")
    print(len(a),a[(a.h>=5)&a.zero_rms].shape)
if __name__=="__main__":outcomes()
