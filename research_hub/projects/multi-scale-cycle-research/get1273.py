"""Bounded check of Chicago financial-condition vintage availability. No automatic scheduling."""
from get722 import pd,Path,urlopen,time,ThreadPoolExecutor
import hashlib,csv
root=Path(".local/financial1273")
series=["NFCI","ANFCI","NFCICREDIT","NFCIRISK","NFCILEVERAGE"]
def path(k,t):return root/(k+"-"+t+".csv")
def url(k,t):
    d=pd.Timestamp(t)
    return f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id={k}&vintage_date={t}&cosd={(d-pd.Timedelta(days=120)):%Y-%m-%d}&coed={t}"
def fetch(pair):
    k,t=pair
    p=path(k,t)
    if p.exists():return "ok"
    try:
        with urlopen(url(k,t),timeout=24) as r:b=r.read(50000)
        if not b.startswith(("observation_date,"+k+"_"+t.replace("-","")).encode()):return "header"
        p.write_bytes(b);time.sleep(.6)
        return "ok"
    except Exception as e:return str(getattr(e,"code",type(e).__name__))
def run():
    root.mkdir(exist_ok=True)
    jobs=[(k,t) for t in ["2026-11-30","2016-12-31","2012-12-31"] for k in series]
    with ThreadPoolExecutor(3) as pool:
        for job,ok in zip(jobs,pool.map(fetch,jobs)):print(job,ok,flush=True)
if __name__=="__main__":run()
