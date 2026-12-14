from minute173 import pd,np,Path,archive,hashlib,zipfile,io,ThreadPoolExecutor,time,urlopen
from signals21 import write
from update import read

storage=Path(".local/hours194")
assets=["BTCUSDT","ETHUSDT"]
stamps=["2026-11"]+[f"2026-12-{i:02}" for i in range(1,13)]
def latest(key):
    k,ym=key
    mode="monthly" if len(ym)==7 else "daily"
    name=f"{k}-1m-{ym}.zip"
    for f in (name,name+".CHECKSUM"):
        p=storage/f
        if not p.exists():
            for j in range(3):
                try:
                    b=urlopen(f"https://data.binance.vision/data/futures/um/{mode}/markPriceKlines/{k}/1m/{f}",timeout=20).read(5000000)
                    assert b.startswith(b"PK") if f==name else len(b.split()[0])==64
                    p.write_bytes(b)
                    break
                except Exception as e:
                    if j==2 or getattr(e,"code",None) in [403,404,429,451]:
                        return dict(asset=k,period=ym,sha="",status=str(getattr(e,"code",None) or "network_error"))
                    time.sleep(1)
    sha,n=(storage/(name+".CHECKSUM")).read_text().split()
    assert n==name and hashlib.sha256((storage/name).read_bytes()).hexdigest()==sha
    return dict(asset=k,period=ym,sha=sha,status="OK")
def download():
    storage.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(latest,[(k,stamp) for k in assets for stamp in stamps]))
    out=pd.DataFrame(rows)
    print(out.groupby("status").size())
    write(out,storage/"download.csv")

def parse(p,sha):
    b=p.read_bytes()
    assert hashlib.sha256(b).hexdigest()==sha
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        assert z.namelist()==[p.stem+".csv"]
        raw=z.read(z.namelist()[0])
    a=pd.read_csv(io.BytesIO(raw),header=None,skiprows=int(raw.startswith(b"open_time")),usecols=range(5))
    a.index=pd.to_datetime(a[0],unit="ms",utc=True)
    assert a[0].mod(60000).eq(0).all()
    return a[[1,2,3,4]]
def grid(k):
    prior=pd.read_csv("r173/pages.csv")
    more=pd.read_csv("r194/page_hashes.csv")
    parts=[]
    for row in prior[(prior.symbol==k)&(prior.month>="2024-01")].itertuples():
        parts.append(parse(archive(k,row.month),row.sha))
    for row in more[(more.asset==k)&more.status.eq("OK")].itertuples():
        parts.append(parse(storage/f"{k}-1m-{row.period}.zip",row.sha))
    a=pd.concat(parts)
    days=pd.date_range("2024-01-02","2026-12-12",name="target")
    ix=pd.date_range("2024-01-02",periods=len(days)*1440,freq="min",tz="UTC")
    a=a[~a.index.duplicated(keep=False)].reindex(ix)
    v=a.values.reshape(len(days),1440,4)
    old=pd.read_csv(".local/mark173/"+k+".csv",index_col=0,parse_dates=[0])
    valid=np.isfinite(v).all(axis=(1,2))&(v>0).all(axis=(1,2))
    valid&=((days>pd.Timestamp("2026-10-21"))|old.rv.reindex(days).notna().values)
    d=days[valid]
    x=v[valid]
    r=np.diff(np.log(np.column_stack([x[:,0,0],x[:,4::5,3]])),axis=1)
    z=pd.DataFrame(r*r,index=d)
    check=z.loc[:"2026-10-21"].sum(axis=1)
    assert np.allclose(np.log(check)*.5,old.rv.loc[check.index],rtol=0,atol=1e-10)
    mark=pd.Series(np.log(x[:,:,1].max(axis=1)/x[:,:,2].min(axis=1)),index=d)
    return z,mark
if __name__=="__main__":
    download()
