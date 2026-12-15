from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from pathlib import Path
import urllib.request,hashlib,time
cache=Path(".local/paper333")
keys=["ABCOMPN","FINCPN","COMPAPER"]
def tasks():
    for q in reversed(pd.period_range("2007Q1","2026Q3",freq="Q")):
        for k in keys:
            yield q,k,cache/f"{q}-{k}.csv"
def fetch(item):
    q,k,f=item
    t=q.end_time.normalize()
    u=f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id={k}&vintage_date={t.date()}&cosd={(t-pd.Timedelta(days=126)).date()}&coed={t.date()}"
    if f.exists():return True
    try:
        with urllib.request.urlopen(u,timeout=16) as r:b=r.read(200000)
        assert b.startswith(b"observation_date,")
        f.write_bytes(b)
        time.sleep(.35)
        return True
    except Exception as e:
        print(q,k,str(e)[:70],flush=True)
        return False
if __name__=="__main__":
    cache.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        ok=list(pool.map(fetch,tasks()))
    print(sum(ok),len(ok),flush=True)
