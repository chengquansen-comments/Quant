"""PAYROLL-RELEASE 1.0. Full day after the calendar release in each market."""
from long978 import pd,np,Path,p,industry,sha256,zipfile,io,main,xc,out,json
def since(path,header):
    with zipfile.ZipFile(path) as z:raw=z.read(z.namelist()[0]).replace(b"\r",b"")
    b=raw[raw.index(header):].split(b"\n\n",1)[0]
    a=pd.read_csv(io.BytesIO(b),index_col=0)
    a.index=pd.to_datetime(a.index.astype(str),format="%Y%m%d")
    return a.loc["1964-12":"2026-10"].copy()
def markets():
    registry=json.loads(Path("r977/inputs.json").read_text())
    for path in [p,industry,Path(".local/DGS2186.csv"),Path(".local/DGS10186.csv")]:
        assert sha256(path.read_bytes()).hexdigest()==registry[path.name]
    f=since(p,b",Mkt-RF");g=since(industry,b",Agric,")[["Banks","Chips"]]
    ny=xc.get_calendar("XNYS",start="1964-12-01",end="2026-11-01").schedule
    assert f.index.equals(g.index) and f.index.is_unique and f.index.is_monotonic_increasing
    assert not len(f.index.difference(ny.index))
    out(pd.DataFrame({"calendar_without_daily":ny.index.difference(f.index)}),"r1037/calendar.csv")
    g["Market"]=f["Mkt-RF"]+f.RF
    assert g.min().min()>-99 and g.notna().all().all()
    s=np.log1p(g*.01)*100
    v=s.cumsum()
    for k in ["Market","Banks","Chips"]:
        yield (k if k=="Market" else k+"_rel",v[k] if k=="Market" else v[k]-v.Market)
    for k in ["DGS2","DGS10"]:
        d=pd.read_csv(f".local/{k}186.csv",index_col=0,parse_dates=True).iloc[:,0].dropna()
        assert d.index.is_unique and d.index.is_monotonic_increasing
        yield k,-100*d.loc[:"2026-10"]
def run():
    e=pd.read_csv("r1036/events.csv",parse_dates=["day"]).query("ok")
    rows=[];missing=[]
    for asset,x in markets():
        data=x.to_numpy()
        t=x.index
        times=(t+pd.Timedelta(hours=23)).tz_localize("America/New_York").tz_convert("UTC")
        r=np.diff(data)
        def rms(i,j):return np.sqrt((r[i:j]**2).mean())
        for event in e.itertuples():
            i=t.searchsorted(event.day,side="right")
            for regime,lag in [("slow",93),("fast",1)]:
                k=t.searchsorted(event.day-pd.Timedelta(days=lag),side="right")-1
                base=dict(asset=asset,period=event.period,day=event.day,regime=regime)
                if k<252 or i>=len(t)-1:
                    missing.append(dict(**base,status="prior_or_end"));continue
                assert t[k]<event.day<t[i] and t[i-1]<=event.day
                states=dict(**base,control=times[k],side=event.side,v1=event.v1,v2=event.v2,prior=event.last,center=event.center)
                for h in [21,63,252]:
                    states[f"rp{h}"]=data[k]-data[k-h]
                    states[f"rv{h}"]=np.log(rms(k-h,k))
                    assert np.isfinite(states[f"rv{h}"])
                for mode,j in [("base",i),("delay",i+1)]:
                    for h in main:
                        stop=j+h
                        if stop>=len(t):
                            missing.append(dict(**base,h=h,mode=mode,status="endpoint"));continue
                        mature=times[stop].normalize()+pd.Timedelta(days=94)
                        if mature>=pd.Timestamp("2026-12-15",tz="UTC"):
                            missing.append(dict(**base,h=h,mode=mode,status="immature"));continue
                        rows.append(dict(**states,h=h,mode=mode,origin=times[j],end=times[stop],mature=mature,
                                y=round(data[stop]-data[j],10),rms=rms(j,stop)))
    v=pd.DataFrame(rows)
    out(v,".local/jobs1037.csv")
    out(v.groupby(["asset","h","regime","mode"]).agg(n=("period","size"),first=("origin","min"),last=("origin","max"),
                 zero=("rms",lambda x:sum(x==0))).reset_index(),"r1037/coverage.csv")
    out(pd.DataFrame(missing),"r1037/missing.csv")
    out(v[(v.h>=5)&(v.rms==0)][["asset","period","regime","mode","h"]],"r1037/zero.csv")
    print(len(v),v[(v.h>=5)&(v.rms==0)].groupby(["asset","h"]).size())
if __name__=="__main__":run()
