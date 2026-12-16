"""Manual dated requests for the two weekly US insurance series."""
from get1422 import codes,root,pd,Path,ThreadPoolExecutor,out,hashlib,urlopen
import time,io
def request(code,days):
    start=[str((pd.Timestamp(t)-pd.Timedelta(days=420)).date()) for t in days]
    url="https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="+",".join([code]*len(days))+"&vintage_date="+",".join(days)+"&cosd="+",".join(start)+"&coed="+",".join(days)
    return dict(series=code,start=days[0],end=days[-1],n=len(days),file=f"{code}-{days[0]}-{days[-1]}.csv",url=url)
def parse(b,q):
    ds=q["url"].split("&vintage_date=")[1].split("&")[0].split(",")
    x=pd.read_csv(io.BytesIO(b),index_col=0,parse_dates=True)
    assert list(x)==[q["series"]+"_"+d.replace("-","") for d in ds]
    assert x.index.is_monotonic_increasing and x.index.is_unique and (x.index.dayofweek==5).all()
    for t,k in zip(ds,x):
        v=x[k].dropna()
        assert len(v)>0 and v.index[-1]<=pd.Timestamp(t) and v.index[0]>=pd.Timestamp(t)-pd.Timedelta(days=420) and v.gt(0).all()
    return x
def fetch(q):
    f=root/q["file"]
    try:
        if not f.exists():
            with urlopen(q["url"],timeout=50) as h:b=h.read(300000)
            parse(b,q);f.write_bytes(b);time.sleep(.75)
        b=f.read_bytes()
        parse(b,q)
        return dict(**q,status="ok",sha256=hashlib.sha256(b).hexdigest())
    except Exception as e:
        code=str(getattr(e,"code",type(e).__name__))
        if code in ["403","429","451"]:raise
        return dict(**q,status=code,sha256="")
def run():
    root.mkdir(exist_ok=True)
    lock=Path("r1422/registry.csv")
    if lock.exists():
        for job in pd.read_csv(lock).to_dict("records"):
            if job["status"]=="ok":assert fetch(job)["sha256"]==job["sha256"]
        return
    dates=pd.read_csv("r1422/calendar.csv")
    plan=[]
    for code in codes:
        d=dates.loc[dates.series.eq(code),"day"].tolist()
        plan.extend(request(code,d[j:j+10]) for j in range(0,len(d),10))
    assert len(plan)==181
    records=[]
    with ThreadPoolExecutor(3) as pool:
        for i in range(0,len(plan),9):
            records.extend(pool.map(fetch,plan[i:i+9]))
            a=pd.DataFrame(records)
            out(a,root/"steps.csv")
            print(len(a),a.status.value_counts().to_dict(),flush=True)
            if a.status.ne("ok").mean()>.2:raise RuntimeError("inspect failed batches")
        for j,r in enumerate(records):
            if r["status"]!="ok":records[j]=fetch(plan[j])
    a=pd.DataFrame(records)
    if a.status.ne("ok").any():
        out(a,root/"retry.csv");raise RuntimeError("incomplete archive")
    out(a,lock)
if __name__=="__main__":run()
