"""Bounded cache of Treasury inflation-indexed constant maturity quotes as of each observation cutoff."""
from get637 import ThreadPoolExecutor,Path,pd,urlopen,time
from hashlib import sha256
import csv
root=Path(".local/real939")
months=pd.period_range("2005-10","2026-10",freq="M")
def cutoff(t):return t.end_time.normalize()-pd.Timedelta(days=3)
def address(t):
    day=cutoff(t).date()
    return f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=DFII10&vintage_date={day}&cosd={(t-4).start_time.date()}&coed={day}"
def saved(t):return root/(str(t)+".csv")
def pull(t):
    path=saved(t)
    if not path.exists():
        try:
            with urlopen(address(t),timeout=35) as response:b=response.read(120000)
            time.sleep(.6)
            if not b.startswith(("observation_date,DFII10_"+cutoff(t).strftime("%Y%m%d")).encode()):return "header"
            path.write_bytes(b)
        except Exception as ex:return str(getattr(ex,"code",type(ex).__name__))
    return sha256(path.read_bytes()).hexdigest()
if __name__=="__main__":
    root.mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool,open(root/"pass.csv","w",newline="") as fp:
        w=csv.writer(fp);w.writerow(["v","state"])
        work=list(reversed(months))
        for i,(q,value) in enumerate(zip(work,pool.map(pull,work))):
            w.writerow([q,value]);fp.flush()
            if i%20==0:print(i,q,value[:10],flush=True)
