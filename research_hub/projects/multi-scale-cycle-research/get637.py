"""Candidate US household debt service and debt stock vintage availability."""
from get418 import ThreadPoolExecutor,time,pd,Path,urlopen
base=Path(".local/debt637")
base.mkdir(exist_ok=True)
def url(t,k):
    return "https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="+k+f"&vintage_date={t.end_time.date()}&cosd={(t-8).start_time.date()}&coed={t.end_time.date()}"
def fetch(job):
    t,k=job
    file=base/f"{t}-{k}.csv"
    if file.exists():return "cached"
    for _ in range(2):
        try:
            with urlopen(url(t,k),timeout=14) as response:b=response.read(200000)
            if not b.startswith(("observation_date,"+k+"_"+t.end_time.strftime("%Y%m%d")).encode()):return "header_error"
            file.write_bytes(b)
            time.sleep(.4)
            return "ok"
        except Exception as e:
            code=str(getattr(e,"code",type(e).__name__))
            if code in ["403","404","429"]:break
            time.sleep(.7)
    return code
def run(q,items):
    jobs=[(t,k) for t in q for k in items]
    rows=[]
    with ThreadPoolExecutor(3) as pool:
        for (t,k),status in zip(jobs,pool.map(fetch,jobs)):
            rows.append(dict(t=str(t),key=k,status=status))
            if len(jobs)<30 or len(rows)%20==0:print(t,k,status,len(rows),flush=True)
    return pd.DataFrame(rows)
if __name__=="__main__":
    run([pd.Period(q) for q in ["2026Q3","2024Q1","2016Q4","2009Q1","2005Q3"]],["TDSP","MDSP","CDSP"])
