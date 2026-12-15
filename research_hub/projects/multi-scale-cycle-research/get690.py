"""Monthly treasury and daily policy targets from the public FRED graph."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import time,urllib.request
root=Path(".local/policy690")
root.mkdir(exist_ok=True)
keys=["DFEDTAR","DFEDTARL","DFEDTARU","GS1","GS2","TB3MS","FEDFUNDS"]
def fetch(k):
    p=root/(k+".csv")
    if p.exists():return
    for j in range(2):
        try:
            b=urllib.request.urlopen("https://fred.stlouisfed.org/graph/fredgraph.csv?id="+k,timeout=27).read(1500000)
            assert b.startswith(("observation_date,"+k).encode())
            p.write_bytes(b)
            print(k,b.splitlines()[1],b.splitlines()[-1],flush=True)
            break
        except Exception as e:
            print(k,e,flush=True)
            if getattr(e,"code",0) in (403,404,429):break
            time.sleep(1)
if __name__=="__main__":
    with ThreadPoolExecutor(2) as pool:list(pool.map(fetch,keys))
