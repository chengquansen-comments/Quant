"""Point-in-time monthly sales archives from ALFRED, bounded fetch only."""
from get637 import ThreadPoolExecutor,Path,pd,urlopen,time
from hashlib import sha256
import csv
root=Path(".local/sales902")
months=pd.period_range("2013-06","2026-10",freq="M")
def address(t):
    return f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=TOTBUSSMSA&vintage_date={t.end_time.date()}&cosd={(t-15).start_time.date()}&coed={t.end_time.date()}"
def saved(t):return root/(str(t)+".csv")
def pull(t):
    path=saved(t)
    if not path.exists():
        try:
            with urlopen(address(t),timeout=40) as response:b=response.read(100000)
            if not b.startswith(("observation_date,TOTBUSSMSA_"+t.end_time.strftime("%Y%m%d")).encode()):return "header"
            path.write_bytes(b);time.sleep(.55)
        except Exception as ex:return str(getattr(ex,"code",type(ex).__name__))
    return sha256(path.read_bytes()).hexdigest()
if __name__=="__main__":
    root.mkdir(exist_ok=True)
    items=list(reversed(months))
    with ThreadPoolExecutor(3) as pool,open(root/"pass.csv","w",newline="") as fp:
        out=csv.writer(fp);out.writerow(["v","state"])
        for i,(q,value) in enumerate(zip(items,pool.map(pull,items))):
            out.writerow([q,value]);fp.flush()
            if i%15==0:print(i,q,value[:10],flush=True)
