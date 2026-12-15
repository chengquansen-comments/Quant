from bridge344 import pd,np,Path
from bridge344 import build,write,symbols
from bridge344 import monthly,hashlib,files,later
from clock51 import panel,ridge,C,prices
from validate250 import block
from update import put
def inputs():
    m=build()
    dates=m[m.two].index
    price=pd.read_csv(".local/basket.csv",index_col=0,parse_dates=[0])
    ticks=pd.DatetimeIndex(((dates+pd.Timedelta(hours=20)).values[:,None]+np.arange(289)*np.timedelta64(5,"m")).flatten())
    one=pd.DatetimeIndex(((dates+pd.Timedelta(hours=20)).values[:,None]+np.arange(1,1441)*np.timedelta64(1,"m")).flatten())
    paths={}
    logs=[]
    audit=[]
    old=pd.read_csv("r284/files.csv")
    new=pd.read_csv("r270/files.csv")
    lookup={m:p for k,m,p in [*files(),*later()] if k=="BTCUSDT"}
    mark=pd.read_csv("r173/pages.csv")
    for k in ["BTCUSDT","ETHUSDT","SOLUSDT"]:
        chunks=[]
        for stamp in pd.period_range("2021-09","2025-09",freq="M").astype(str):
            if k=="BTCUSDT":
                p=lookup[stamp]
                h=hashlib.sha256(p.read_bytes()).hexdigest()
                data=old[old.month.eq(stamp)] if stamp<"2024-01" else new[new.period.eq(stamp)]
                assert h==data.loc[data.asset.eq(k),"sha"].item()
                x=pd.read_csv(p,header=None,usecols=[0,4,6])
                scale=1000 if stamp>="2025-01" else 1
                x.index=pd.to_datetime(x[0],unit="us" if scale==1000 else "ms")
                x=x[(x[6]-x[0]).eq(300000*scale-1)]
                x.index+=pd.Timedelta(minutes=5)
            else:
                x,h=monthly(k,stamp)
                if k=="ETHUSDT":assert h==mark.loc[(mark.symbol==k)&mark.month.eq(stamp),"sha"].item()
                x.index+=pd.Timedelta(minutes=1)
            chunks.append(x[4])
            logs.append(dict(asset=k,month=stamp,sha=h))
        v=pd.concat(chunks)
        v=v[~v.index.duplicated(keep=False)]
        data=v.reindex(ticks).values.reshape(-1,289).copy()
        if k!="BTCUSDT":
            all_minutes=v.reindex(one).values.reshape(-1,1440)
            data[~(np.isfinite(all_minutes)&(all_minutes>0)).all(1)]=np.nan
        valid=np.isfinite(data).all(1)&(data>0).all(1)
        p=price[k[:-4].lower()]
        diff=abs(data[:,[0,-1]]/np.c_[p.loc[dates],p.loc[dates+pd.Timedelta(days=1)]]-1)
        ok=(diff<1e-10).all(1)
        audit.append(dict(asset=k,n=len(dates),valid=valid.sum(),mismatch=(valid&~ok).sum(),max_difference=diff[valid].max()))
        data[~(valid&ok)]=np.nan
        paths[k]=np.diff(np.log(data),axis=1)
    meta=pd.DataFrame(logs)
    dest=Path("r347/pages.csv")
    if dest.exists():assert pd.read_csv(dest).equals(meta)
    write(meta,dest)
    write(pd.DataFrame(audit),"r347/coverage.csv")
    valid=np.isfinite(sum(paths.values())).all(1)
    btc=paths["BTCUSDT"][valid]
    alt=(paths["ETHUSDT"][valid]+paths["SOLUSDT"][valid])/2
    return m,dates[valid],[btc,alt,btc-alt]
def share(ix,v):
    t=(ix+pd.Timedelta(days=1,minutes=495)).tz_localize("America/New_York").tz_convert("UTC").tz_localize(None)
    start=(t-ix-pd.Timedelta(hours=20))/pd.Timedelta(minutes=5)
    assert start.isin([195,207]).all()
    j=np.arange(288)[None,:]-start.to_numpy()[:,None]
    event=(v**2*((j>=0)&(j<6))).sum(1)
    total=(v**2).sum(1)
    return pd.Series(np.log(np.where(event>0,event/total,np.nan)),index=ix)
def forecast(k,y,cal,phase=True):
    c=prices[k]
    r=np.log(c).diff().abs()
    f=panel(k,r)[0][["t","dd","v","down","ew"]]
    f=f.assign(today=r,mean7=r.rolling(7).mean(),mean30=r.rolling(30).mean(),y=y)
    a=f.join(cal[["event","end","fed","two"]].rename(columns={"event":"scheduled"}),how="inner")
    if phase:a=a[a.two]
    a=a.dropna()
    a["dow"]=a.end.dt.dayofweek
    a["qend"]=(a.end.dt.month%3==0).astype(float)
    d=pd.get_dummies(a.dow,dtype=float,prefix="dow")
    a=a.join(d)
    s=list(d.columns)+["fed","qend"]
    out=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:continue
        z=g[["y","end","scheduled","two"]].copy()
        z["last"]=tr.end.max()
        z["n_train"]=len(tr)
        z["H"]=np.log(6/288)
        z["U"]=tr.y.mean()
        z["A"]=g.scheduled.map(tr.groupby("scheduled").y.mean())
        z["W"]=g.dow.map(tr.groupby("dow").y.mean())
        for name,cols in [("S",s),("C",s+C)]:
            z[name]=ridge(tr,g,cols)
            z[name+"x"]=ridge(tr,g,cols+["scheduled"])
        out.append(z)
    return pd.concat(out)
def assess(z):
    e=z[["S","C","U","W","A","H","Sx","Cx"]].sub(z.y,axis=0).abs()
    a=e**2
    met=z.scheduled.eq(1)
    failed=[]
    if a.Cx.mean()>=a.drop(columns=["Sx","Cx"]).mean().min():failed.append("others")
    tests={}
    for m in ["S","C"]:
        def gain(g):return 1-g[m+"x"].sum()/g[m].sum()
        by={str(y):gain(t) for y,t in a.groupby(a.index.year)}
        d=a[m]-a[m+"x"]
        sums=np.convolve(d,np.ones(28),"valid")
        j=np.argmax(np.maximum.accumulate(sums[:-28])+sums[28:])+28
        i=np.argmax(sums[:j-27])
        drop=gain(a.drop(a.index[np.r_[i:i+28,j:j+28]]))
        omit=min(gain(a[a.index.year!=int(yr)]) for yr in by)
        trim=gain(a.drop(d[met].nlargest(2).index))
        if gain(a)<.01 or min(gain(e),drop,omit,trim,gain(a[met]),min(by.values()))<=0 or gain(a[~met])<-.01:failed.append(m+"-stability")
        for l in (28,84,3,6):
            g=a[met] if l<10 else a
            p=block((g[m]-g[m+"x"]).values,l)["raw"]
            adj=min(1.,24*p)
            if adj>.05:failed.append(m+str(l))
            tests[m+"_"+str(l)]=dict(skill=gain(g),raw=p,adjusted=adj,mae=gain(e),ordinary=gain(a[~met]),
                drop=drop,omit=omit,trim=trim,annual=by)
    status="BLOCKED" if met.sum()<30 or len(by)<3 else "REJECTED" if failed else "HISTORICAL_LIMITED"
    return dict(freeze="96928d389be89d02962121e2a406d8b1993f7b3d",n=len(z),meetings=int(met.sum()),status=status,
        failures=failed,first=str(z.index.min().date()),last=str(z.index.max().date()),tests=tests,loss=a.mean().to_dict())
if __name__=="__main__":
    Path("r347").mkdir(exist_ok=True)
    m,ix,values=inputs()
    results={}
    for k,v in zip(symbols,values):
        y=share(ix,v)
        d=pd.read_csv(f".local/r344-{k}.csv",index_col=0,parse_dates=[0])
        assert abs(np.exp(y.loc[d.index])-d.share).max()<1e-12
        z=forecast(k,y,m)
        z.to_csv(f".local/r347-{k}.csv",index_label="day")
        r=assess(z)
        results[k]=r
        print(k,r["status"],r["n"],r["meetings"],r["failures"],[(j,round(x["skill"],4),round(x["adjusted"],4)) for j,x in r["tests"].items() if j.startswith("C")])
    put("r347/results.json",results)
