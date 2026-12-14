import urllib.request,json,time
from concurrent.futures import ThreadPoolExecutor
from signals21 import Path,pd,np,lock,write,prices
def fetch(pair):
    k,dt=pair
    end=int((dt+pd.Timedelta(days=1)).timestamp())-1
    file=Path(".local",f"{k}95.json" if end==1751327999 else f"{k}95-{end}.json")
    if not file.exists():
        url=f"https://www.bitstamp.net/api/v2/ohlc/{k}/?step=86400&limit=1000&end={end}"
        for j in range(3):
            try:
                b=urllib.request.urlopen(url,timeout=15).read()
                assert "ohlc" in json.loads(b)["data"]
                file.write_bytes(b)
                break
            except Exception:
                if j==2:
                    raise
                time.sleep(1)
    raw=json.loads(file.read_bytes())["data"]
    assert raw["pair"].replace("/","").lower()==k
    a=pd.DataFrame(raw["ohlc"])
    if a.empty:
        return None
    a.index=pd.to_datetime(a.timestamp.astype(int),unit="s")
    assert a.index.is_unique and a.index.equals(a.index.normalize()) and a.index.max()<=dt
    a=a[["close","volume","low","high"]].astype(float)
    assert a.close.between(a.low,a.high).all()
    return a

def source():
    keys=["btcusd","ethusd","usdtusd"]
    old=pd.Timestamp("2025-06-30")
    dates=[pd.Timestamp("2026-10-21"),old,old-pd.Timedelta(days=990),old-pd.Timedelta(days=1980)]
    pairs=[(k,t) for t in dates for k in keys if not (k=="usdtusd" and t.year<2020)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        values=dict(zip(pairs,pool.map(fetch,pairs)))
    rows=[]
    group={}
    for k in keys:
        chunks=[a for (key,t),a in values.items() if key==k and a is not None]
        a=pd.concat(chunks).sort_index()
        duplicates=a.index.duplicated().sum()
        assert a.groupby(level=0).nunique().max().max()==1
        a=a[~a.index.duplicated()]
        lock(a,f"r95/{k}.json")
        rows.append(dict(asset=k,first=a.index.min().date(),last=a.index.max().date(),n=len(a),
                overlap=duplicates,zero_volume=a.volume.le(0).sum(),missing=(a.index.max()-a.index.min()).days+1-len(a)))
        group[k]=a.close.where((a.volume>0)&(a.close>0))
    write(pd.DataFrame(rows),"r95/sources.csv")
    return pd.DataFrame(group)
def panel():
    a=source().reindex(prices["BTCUSDT"].index)
    a["btc"]=np.log(prices["BTCUSDT"]*a.usdtusd/a.btcusd)
    a["eth"]=np.log(prices["ETHUSDT"]*a.usdtusd/a.ethusd)
    a["cash"]=np.log(a.usdtusd)
    a["relative"]=a.eth-a.btc
    a["price"]=np.log(prices["BTCUSDT"]/prices["ETHUSDT"]).diff()
    z=a[["btc","eth","cash","price","relative"]].shift().dropna()
    print(z.index[0],z.index[-1],len(z))
    profile=[]
    for k in ["btc","eth","relative","cash"]:
        v=z[k].abs()*10000
        profile.append(dict(series=k,median_bp=v.median(),p95_bp=v.quantile(.95),max_bp=v.max(),max_origin=v.idxmax().date()))
    write(pd.DataFrame(profile),"r95/gaps.csv")
    return z
if __name__=="__main__":
    Path("r95").mkdir(exist_ok=True)
    panel()
