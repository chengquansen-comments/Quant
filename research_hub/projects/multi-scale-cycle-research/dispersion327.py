from same324 import ROOT,SIP,pd,np,join,prices,lock,hashlib,json,gzip,Path,write
from notices307 import events,read,archive,local,parse
from opening29 import bars
from direct import direct,panel
def etf():
    rows=[]
    for path,sha in read(ROOT/"manifest.json")["files"].items():
        b=Path(path).read_bytes()
        assert hashlib.sha256(b).hexdigest()==sha
        x=json.loads(gzip.decompress(b))
        for p in x["pages"]:
            for k,v in p["bars"].items():
                rows.extend(dict(symbol=k,**r) for r in v)
    a=pd.DataFrame(rows).drop_duplicates()
    t=pd.to_datetime(a.t,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    a.index=t
    a=a[(t.dt.hour.eq(8)&t.dt.minute.eq(30)).values]
    a.index=a.index.normalize()
    rows=[]
    for page in read(SIP/"manifest.json")["pages"]:
        b=(SIP/page["path"]).read_bytes()
        assert hashlib.sha256(b).hexdigest()==page["sha256"]
        rows+=json.loads(b)["bars"]["SOXS"]
    v=pd.DataFrame(rows).drop_duplicates()
    v.index=pd.to_datetime(v.t,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    assert v.index.is_unique
    return a,v
def valid(t):
    return t.n.gt(0)&t.l.gt(0)&t.c.between(t.l,t.h)&t.o.between(t.l,t.h)
def pair(x,ix,minute):
    a,b=[x.reindex(ix+pd.Timedelta(minutes=v)).set_axis(ix) for v in [minute,minute+15]]
    return pd.DataFrame(dict(o=a.o,h=np.maximum(a.h,b.h),l=np.minimum(a.l,b.l),c=b.c,n=a.n+b.n)).where(valid(a)&valid(b))
def build():
    e=events().loc[:read(ROOT/"manifest.json")["scope"][1]]
    ix=e.index
    a,v=etf()
    base=bars().close.shift()
    direct()
    b=panel("inverse",base)[0][["down","t","dd","ew","v"]].shift()
    z=e.join(b)
    audit=[]
    for k in ["SOXS","SOXL","SPY"]:
        r=a[a.symbol.eq(k)].reindex(ix)
        ok=valid(r)
        z[k]=np.log1p(1e4*np.log((r.h/r.l).where(ok)))
        if k!="SOXS":continue
        alt=pair(v,ix,510)
        both=valid(alt)&ok
        for field in ["o","h","l","c","n"]:
            diff=(alt[field]-r[field]).abs()[both]
            audit.append(dict(field=field,half=int(ok.sum()),joint=int(both.sum()),mismatch=int(diff.gt(1e-8).sum()),worst=diff.max()))
        z["g"]=np.log((r.c/base.reindex(ix)).where(ok))
        z["abs"]=z.g.abs()
        pre=r.c.where(ok)
    y=pair(v,ix,570)
    span=np.log(y.h/y.l)
    z["range"]=np.log(span.where(span>0))
    z["rise"]=np.log(y.h/pre).clip(lower=0)
    z["nominal"]=(y.h-pre).clip(lower=0)/base.reindex(ix)
    z["weighted"]=z.rise*np.exp(z.g)
    stamp=(ix+pd.Timedelta(minutes=510)).tz_localize("America/New_York").tz_convert("UTC").tz_localize(None)
    ticks=pd.DatetimeIndex((stamp.values[:,None]+np.arange(30)*np.timedelta64(1,"m")).flatten()).tz_localize("UTC")
    returns=[]
    for k in ["BTCUSDT","ETHUSDT"]:
        rows=[]
        for r in pd.read_csv("r173/pages.csv").itertuples():
            if r.symbol==k:
                t=parse(archive(k,r.month),r.sha)
                rows.append(t[t.index.isin(ticks)])
        f=pd.concat(rows)
        u=f[~f.index.duplicated(keep=False)].reindex(ticks).values.reshape(len(ix),30,4)
        valid_pre=(np.isfinite(u)&(u>0)).all(axis=(1,2))
        u[~valid_pre]=np.nan
        h=np.diff(np.log(np.c_[u[:,0,0],u[:,:,3]]),axis=1)
        returns.append(h)
        ref=pd.read_csv(local/(k+".csv"),index_col=0,parse_dates=[0])
        lock(ref,"r174/"+k+".json")
        z["check_"+k]=ref.rv.reindex(ix).notna()
    rv=(((returns[0]+returns[1])/2)**2).sum(1)
    z["crypto"]=np.log(np.sqrt(np.where(rv>0,rv,np.nan)))
    return z,pd.DataFrame(audit)
if __name__=="__main__":
    Path("r327").mkdir(exist_ok=True)
    z,a=build()
    z.to_csv(".local/r327.csv",index_label="day")
    d=pd.read_csv(".local/r327.csv",parse_dates=[0],index_col=0)
    lock(d,"r327/input.json")
    write(a,"r327/match.csv")
    rows=[]
    for y,g in d.groupby(d.index.year):
        ok=g[["SOXS","SOXL","SPY","crypto"]].notna().all(axis=1)
        rows.append(dict(year=y,n=len(g),soxs=g.SOXS.count(),three=g[["SOXS","SOXL","SPY"]].dropna().shape[0],
            common=ok.sum(),calendar=g.scheduled[ok].count(),known=g.scheduled[ok].sum(),
            no_full_day=(ok&~(g.check_BTCUSDT&g.check_ETHUSDT)).sum(),pre_crypto_corr=g.SOXS.corr(g.crypto)))
    out=pd.DataFrame(rows)
    write(out,"r327/coverage.csv")
    print(a.to_string(index=False),out.to_string(index=False),sep="\n")
