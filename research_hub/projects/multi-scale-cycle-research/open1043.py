"""RELEASE-OPEN 1.0. Open and close are research prices, not fills."""
from assets425 import pd,np,out,connect,data,xc
from long978 import main
keys=["SPY","QQQ","SOXX","TLT","IEF","HYG","GLD","DBC","UUP"]
def releases():
    announcements=pd.read_csv("r156/releases.csv").query("verified")
    existing=pd.read_csv("r949/events.csv",parse_dates=["ready"])
    first=existing[existing.event.isin(["US_CPI","MBOS"])&existing.timing.eq("timestamp")]
    dates=first.ready.dt.tz_convert("America/New_York")
    assert dates.dt.strftime("%H:%M").eq("08:30").all()
    ref=first.assign(day=dates.dt.strftime("%Y-%m-%d"))[["event","period","day","v1","v2"]]
    jobs=pd.read_csv("r1036/events.csv").query("ok and kind=='head'").assign(event="JOBS")
    x=pd.concat([ref,jobs[ref.columns]],ignore_index=True)
    for name,a in [("US_CPI",announcements.query("name=='cpi'")),("JOBS",announcements.query("name=='jobs'")),
                   ("MBOS",pd.read_csv("r776/first.csv").rename(columns={"t":"period","release":"day"}))]:
        v=x[x.event==name]
        assert len(v)==len(v.merge(a,on=["period","day"],validate="one_to_one"))
    x["side"]=np.sign(x.v1)
    x["stamp"]=(pd.to_datetime(x.day)+pd.Timedelta(hours=8,minutes=30)).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    x["joint_date"]=x.duplicated("day",keep=False)
    out(x,"r1042/events.csv")
    return x
def bars():
    verified=data()
    db=connect("bars")
    a=db.execute("""SELECT symbol,session,open,high,low,close,volume,close_time,quality FROM bars
        WHERE source='alpaca' and market='us_equity' and adjustment='split' and interval='1d'
        and symbol in (select unnest(?)) order by symbol,session,available_at""",[keys]).df()
    db.close()
    d=a.drop_duplicates()
    d=d[~d.duplicated(["symbol","session"],keep=False)]
    d=d[(d.quality=="PASS")&(d.low>0)&(d.low<=d[["open","close"]].min(axis=1))&(d.high>=d[["open","close"]].max(axis=1))&(d.volume>=0)]
    ny=xc.get_calendar("XNYS",start="2016-09-01",end="2027-12-31").schedule
    d["session"]=pd.to_datetime(d.session)
    op,cl=[100*np.log(d.pivot(index="session",columns="symbol",values=k).reindex(ny.index)) for k in ["open","close"]]
    for v in [op,cl]:v["SOXX_SPY"]=v.SOXX-v.SPY
    for k in cl:
        assert np.allclose(100*verified[k].reindex(cl.index),cl[k],equal_nan=True)
    return ny,op,cl
def run():
    x=releases()
    ny,op,cl=bars()
    opens=pd.DatetimeIndex(ny.open);closes=pd.DatetimeIndex(ny.close)
    rows=[];fail=[];gap=[]
    x["index"]=opens.searchsorted(x.stamp,side="right")
    x["shared_open"]=x.duplicated("index",keep=False)
    for e in x.itertuples():
        i=e.index
        assert closes[i-1]<e.stamp<opens[i]
        for asset in cl:
            f=cl[asset].to_numpy();o=op[asset].to_numpy()
            info=dict(event=e.event,period=e.period,asset=asset,stamp=e.stamp,side=e.side,v1=e.v1,v2=e.v2)
            if i<64 or not (np.isfinite(f[i-64:i+1]).all() and np.isfinite(o[i])):
                fail.append(dict(**info,reason="missing_controls"));continue
            def rms(h):return np.sqrt((np.diff(f[i-1-h:i])**2).mean())
            common=dict(**info,prior21=f[i-1]-f[i-22],risk21=rms(21),prior5=f[i-1]-f[i-6],prior63=f[i-1]-f[i-64],risk5=rms(5),
                        gap=o[i]-f[i-1],intraday=f[i]-o[i],shared=e.shared_open)
            gap.append(dict(**info,prior=closes[i-1],opening=opens[i],closing=closes[i],gap=common["gap"],session=common["intraday"],
                total=f[i]-f[i-1],holiday=(ny.index[i].strftime("%Y-%m-%d")!=e.day),shared=e.shared_open))
            for mode,shift in [("base",0),("delay",1)]:
                j=i+shift
                for h in [0]+main:
                    end=j+h
                    label=dict(**info,mode=mode,h=h)
                    if not np.isfinite(f[j:end+1]).all() or (not h and not np.isfinite(o[j])):
                        fail.append(dict(**label,reason="missing_end"));continue
                    start=opens[j] if not h else closes[j]
                    mat=closes[end].normalize()+pd.Timedelta(days=3)
                    if mat>=pd.Timestamp("2026-12-15",tz="UTC"):
                        fail.append(dict(**label,reason="not_mature"));continue
                    assert e.stamp<start<closes[end]<mat
                    y=f[j]-o[j] if not h else f[end]-f[j]
                    rows.append(dict(**common,origin=start,mode=mode,h=h,end=closes[end],mature=mat,y=round(y,10)))
    g=pd.DataFrame(gap);f=pd.DataFrame(rows)
    assert f.notna().all().all() and g.notna().all().all()
    assert abs(g.total-g.gap-g.session).max()<1e-8
    out(g,"r1043/open.csv");out(pd.DataFrame(fail),"r1043/unavailable.csv")
    out(f,".local/open1043.csv")
    print(len(f),g.groupby("event").agg(n=("asset","size"),holidays=("holiday","sum"),shared=("shared","sum")))
if __name__=="__main__":run()
