from minute173 import monthly,archive,Path,hashlib,np,pd,write
from calendar341 import build
from get284 import files
from get270 import files as later
symbols=["BTC20USDT","Z2ALTUSDT","RATIOUSDT"]
def prior(k):
    n=343 if k=="RATIOUSDT" else 342
    return pd.read_csv(f".local/r{n}-{k}.csv",index_col=0,parse_dates=[0,"end"])
def arrays():
    build()
    price=pd.read_csv(".local/basket.csv",index_col=0,parse_dates=[0])
    z=prior(symbols[0])
    dates=z.index
    ticks=pd.DatetimeIndex(((dates+pd.Timedelta(hours=20)).values[:,None]+np.arange(289)*np.timedelta64(5,"m")).flatten())
    paths={}
    logs=[]
    months=pd.period_range(dates[0].to_period("M"),z.end.max().to_period("M"),freq="M")
    old=pd.read_csv("r284/files.csv")
    new=pd.read_csv("r270/files.csv")
    lookup={m:p for k,m,p in [*files(),*later()] if k=="BTCUSDT"}
    mark=pd.read_csv("r173/pages.csv")
    for k in ["BTCUSDT","ETHUSDT","SOLUSDT"]:
        chunks=[]
        for m in months.astype(str):
            if k=="BTCUSDT":
                p=lookup[m]
                data=old[old.month.eq(m)] if m<"2024-01" else new[new.period.eq(m)]
                assert hashlib.sha256(p.read_bytes()).hexdigest()==data.loc[data.asset.eq(k),"sha"].item()
                x=pd.read_csv(p,header=None,usecols=[0,4,6])
                scale=1000 if m>="2025-01" else 1
                assert (x[6]-x[0]).eq(300000*scale-1).all()
                x.index=pd.to_datetime(x[0],unit="us" if scale==1000 else "ms")
                x.index+=pd.Timedelta(minutes=5)
            else:
                x,sha=monthly(k,m)
                if k=="ETHUSDT":assert sha==mark.loc[(mark.symbol==k)&mark.month.eq(m),"sha"].item()
                logs.append(dict(asset=k,month=m,sha256=sha))
                x.index+=pd.Timedelta(minutes=1)
            chunks.append(x[4])
        v=pd.concat(chunks)
        assert v.index.is_unique
        x=v.reindex(ticks).values.reshape(-1,289).copy()
        if k!="BTCUSDT":
            # Require all 1,440 original minutes in addition to the prior anchor.
            grid=pd.DatetimeIndex(((dates+pd.Timedelta(hours=20)).values[:,None]+np.arange(1,1441)*np.timedelta64(1,"m")).flatten())
            raw=v.reindex(grid).values.reshape(-1,1440)
            x[~(np.isfinite(raw)&(raw>0)).all(1)]=np.nan
        y=price[k[:-4].lower()]
        valid=np.isfinite(x).all(1)&(x>0).all(1)
        diff=np.abs(x[:,[0,-1]]/np.c_[y.loc[dates],y.loc[z.end]]-1)
        match=(diff<1e-10).all(1)
        print(k,len(dates),valid.sum(),(valid&~match).sum(),np.nanmax(diff))
        x[~(valid&match)]=np.nan
        paths[k]=np.diff(np.log(x),axis=1)
    meta=pd.DataFrame(logs)
    p=Path("r344/minutes.csv")
    if p.exists():assert pd.read_csv(p).equals(meta)
    write(meta,p)
    common=np.isfinite(sum(paths.values())).all(1)
    btc=paths["BTCUSDT"][common]
    alt=.5*(paths["ETHUSDT"]+paths["SOLUSDT"])[common]
    return dates[common],[btc,alt,btc-alt]
def pieces(ix,v,k):
    original=prior(k).loc[ix]
    open_time=ix+pd.Timedelta(hours=20)
    announce=(pd.DatetimeIndex(original.end)+pd.Timedelta(minutes=495)).tz_localize("America/New_York").tz_convert("UTC").tz_localize(None)
    pos=np.asarray((announce-open_time)/pd.Timedelta(minutes=5))
    assert np.isin(pos,[195,207]).all()
    a=pos.astype(int)
    c=np.c_[np.zeros(len(v)),np.cumsum(v,axis=1)]
    j=np.arange(len(v))
    l=c[j,a]
    e=c[j,a+6]-l
    r=c[:,-1]-c[j,a+6]
    assert np.allclose(abs(l+e+r),original.y,atol=1e-12,rtol=0)
    w=(np.arange(288)[None,:]>=a[:,None])&(np.arange(288)[None,:]<(a+6)[:,None])
    d=abs(e+l+r)-abs(l+r)
    same=(l+r)*e>0
    offset=np.where((l+r)*e<0,2*np.minimum(abs(e),abs(l+r)),0)
    assert np.max(abs(d-abs(e)+offset))<1e-13
    out=pd.DataFrame(dict(event=original.event,pre=abs(l),window=abs(e),post=abs(r),same=same,offset=offset,
        share=(w*v**2).sum(1)/(v**2).sum(1),net=d,terminal=original.y,width=np.ptp(c,axis=1),
        gain=(original.C-original.y)**2-(original.Cx-original.y)**2),index=ix)
    return out
if __name__=="__main__":
    Path("r344").mkdir(exist_ok=True)
    ix,arr=arrays()
    print("common",len(ix))
    rows=[]
    for k,v in zip(symbols,arr):
        t=pieces(ix,v,k)
        t.to_csv(f".local/r344-{k}.csv",index_label="day")
        rows.append(dict(asset=k,n=len(t),events=int(t.event.sum()),excluded=len(prior(k))-len(t)))
    write(pd.DataFrame(rows),"r344/coverage.csv")
