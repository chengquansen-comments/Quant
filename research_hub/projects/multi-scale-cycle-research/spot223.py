import urllib.request,io,time,zipfile,hashlib
from concurrent.futures import ThreadPoolExecutor
from implied221 import pd,np,Path,write,prices,score
root=Path(".local/spot223")
def get(m):
    name=f"BTCUSDT-5m-{m}.zip"
    for f in [name,name+".CHECKSUM"]:
        p=root/f
        if p.exists():
            continue
        for j in range(3):
            url="https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/5m/"+f
            try:
                b=urllib.request.urlopen(url,timeout=18).read(3000000)
                assert b.startswith(b"PK") if f==name else len(b.split()[0])==64
                p.write_bytes(b)
                break
            except Exception as e:
                if j==2 or getattr(e,"code",None) in (403,404,429,451):
                    print(m,e)
                    return None
                time.sleep(1)
    digest,actual=(root/(name+".CHECKSUM")).read_text().split()
    b=(root/name).read_bytes()
    assert actual==name and hashlib.sha256(b).hexdigest()==digest
    with zipfile.ZipFile(io.BytesIO(b)) as archive:
        raw=archive.read(name.replace("zip","csv"))
    a=pd.read_csv(io.BytesIO(raw),header=None,skiprows=int(raw.startswith(b"open_time")),usecols=[0,1,4,6])
    us=m>="2025-01"
    a.index=pd.to_datetime(a[0],unit="us" if us else "ms")
    assert a[6].sub(a[0]).eq((300000000 if us else 300000)-1).all()
    assert a.index.is_unique and (a.index.minute%5==0).all() and (a.index.to_period("M")==pd.Period(m)).all()
    return a,digest
def load():
    root.mkdir(exist_ok=True)
    z=pd.read_csv(".local/r221-BTCUSDT.csv",parse_dates=[0,"end"],index_col=0)
    months=pd.period_range(z.index.min().to_period("M"),z.end.max().to_period("M"),freq="M").astype(str)
    with ThreadPoolExecutor(max_workers=3) as pool:
        parts=dict(zip(months,pool.map(get,months)))
    missing=[k for k,v in parts.items() if v is None]
    print(len(parts),missing)
    if missing:
        raise ValueError("Retry incomplete sources before scoring")
    a=pd.concat([v[0] for v in parts.values()])
    days=pd.date_range(z.index.min(),z.end.max())
    a=a.reindex(pd.date_range(days[0],periods=288*len(days),freq="5min"))
    cl=a[4].values.reshape(-1,288)
    op=a[1].values.reshape(-1,288)
    valid=(cl>0).all(1)&(op>0).all(1)&np.isclose(cl[:,-1],prices["BTCUSDT"].reindex(days).values,rtol=0,atol=1e-8)
    v=np.diff(np.log(np.column_stack([op[:,0],cl])),axis=1)
    rv=pd.Series((v*v).sum(axis=1),index=days).where(valid)
    p=Path("r223/pages.csv")
    table=pd.DataFrame([dict(month=k,sha=m[1]) for k,m in parts.items()])
    if p.exists():
        assert pd.read_csv(p).sha.tolist()==table.sha.tolist()
    write(table,p)
    z["spot"]=rv.rolling(30).sum().shift(-30)*(365/30)
    return z
if __name__=="__main__":
    Path("r223").mkdir(exist_ok=True)
    z=load()
    z=z.dropna(subset=["spot"])
    rows=[]
    for field in ["target","spot"]:
        for name in ["S","C","Splus","Cplus","iv","blend","lag","U"]:
            y=z[field]
            rows.append(dict(outcome=field,model=name,n=len(z),QLIKE=score(y,z[name]).mean(),log_MSE=(np.log(y)-z["log_"+name]).pow(2).mean()))
    out=pd.DataFrame(rows)
    write(out,"r223/estimates.csv")
    print(out.to_string(index=False))
