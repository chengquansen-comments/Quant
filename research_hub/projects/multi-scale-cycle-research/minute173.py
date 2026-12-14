from flow144 import ROOT,Path,pd,np,hashlib,json,write,lock,connect
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen
import zipfile,io,time
folder=ROOT.parent/"market_research/crypto_intraday/volume_continuation_inputs/monthly/markPriceKlines"
local=Path(".local/mark173")
def archive(k,ym):
    name=f"{k}-1m-{ym}.zip"
    return folder/k/"1m"/name if ym>="2020-12" else local/name
def ensure(item):
    k,ym=item
    p=archive(k,ym)
    for file in (p,Path(str(p)+".CHECKSUM")):
        if file.is_file():
            continue
        assert file.parent==local
        url=f"https://data.binance.vision/data/futures/um/monthly/markPriceKlines/{k}/1m/{file.name}"
        for attempt in range(3):
            try:
                b=urlopen(url,timeout=22).read(5000000)
                assert b.startswith(b"PK") if file==p else len(b.split()[0])==64
                file.write_bytes(b)
                break
            except Exception as e:
                if attempt==2 or getattr(e,"code",None) in [403,404,451,429]:
                    print(k,ym,file.suffix,str(e)[:100],flush=True)
                    return False
                time.sleep(2)
    return True
def monthly(k,ym):
    p=archive(k,ym)
    if not p.exists() or not Path(str(p)+".CHECKSUM").exists():
        return None
    sha,name=Path(str(p)+".CHECKSUM").read_text().split()
    assert name==p.name
    b=p.read_bytes()
    assert hashlib.sha256(b).hexdigest()==sha
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        assert z.namelist()==[p.stem+".csv"] and z.infolist()[0].file_size<30000000
        raw=z.read(z.namelist()[0])
    a=pd.read_csv(io.BytesIO(raw),header=None,skiprows=int(raw.startswith(b"open_time")),usecols=[0,1,4,6])
    assert a[0].mod(60000).eq(0).all() and a[6].sub(a[0]).eq(59999).all()
    a.index=pd.to_datetime(a[0],unit="ms")
    assert (a.index.to_period("M")==pd.Period(ym)).all()
    a=a[~a.index.normalize().isin(a.index[a.index.duplicated()].normalize())]
    a=a.loc[:"2026-10-21"]
    return a[[1,4]],sha
def paths(k):
    pages=[]
    chunks=[]
    for m in pd.period_range("2020-01","2026-10",freq="M"):
        entry=monthly(k,str(m))
        if entry is not None:
            a,sha=entry
            chunks.append(a)
            pages.append(dict(symbol=k,month=str(m),sha=sha))
    days=pd.date_range("2020-01-01","2026-10-21")
    a=pd.concat(chunks).reindex(pd.date_range(days[0],periods=len(days)*1440,freq="min"))
    op=a[1].values.reshape(-1,1440)
    cl=a[4].values.reshape(-1,1440)
    valid=np.isfinite(op).all(1)&np.isfinite(cl).all(1)&(op>0).all(1)&(cl>0).all(1)
    d=connect("bars")
    assert k in ("BTCUSDT","ETHUSDT")
    b=d.sql(f"""select session,close from bars where symbol='{k}' and market='mark' and interval='1d'
              and source='binance' and quality='PASS' order by session""").df()
    b.index=pd.to_datetime(b.session)
    ref=b.close.reindex(days).values
    same=np.isclose(cl[:,-1],ref,rtol=1e-10,atol=1e-8)
    keep=valid&same
    r=np.diff(np.log(np.column_stack([op[keep,0],cl[keep,4::5]])),axis=1)
    assert r.shape[1]==288
    rv=np.sqrt((r*r).sum(axis=1))
    bv=np.sqrt(np.pi/2*288/287*np.abs(r[:,1:]*r[:,:-1]).sum(axis=1))
    assert min(rv)>0 and min(bv)>0
    out=pd.DataFrame(dict(rv=np.log(rv),continuous=np.log(bv/rv)),index=days[keep]).reindex(days)
    detail=pd.DataFrame(dict(valid=valid,mismatch=valid&~same,kept=keep),index=days)
    stats=detail.groupby(detail.index.year).agg(n=("kept","size"),valid=("valid","sum"),mismatch=("mismatch","sum"),kept=("kept","sum"))
    stats["asset"]=k
    print(k,len(chunks),len(days),valid.sum(),keep.sum(),flush=True)
    return out,pages,stats
if __name__=="__main__":
    local.mkdir(exist_ok=True)
    Path("r173").mkdir(exist_ok=True)
    keys=["BTCUSDT","ETHUSDT"]
    with ThreadPoolExecutor(max_workers=3) as pool:
        ready=list(pool.map(ensure,[(k,str(m)) for k in keys for m in pd.period_range("2020-01","2026-10",freq="M")]))
    print("paired archives",sum(ready),len(ready),flush=True)
    pages=[]
    years=[]
    for k in keys:
        a,p,s=paths(k)
        a.to_csv(local/(k+".csv"),lineterminator="\n")
        pages+=p
        years.append(s)
    write(pd.DataFrame(pages),"r173/pages.csv")
    write(pd.concat(years).rename_axis("year").reset_index(),"r173/quality.csv")
