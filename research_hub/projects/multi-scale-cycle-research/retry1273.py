"""One recovery pass for incomplete historical cuts. Same data and vintage, wider start only."""
from get1273 import root,series,path,pd,url,Path,hashlib,csv,time,urlopen,ThreadPoolExecutor
def retrieve(job):
    k,t=job
    old=path(k,t)
    if old.exists():return "default"
    p=root/("extended-"+old.name)
    if p.exists():return "extended"
    target=url(k,t)
    alt=target.split("&cosd=")[0]+"&cosd="+(pd.Timestamp(t)-pd.Timedelta(days=150)).strftime("%Y-%m-%d")+"&coed="+t
    for name,link,dest in [("default",target,old),("extended",alt,p)]:
        try:
            with urlopen(link,timeout=40) as f:b=f.read(50000)
            if not b.startswith(("observation_date,"+k+"_"+t.replace("-","")).encode()):continue
            dest.write_bytes(b)
            time.sleep(.6)
            return name
        except Exception as e:
            if getattr(e,"code",None) in (403,429,451):return str(e.code)
            time.sleep(.8)
    return "failed"
def repair():
    a=pd.read_csv(root/"monthly.csv")
    assert a.status.notna().all() and not a.duplicated(["series","date"]).any()
    # ALFRED first real-time period for all three subindexes is 2012-07-05.
    unavailable=a.series.isin(series[2:]) & a.date.lt("2012-07-05")
    failures=a[a.status.ne("ok") & ~unavailable]
    print("before first vintage",int(unavailable.sum()))
    with ThreadPoolExecutor(2) as pool:
        jobs=list(zip(failures.series,failures.date))
        results=list(pool.map(retrieve,jobs))
    print(len(a),len(failures),pd.Series(results).value_counts().to_dict())
if __name__=="__main__":repair()
