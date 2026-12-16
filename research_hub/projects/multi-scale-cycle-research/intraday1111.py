"""MACRO-SPOT-INTRADAY 1.0. Economic event response, never orders or strategy time."""
from get1108 import pd,load,root,filenames,Path
from assets425 import np,out,data
import zipfile,io
steps=[1,6,12,72,288,864,2016]
def assets():
    dest=Path("r1108/inputs.csv")
    registry=pd.read_csv(dest if dest.exists() else root/"progress.csv")
    assert len(registry)==224 and not registry.duplicated(["month","symbol"]).any()
    daily=data()
    series={};qc=[];audits=[];invalid=[]
    ix=pd.date_range("2017-08-01","2026-12-01",freq="5min",inclusive="right",tz="UTC")
    for k in ["BTCUSDT","ETHUSDT"]:
        items=[]
        for z in registry[registry.symbol==k].itertuples():
            if z.status!="ok":continue
            name,url=filenames(k,z.month)
            raw,digest=load(k,z.month)
            assert url==z.url and digest==z.sha256
            with zipfile.ZipFile(io.BytesIO(raw)) as book:content=book.read(name.replace(".zip",".csv"))
            v=pd.read_csv(io.BytesIO(content),header=None,skiprows=int(content.startswith(b"open_time")),usecols=list(range(7)))
            micro=z.month>="2025-01"
            unit="us" if micro else "ms"
            width=300000000 if micro else 300000
            idx=pd.to_datetime(v[0],unit=unit,utc=True)
            assert idx.min().strftime("%Y-%m")==idx.max().strftime("%Y-%m")==z.month
            aligned=(v[0]%width==0)&(v[6]-v[0]==width-1)
            if not aligned.all():
                for j in v.index[~aligned]:
                    invalid.append(dict(symbol=k,month=z.month,open_utc=idx.loc[j],grid=bool(v.at[j,0]%width==0),
                                duration_error_ms=float(v.at[j,6]-v.at[j,0]+1-width)/(1000 if micro else 1)))
            collision=idx.duplicated(keep=False)
            valid=aligned&(v[3]>0)&(v[3]<=v[[1,4]].min(axis=1))&(v[2]>=v[[1,4]].max(axis=1))&(v[5]>=0)&np.isfinite(v[4])
            series0=pd.Series(v[4].where(valid)[~collision].values,index=pd.DatetimeIndex(idx[~collision])+pd.Timedelta(minutes=5))
            items.append(series0)
            expected=pd.Period(z.month).days_in_month*288
            qc.append(dict(symbol=k,month=z.month,n=len(v),valid=series0.count(),duplicate=collision.sum(),bad=sum(~valid),
                missing=expected-series0.count(),zero_volume=v[5].eq(0).sum(),unit=unit))
        p=pd.concat(items).sort_index().reindex(ix)
        end=p[(p.index.hour==0)&(p.index.minute==0)]
        end.index=end.index.tz_localize(None)-pd.Timedelta(days=1)
        whole=np.isfinite(p.values).reshape(-1,288).all(axis=1)
        a=np.log(end).to_frame("observed").join(daily[k].rename("reference"))
        a["whole_day"]=whole;a["asset"]=k
        a["diff"]=abs(a.observed-a.reference)
        conflict=a["diff"].gt(1e-8)
        exclude=conflict|((a.index>=daily[k].first_valid_index())&(a.index<=daily[k].last_valid_index())&a.reference.isna())
        a["exclude"]=exclude
        p.iloc[np.repeat(exclude.to_numpy(),288)]=np.nan
        audits.append(a.rename_axis("day").reset_index())
        series[k]=np.log(p)*100
    out(registry,dest)
    out(pd.DataFrame(invalid),"r1108/irregular.csv")
    out(pd.DataFrame(qc),"r1108/quality.csv")
    out(pd.concat(audits,ignore_index=True),"r1108/daily.csv")
    series["ETH_BTC"]=series["ETHUSDT"]-series["BTCUSDT"]
    return series
def calendar():
    x=pd.read_csv("r1042/events.csv",parse_dates=["stamp"])
    y=pd.read_csv("r949/events.csv",parse_dates=["ready"]).query("event in ['FOMC','SLOOS'] and timing=='timestamp'").rename(columns={"ready":"stamp"})
    z=pd.read_csv("r1004/vintages.csv",index_col="quarter")
    for c,name in [("v1","supply"),("v2","demand")]:
        mask=y.event=="SLOOS"
        y.loc[mask,c]=y.period.map(z[name])[mask]
    fields=["event","period","stamp","v1","v2","side"]
    a=pd.concat([d[fields] for d in [x,y]],ignore_index=True).sort_values(["stamp","event"])
    assert a.notna().all().all() and np.sign(a.v1).eq(a.side).all()
    a["aligned"]=a.stamp.dt.floor("5min")==a.stamp
    a["overlap"]=a.stamp.duplicated(keep=False)
    out(a,"r1109/calendar.csv")
    return a[a.aligned]
def run():
    prices=assets();events=calendar()
    rows=[];status=[];react=[];sections=[]
    for asset,series in prices.items():
        index=series.index
        p=series.to_numpy()
        missing=np.r_[0,np.cumsum(~np.isfinite(p))]
        diff=np.diff(p)
        def valid(i,j):return 0<=i<j<len(p) and missing[j+1]==missing[i]
        def rms(i,j):return float(np.sqrt(np.mean(diff[i:j]**2)))
        for e in events.itertuples():
            i=index.searchsorted(e.stamp)
            meta=dict(asset=asset,event=e.event,period=e.period,stamp=e.stamp,side=e.side,v1=e.v1,v2=e.v2)
            if i>=len(p) or index[i]!=e.stamp or not valid(i-1,i+1):
                status.append(dict(**meta,cause="no_event"));continue
            pre=p[i]-p[i-1];move=p[i+1]-p[i]
            react.append(dict(**meta,before=pre,first=move,absolute=abs(move)))
            for span in [12,288,2016]:
                if valid(i,i+span):sections.append(dict(**meta,minutes=span*5,move=move,after=p[i+span]-p[i+1],total=p[i+span]-p[i]))
            if not valid(i-2016,i):status.append(dict(**meta,cause="past_gap"));continue
            features=dict(first=move,absolute=abs(move))
            for span in [12,288,2016]:
                features[f"r{span}"]=p[i]-p[i-span]
                features[f"v{span}"]=np.log(rms(i-span,i))
            if not np.isfinite(list(features.values())).all():status.append(dict(**meta,cause="flat_control"));continue
            for mode,j in [("base",i+1),("delay",i+2)]:
                for n in steps:
                    stop=j+n
                    if not valid(i,stop):
                        status.append(dict(**meta,mode=mode,h=n,cause="future_gap"));continue
                    risk=rms(j,stop)
                    label=index[stop]-pd.Timedelta(microseconds=1)
                    due=label.normalize()+pd.Timedelta(days=3)
                    assert e.stamp<index[j]<index[stop]<due<pd.Timestamp("2026-12-15",tz="UTC")
                    rows.append(dict(**meta,**features,mode=mode,h=n,minutes=5*n,origin=index[j],end=index[stop],
                        mature=due,rms=risk,y=p[stop]-p[j]))
    a=pd.DataFrame(rows)
    v=pd.DataFrame(react)
    out(v,"r1109/first.csv");out(pd.DataFrame(status),"r1110/omissions.csv")
    out(a.groupby(["event","asset","mode","h","minutes"]).agg(n=("y","size"),flat=("rms",lambda x:sum(x==0))).reset_index(),"r1110/coverage.csv")
    out(a,".local/intraday1110.csv")
    d=pd.DataFrame(sections)
    assert abs(d.move+d.after-d.total).max()<1e-8
    out(d,"r1111/segments.csv")
    print(len(v),len(a),a[(a.h>=6)&(a.rms==0)].groupby(["asset","h"]).size())
if __name__=="__main__":run()
