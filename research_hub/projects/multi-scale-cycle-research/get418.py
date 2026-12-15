"""Bounded public ALFRED quarterly vintage reads. No API key or background process."""
from pathlib import Path
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor
import time
import pandas as pd
base=Path(".local/macro418")
base.mkdir(exist_ok=True)
def request(item):
    q,k=item
    end=q.end_time.date()
    start=(q-2).start_time.date()
    u=f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id={k}&vintage_date={end}&cosd={start}&coed={end}"
    p=base/f"{q}-{k}.csv"
    if p.exists():return "cached"
    for attempt in range(2):
        try:
            with urlopen(u,timeout=12) as response:body=response.read(100000)
            if not body.startswith(("observation_date,"+k+"_"+end.strftime("%Y%m%d")).encode()):return "bad_header"
            p.write_bytes(body)
            time.sleep(.35)
            return "ok"
        except Exception as e:
            status=str(getattr(e,"code",type(e).__name__))
            if status in ("404","403","429") or attempt:return status
            time.sleep(.7)
def batch(quarters,keys):
    tasks=[(q,k) for q in quarters for k in keys]
    with ThreadPoolExecutor(max_workers=3) as pool:
        out=[]
        for (q,k),status in zip(tasks,pool.map(request,tasks)):
            out.append((str(q),k,status))
            if len(tasks)<22 or len(out)%30==0:print(q,k,status,len(out),flush=True)
    return pd.DataFrame(out,columns=["q","key","status"])
if __name__=="__main__":
    batch([pd.Period(y+"Q3") for y in ["2026","2011","2005","1995","1985"]],["BAA","AAA","FEDFUNDS","GS10"])
