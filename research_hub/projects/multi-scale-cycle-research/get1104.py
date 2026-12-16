"""Last conservative vintage before each release, including a pre-registered upcoming window."""
from get1100 import urlopen,ThreadPoolExecutor,time,Path,csv,sha256,pd
root=Path(".local/pre1104")
def file(t):return root/f"{t}.csv"
def url(t):
    low=(pd.Timestamp(t).to_period("M")-9).start_time
    return f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=INDPRO&vintage_date={t}&cosd={low:%Y-%m-%d}&coed={t}"
def get(t):
    if file(t).exists():return "ok"
    try:
        with urlopen(url(t),timeout=25) as page:raw=page.read(200000)
        if not raw.startswith(("observation_date,INDPRO_"+t.replace("-","")).encode()):return "header"
        file(t).write_bytes(raw)
        time.sleep(.45)
        return "ok"
    except Exception as e:return str(getattr(e,"code",type(e).__name__))
def run():
    root.mkdir(exist_ok=True)
    d=pd.read_csv("r1100/registry.csv")
    jobs=["2026-12-16"]+d.day[::-1].to_list()
    times=[str((pd.Timestamp(t)-pd.Timedelta(days=3)).date()) for t in jobs]
    locked=Path("r1104/registry.csv")
    if locked.exists():
        for r in pd.read_csv(locked).itertuples():
            if r.status=="ok":assert get(r.asof)=="ok" and sha256(file(r.asof).read_bytes()).hexdigest()==r.sha256
        return
    with ThreadPoolExecutor(3) as pool,open(root/"progress.csv","w",newline="") as stream:
        w=csv.writer(stream);w.writerow(["release","asof","url","initial","status","sha256"])
        for d,t,initial in zip(jobs,times,pool.map(get,times)):
            status=initial if initial=="ok" else get(t)
            w.writerow([d,t,url(t),initial,status,sha256(file(t).read_bytes()).hexdigest() if status=="ok" else ""])
            stream.flush()
    print(pd.read_csv(root/"progress.csv").status.value_counts())
if __name__=="__main__":run()
