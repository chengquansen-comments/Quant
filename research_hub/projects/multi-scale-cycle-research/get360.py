from pathlib import Path
import urllib.request,csv
from concurrent.futures import ThreadPoolExecutor
folder=Path(".local/v360")
def targets():
    with open("sources360.csv",encoding="utf-8-sig") as src:
        for r in csv.DictReader(src):
            yield r["commit"],r["recorded_utc"],folder/(r["commit"]+".csv")
def fetch(entry):
    key,time,p=entry
    if p.exists():return True
    u="https://raw.githubusercontent.com/coinmetrics/data/"+key+"/csv/btc.csv"
    try:
        with urllib.request.urlopen(u,timeout=30) as r:b=r.read(6000000)
        assert b.startswith(b"time,") and b.endswith(b"\n") and len(b)<6000000
        p.write_bytes(b)
        return True
    except Exception as e:
        print(time,str(e)[:90],flush=True)
        return False
if __name__=="__main__":
    folder.mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:res=list(pool.map(fetch,targets()))
    print(sum(res),len(res))
