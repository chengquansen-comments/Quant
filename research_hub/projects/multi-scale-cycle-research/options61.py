from pathlib import Path
import urllib.request,json
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from signals21 import lock,write
def get(pair):
    k,i=pair
    times=[1609459200000,1661990400000,1714521600000,1767225600000,1792540800000]
    p=Path(".local",k+"61"+(str(i) if i else "")+".json")
    url=f"https://www.deribit.com/api/v2/public/get_volatility_index_data?currency={k}&start_timestamp={times[i]}&end_timestamp={times[i+1]}&resolution=1D"
    if not p.exists():
        for j in range(3):
            try:
                b=urllib.request.urlopen(url,timeout=14).read()
                assert json.loads(b)["result"]["data"]
                p.write_bytes(b)
                break
            except Exception:
                if j==2:
                    raise
    raw=json.loads(p.read_bytes())
    assert not raw["testnet"] and raw["result"]["continuation"] is None
    return raw["result"]["data"]
def load(k):
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=[r for chunk in pool.map(get,[(k,i) for i in range(4)]) for r in chunk]
    a=pd.DataFrame(rows,columns=["date","open","high","low","close"])
    a["date"]=pd.to_datetime(a.date,unit="ms")
    before=len(a)
    a=a.drop_duplicates().sort_values("date").set_index("date")
    assert a.index.is_unique and a.index.equals(a.index.normalize())
    assert a.low.gt(0).all() and a.close.between(a.low,a.high).all() and a.open.between(a.low,a.high).all()
    lock(a,f"r61/{k}.json")
    eligible=a.loc["2021-07-01":"2026-10-20"]
    ix=pd.date_range("2021-07-01","2026-10-20")
    return eligible.close.reindex(ix),dict(asset=k,first=a.index.min().date(),last=a.index.max().date(),duplicates=before-len(a),
        pre_common=int((a.index<"2021-07-01").sum()),eligible=len(eligible),missing=len(ix.difference(eligible.index)))
if __name__=="__main__":
    Path("r61").mkdir(exist_ok=True)
    rows=[]
    for k in ("BTC","ETH"):
        _,record=load(k)
        rows.append(record)
        print(record)
    write(pd.DataFrame(rows),"r61/coverage.csv")
