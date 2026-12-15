"""Fixed pass of month-end gasoline price histories, no service or scheduler."""
from get637 import ThreadPoolExecutor,Path,pd,urlopen,time
from hashlib import sha256
import csv
root=Path(".local/gas823")
periods=pd.period_range("2009-09","2026-11",freq="M")
def url(t):
    return "https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=GASREGW&vintage_date="+str(t.end_time.date())+"&cosd="+str((t-14).start_time.date())+"&coed="+str(t.end_time.date())
def file(t):return root/(str(t)+".csv")
def get(t):
    p=file(t)
    if not p.exists():
        try:
            with urlopen(url(t),timeout=38) as r:b=r.read(150000)
            time.sleep(.6)
            if not b.startswith(("observation_date,GASREGW_"+t.end_time.strftime("%Y%m%d")).encode()):return "unrecognized"
            p.write_bytes(b)
        except Exception as e:return str(getattr(e,"code",type(e).__name__))
    return sha256(p.read_bytes()).hexdigest()
def collect():
    root.mkdir(exist_ok=True)
    jobs=list(reversed(periods))
    with ThreadPoolExecutor(3) as pool,(root/"receipt.csv").open("w",newline="") as fp:
        w=csv.writer(fp)
        w.writerow(["month","response"])
        for j,(q,v) in enumerate(zip(jobs,pool.map(get,jobs))):
            w.writerow([q,v]);fp.flush()
            if j%20==0:print(j,q,v[:12],flush=True)
if __name__=="__main__":collect()
