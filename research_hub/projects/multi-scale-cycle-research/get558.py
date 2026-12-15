"""Public recession clocks, historical labeling only."""
from pathlib import Path
import urllib.request,time
root=Path(".local/nber558")
root.mkdir(exist_ok=True)
urls={k+".csv":"https://fred.stlouisfed.org/graph/fredgraph.csv?id="+k for k in ("SAHMREALTIME","SAHMCURRENT","USREC","GS10","TB3MS")}
urls.update({"nber.html":"https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions",
   "announcements.html":"https://www.nber.org/research/business-cycle-dating/business-cycle-dating-committee-announcements"})
def fetch(item):
    k,url=item
    if (root/k).exists():return
    for j in range(2):
        try:
            b=urllib.request.urlopen(url,timeout=24).read(3000000)
            if k.endswith(".csv"):assert b.startswith(b"observation_date,")
            else:assert b"Business Cycle" in b
            (root/k).write_bytes(b)
            print(k,len(b),flush=True);break
        except Exception as e:
            print(k,e,flush=True)
            if getattr(e,"code",0) in (403,404,429):break
            time.sleep(1)
if __name__=="__main__":
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as pool:list(pool.map(fetch,urls.items()))
