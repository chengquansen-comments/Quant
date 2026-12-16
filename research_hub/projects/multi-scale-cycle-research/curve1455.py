"""Dated policy curve archive. Finite set of regular meetings with two immutable cutoffs."""
from claims1422 import pd,Path,ThreadPoolExecutor,out,hashlib,urlopen,time,io
rates=["DGS5","DFII5","DGS10","DFII10"]
root=Path(".local/curve1455")
def schedule():
    x=pd.read_csv("r289/clock.csv",parse_dates=["Date","date_time"])
    a=x[(x.Unscheduled==0)&(x.Date>=pd.Timestamp("2005-10-12"))]
    assert a.Date.is_unique and a.Date.is_monotonic_increasing and a.date_time.dt.normalize().equals(a.Date)
    return pd.DataFrame(dict(meeting=a.Date,announcement=a.date_time,before=a.Date-pd.Timedelta(days=1),after=a.Date+pd.Timedelta(days=8)))
def job(k,dates):
    start=[str((pd.Timestamp(t)-pd.Timedelta(days=75)).date()) for t in dates]
    url="https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="+",".join([k]*len(dates))+"&vintage_date="+",".join(dates)+"&cosd="+",".join(start)+"&coed="+",".join(dates)
    return dict(series=k,start=dates[0],end=dates[-1],n=len(dates),file=f"{k}-{dates[0]}-{dates[-1]}.csv",url=url)
def parse(b,q):
    ds=q["url"].split("&vintage_date=")[1].split("&")[0].split(",")
    x=pd.read_csv(io.BytesIO(b),index_col=0,parse_dates=True)
    assert list(x)==[q["series"]+"_"+d.replace("-","") for d in ds]
    assert x.index.is_monotonic_increasing and x.index.is_unique
    for t,k in zip(ds,x):
        v=x[k].dropna()
        assert len(v)>0 and v.index[-1]<=pd.Timestamp(t) and v.index[0]>=pd.Timestamp(t)-pd.Timedelta(days=75)
    return x
def fetch(q,repeat=True):
    p=root/q["file"]
    try:
        if p.exists():b=p.read_bytes()
        else:
            with urlopen(q["url"],timeout=55) as f:b=f.read(500000)
            parse(b,q)
            p.write_bytes(b);time.sleep(.7)
        parse(b,q)
        return dict(**q,status="ok",sha256=hashlib.sha256(b).hexdigest())
    except Exception as e:
        code=str(getattr(e,"code",type(e).__name__))
        if code in ["403","429","451"]:raise
        if repeat and code in ["URLError","TimeoutError","502","503","504"]:
            time.sleep(2)
            return fetch(q,False)
        return dict(**q,status=code,sha256="")
def run():
    root.mkdir(exist_ok=True)
    lock=Path("r1455/registry.csv")
    if lock.exists():
        for q in pd.read_csv(lock).to_dict("records"):
            if q["status"]=="ok":assert fetch(q)["sha256"]==q["sha256"]
        return
    a=schedule();out(a,"r1455/calendar.csv")
    dates=sorted(a.before.dt.strftime("%Y-%m-%d").tolist()+a.after.dt.strftime("%Y-%m-%d").tolist())
    assert len(set(dates))==len(dates)
    plan=[job(k,dates[i:i+10]) for i in range(0,len(dates),10) for k in rates]
    print(len(a),len(plan),flush=True)
    records=[]
    with ThreadPoolExecutor(3) as pool:
        for i in range(0,len(plan),9):
            records.extend(pool.map(fetch,plan[i:i+9]))
            a=pd.DataFrame(records)
            out(a,root/"steps.csv")
            print(len(a),a.status.value_counts().to_dict(),flush=True)
            if a.status.ne("ok").mean()>.25:raise RuntimeError("inspect failed batches")
        for j,r in enumerate(records):
            if r["status"]!="ok":records[j]=fetch(plan[j])
    a=pd.DataFrame(records)
    if a.status.ne("ok").any():
        out(a,root/"retry.csv");raise RuntimeError("incomplete archive")
    out(a,lock)
if __name__=="__main__":run()
