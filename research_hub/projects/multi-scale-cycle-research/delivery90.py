from pathlib import Path
import urllib.request,zipfile,io,time,hashlib,csv
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import numpy as np
from signals21 import prices,write,lock

cache=Path(".local/quarter")
keys=["BTCUSDT","ETHUSDT"]
def plan():
    end=pd.date_range("2021-06-30","2026-12-31",freq="QE-DEC")
    expiration=end-pd.to_timedelta((end.dayofweek-4)%7,unit="D")+pd.Timedelta(hours=8)
    t=pd.date_range("2021-04-01","2026-10-20")
    close=t+pd.Timedelta(days=1)
    exp=expiration[expiration.searchsorted(close+pd.Timedelta(days=21))]
    days=(exp-close).total_seconds()/86400
    assert min(days)>=21 and max(days)<120
    return pd.DataFrame(dict(month=t.strftime("%Y-%m"),code=exp.strftime("%y%m%d"),days=days),index=t)
def get(pair):
    sym,month=pair
    name=f"{sym}-1d-{month}.zip"
    file=cache/name
    for j in range(3):
        try:
            if not file.exists():
                url=f"https://data.binance.vision/data/futures/um/monthly/klines/{sym}/1d/{name}"
                with urllib.request.urlopen(url,timeout=10) as r:
                    b=r.read(250000)
            else:
                b=file.read_bytes()
            with zipfile.ZipFile(io.BytesIO(b)) as z:
                assert len(z.infolist())==1 and z.infolist()[0].file_size<500000
                rows=list(csv.reader(io.StringIO(z.read(z.namelist()[0]).decode())))
                if rows[0][0]=="open_time":
                    rows=rows[1:]
            if not file.exists():
                file.write_bytes(b)
            return hashlib.sha256(b).hexdigest(),rows
        except Exception as e:
            if j==2 or getattr(e,"code",None) in (403,404,429,451):
                print("unavailable",name,e,flush=True)
                return "",[]
            time.sleep(j+1)
def download():
    cache.mkdir(exist_ok=True,parents=True)
    p=plan()
    items=[(k+"_"+code,m) for code,m in p.groupby(["code","month"]).groups for k in keys]
    print("files",len(items),flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        data={}
        for item,result in zip(items,pool.map(get,items)):
            data[item]=result
            if len(data)%40==0:
                print(len(data),flush=True)
    return data
def inputs():
    p=plan()
    folder=Path("r90")
    folder.mkdir(exist_ok=True)
    files=folder/"files.csv"
    if files.exists():
        meta=pd.read_csv(files,dtype=str,keep_default_na=False)
        src={}
        for r in meta.itertuples():
            key=r.symbol,r.month
            sha,raw=get(key) if r.sha else ("",[])
            assert sha==r.sha
            src[key]=sha,raw
    else:
        src=download()
        if any(not sha for sha,rows in src.values()):
            raise ValueError("Unresolved archives; inspect dated keys before freezing")
        write(pd.DataFrame([dict(symbol=k,month=m,sha=sha) for (k,m),(sha,raw) in src.items()]),files)
    rows=[]
    for (contract,month),(sha,raw) in src.items():
        asset,code=contract.split("_")
        for r in raw:
            t=pd.Timestamp(int(r[0]),unit="ms")
            if t not in p.index or p.code[t]!=code:
                continue
            assert t.normalize()==t and str(t.date()).startswith(month)
            assert int(r[6])-int(r[0])==86400000-1
            close=float(r[4])
            assert float(r[3])<=close<=float(r[2]) and close>0
            rows.append(dict(asset=asset,day=t,delivery=close,volume=float(r[7]),trades=int(r[8])))
    a=pd.DataFrame(rows)
    frames=[]
    coverage=[]
    for k in keys:
        g=p.join(a[a.asset==k].set_index("day")[["delivery","volume","trades"]])
        assert g.index.is_unique
        g["basis"]=365*np.log(g.delivery/prices[k].reindex(g.index))/g.days
        g["roll"]=g.code.ne(g.code.shift())
        g["basis"]=g.basis.where((g.volume>0)&(g.trades>0))
        for year,t in g.groupby(g.index.year):
            coverage.append(dict(asset=k,year=year,n=len(t),valid=t.basis.count(),min_trades=t.trades.min(),
                min_quote=t.volume.min(),max_abs=t.basis.abs().max(),max_day=t.basis.abs().idxmax().date(),rolls=t.roll.sum()))
        frames.append(g.basis.rename(k))
    z=pd.concat(frames,axis=1)
    z["roll"]=p.code.ne(p.code.shift())
    z.index+=pd.Timedelta(days=1)
    lock(z,"r90/input.json")
    write(pd.DataFrame(coverage),"r90/coverage.csv")
    return z
if __name__=="__main__":
    print(inputs().count())
