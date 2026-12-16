"""Cache the longer debt windows required for h=8 without modifying R728."""
from get722 import pd,urlopen,ThreadPoolExecutor,Path,time
from hashlib import sha256
import csv
target=Path(".local/credit1021")
def location(q):
    return f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=CMDEBT&vintage_date={q.end_time:%Y-%m-%d}&cosd={(q-10).start_time:%Y-%m-%d}&coed={q.end_time:%Y-%m-%d}"
def file(q):return target/f"{q}.csv"
def get(q):
    if file(q).exists():return "ok"
    try:
        with urlopen(location(q),timeout=22) as r:raw=r.read(200000)
        if not raw.startswith(f"observation_date,CMDEBT_{q.end_time:%Y%m%d}".encode()):return "wrong_header"
        file(q).write_bytes(raw)
        time.sleep(.4)
        return "ok"
    except Exception as e:return str(getattr(e,"code",type(e).__name__))
def run():
    target.mkdir(exist_ok=True)
    summary=Path("r1021/registry.csv")
    if summary.exists():
        for row in pd.read_csv(summary).itertuples():
            if row.status=="ok":
                q=pd.Period(row.quarter);assert get(q)=="ok" and sha256(file(q).read_bytes()).hexdigest()==row.sha256
        return
    todo=list(pd.period_range("2000Q2","2026Q3",freq="Q"))
    if get(todo[-1])!="ok" and get(todo[4])!="ok":
        print("no longer vintage yet");return
    with ThreadPoolExecutor(3) as pool,open(target/"fetched.csv","w",newline="") as fp:
        w=csv.writer(fp);w.writerow(["quarter","url","initial","status","sha256"])
        for q,status in zip(todo,pool.map(get,todo)):
            final=status if status=="ok" else get(q)
            w.writerow([q,location(q),status,final,sha256(file(q).read_bytes()).hexdigest() if final=="ok" else ""])
            fp.flush()
    print(pd.read_csv(target/"fetched.csv").status.value_counts())
if __name__=="__main__":run()
