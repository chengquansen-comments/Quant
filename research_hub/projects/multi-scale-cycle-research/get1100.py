"""Check historical IP precision against separately archived release-day levels."""
from get1097 import urlopen,ThreadPoolExecutor,time,Path,csv,sha256
from datetime import date
import pandas as pd
root=Path(".local/exact1100")
def url(t):
    tail=pd.Timestamp(t)
    low=(tail.to_period("M")-8).start_time
    return f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=INDPRO&vintage_date={t}&cosd={low:%Y-%m-%d}&coed={t}"
def file(t):return root/f"{t}.csv"
def get(t):
    if file(t).exists():return "ok"
    try:
        with urlopen(url(t),timeout=20) as page:raw=page.read(200000)
        if not raw.startswith(("observation_date,INDPRO_"+t.replace("-","")).encode()):return "header"
        file(t).write_bytes(raw)
        time.sleep(.45)
        return "ok"
    except Exception as e:return str(getattr(e,"code",type(e).__name__))
def run():
    root.mkdir(exist_ok=True)
    d=pd.read_csv("r1073/states.csv").query("axis=='I' and credit==2 and valid and day>='2017-01-01'")
    dates=d.day.to_list()+["2026-11-17"]
    locked=Path("r1100/registry.csv")
    if locked.exists():
        for r in pd.read_csv(locked).itertuples():
            if r.status=="ok":
                assert get(r.day)=="ok" and sha256(file(r.day).read_bytes()).hexdigest()==r.sha256
        return
    with ThreadPoolExecutor(3) as pool,open(root/"progress.csv","w",newline="") as stream:
        w=csv.writer(stream);w.writerow(["day","url","initial","status","sha256"])
        for t,initial in zip(dates,pool.map(get,dates)):
            status=initial if initial=="ok" else get(t)
            w.writerow([t,url(t),initial,status,sha256(file(t).read_bytes()).hexdigest() if status=="ok" else ""])
            stream.flush()
    print(pd.read_csv(root/"progress.csv").status.value_counts())
if __name__=="__main__":run()
