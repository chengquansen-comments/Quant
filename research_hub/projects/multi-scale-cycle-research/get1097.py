"""Obtain historical snapshots for the two CPI releases and the separate G.17 revision."""
from get722 import urlopen,ThreadPoolExecutor,Path,time
from hashlib import sha256
import csv
root=Path(".local/update1097")
pairs={k:["2026-10-14","2026-11-10","2026-12-10","2026-12-15"] for k in ["CPIAUCSL","CPILFESL"]}
pairs["INDPRO"]=["2026-10-16","2026-11-17","2026-11-24","2026-12-15"]
def file(k,t):return root/f"{k}-{t}.csv"
def url(k,t):return f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id={k}&vintage_date={t}&cosd=2025-11-01&coed={t}"
def fetch(pair):
    k,t=pair
    p=file(k,t)
    if p.exists():return "ok"
    try:
        with urlopen(url(k,t),timeout=24) as resp:raw=resp.read(200000)
        if not raw.startswith(("observation_date,"+k+"_"+t.replace("-","")).encode()):return "header"
        p.write_bytes(raw);time.sleep(.5)
        return "ok"
    except Exception as e:return str(getattr(e,"code",type(e).__name__))
if __name__=="__main__":
    root.mkdir(exist_ok=True)
    jobs=[(k,t) for k in pairs for t in pairs[k]]
    with ThreadPoolExecutor(3) as pool,open(root/"inputs.csv","w",newline="") as stream:
        w=csv.writer(stream);w.writerow(["series","asof","url","initial","status","sha256"])
        for (k,t),initial in zip(jobs,pool.map(fetch,jobs)):
            status=initial if initial=="ok" else fetch((k,t))
            w.writerow([k,t,url(k,t),initial,status,sha256(file(k,t).read_bytes()).hexdigest() if status=="ok" else ""])
            print(k,t,status,flush=True)
