"""US Z.1 quarter-end snapshots. Only missing local files, bounded network pass."""
from get637 import url,pd,urlopen,ThreadPoolExecutor,time,Path
import csv
root=Path(".local/credit722")
series=["CMDEBT","BCNSDODNS"]
def file(t,k):return root/f"{t}-{k}.csv"
def fetch(job):
    q,k=job
    path=file(q,k)
    if path.exists():return "ok"
    try:
        with urlopen(url(q,k),timeout=40) as response:raw=response.read(200000)
        if not raw.startswith(("observation_date,"+k+"_"+q.end_time.strftime("%Y%m%d")).encode()):return "header_error"
        path.write_bytes(raw)
        time.sleep(.45)
        return "ok"
    except Exception as e:
        return str(getattr(e,"code",type(e).__name__))
def main():
    root.mkdir(exist_ok=True)
    if Path("r728/registry.csv").exists():
        locked=pd.read_csv("r728/registry.csv")
        for row in locked[locked.status=="OK"].itertuples():
            t=pd.Period(row.quarter)
            assert fetch((t,row.key))=="ok"
        return
    jobs=[(q,k) for q in reversed(pd.period_range("1999Q1","2026Q3",freq="Q")) for k in series]
    with ThreadPoolExecutor(3) as pool,open(root/"progress.csv","w",newline="") as fp:
        writer=csv.writer(fp)
        writer.writerow(["quarter","key","response"])
        for i,((t,k),status) in enumerate(zip(jobs,pool.map(fetch,jobs)),1):
            writer.writerow([str(t),k,status])
            fp.flush()
            if i%12==0:print(t,k,status,i,flush=True)
if __name__=="__main__":main()
