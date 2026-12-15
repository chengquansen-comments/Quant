from get349 import requests,hashlib,Path,pd
from validate347 import np,write,build,share,later
from extend194 import parse
def prices349(k,logs):
    rows=[]
    if k=="BTCUSDT":
        meta=pd.read_csv("r270/files.csv")
        for sym,m,p in later():
            if sym!=k or m<"2025-09" or m>"2026-12-04":continue
            sha=meta.loc[meta.asset.eq(k)&meta.period.eq(m),"sha"].item()
            assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
            t=pd.read_csv(p,header=None,usecols=[0,4,6])
            assert t[6].sub(t[0]).eq(299999999).all()
            t.index=pd.to_datetime(t[0],unit="us")+pd.Timedelta(minutes=5)
            assert t.index.equals(t.index.floor("5min"))
            rows.append(t[4])
            logs.append(dict(asset=k,period=m,sha=sha))
    else:
        for sym,m,p in requests():
            if sym!=k:continue
            sha,name=Path(str(p)+".CHECKSUM").read_text().split()
            assert name==p.name and hashlib.sha256(p.read_bytes()).hexdigest()==sha
            t=pd.read_csv(p,header=None,skiprows=1 if not str(pd.read_csv(p,header=None,nrows=1).iloc[0,0]).isdigit() else 0,usecols=[0,4,6])
            assert t[6].sub(t[0]).eq(59999).all() and t[0].mod(60000).eq(0).all()
            t.index=pd.to_datetime(t[0],unit="ms")
            assert (t.index.strftime("%Y-%m" if len(m)==7 else "%Y-%m-%d")==m).all()
            t.index+=pd.Timedelta(minutes=1)
            rows.append(t[4])
            logs.append(dict(asset=k,period=m,sha=sha))
    x=pd.concat(rows)
    return x[~x.index.duplicated(keep=False)]
def measure():
    m=build()
    days=m[~m.two].index
    price=pd.read_csv(".local/basket.csv",index_col=0,parse_dates=[0])
    anchor=(days+pd.Timedelta(hours=20)).values[:,None]
    logs=[]
    audit=[]
    paths={}
    for k in ["BTCUSDT","ETHUSDT","SOLUSDT","HYPEUSDT"]:
        x=prices349(k,logs)
        step=5 if k=="BTCUSDT" else 1
        idx=pd.DatetimeIndex((anchor+np.arange(0,1441,step)*np.timedelta64(1,"m")).flatten())
        ticks=x.reindex(idx).values.reshape(len(days),-1)
        valid=(np.isfinite(ticks)&(ticks>0)).all(1)
        p=price[k[:-4].lower()]
        endpoints=np.c_[p.loc[days],p.loc[days+pd.Timedelta(days=1)]]
        diff=abs(ticks[:,[0,-1]]/endpoints-1)
        ok=(diff<1e-10).all(1)
        audit.append(dict(asset=k,n=len(days),complete=valid.sum(),matched=(valid&ok).sum(),worst=diff[valid].max()))
        v=np.diff(np.log(ticks[:,::5//step]),axis=1)
        v[~(valid&ok)]=np.nan
        paths[k]=v
    meta=pd.DataFrame(logs)
    p=Path("r349/inputs.csv")
    if p.exists():assert pd.read_csv(p).equals(meta)
    write(meta,p)
    write(pd.DataFrame(audit),"r349/coverage.csv")
    keep=np.isfinite(sum(paths.values())).all(1)
    ix=days[keep]
    assert len(ix)>0
    eth,sol,hype=[paths[k][keep] for k in ["ETHUSDT","SOLUSDT","HYPEUSDT"]]
    btc=paths["BTCUSDT"][keep]
    ratio=btc-(eth+sol+hype)/3
    benchmark=np.log(price.btc/price.basket).diff().shift(-1)
    assert np.max(np.abs(benchmark.loc[ix]-ratio.sum(1)))<1e-12
    y=share(ix,ratio)
    two=share(ix,btc-(eth+sol)/2)
    output=pd.DataFrame(dict(y=y,two=two,event=m.event.loc[ix]))
    return output,pd.DataFrame(audit)
if __name__=="__main__":
    Path("r349").mkdir(exist_ok=True)
    z,a=measure()
    z.to_csv(".local/r349.csv",index_label="day")
    out=[]
    for key,g in z.groupby(z.event.fillna(-1)):
        out.append(dict(group=key,n=len(g),complete=g.y.count(),same_day_corr=g.y.corr(g.two),
             mean_delta=(g.y-g.two).mean(),median_change=(g.y-g.two).abs().median()))
    write(pd.DataFrame(out),"r349/paired.csv")
    print(a.to_string(index=False),out)
