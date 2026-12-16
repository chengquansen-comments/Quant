"""Finite backfill of fixed 320-day lookbacks at the R1331 timestamps."""
from get1331 import pd,root,hashlib,Path,types,ThreadPoolExecutor,time,urlopen,out,io
folder=Path(".local/week1351")
def request(k,v):
    s=[str((pd.Timestamp(t)-pd.Timedelta(days=320)).date()) for t in v]
    url="https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="+",".join([k]*len(v))+"&vintage_date="+",".join(v)+"&cosd="+",".join(s)+"&coed="+",".join(v)
    return dict(series=k,start=v[0],end=v[-1],n=len(v),file=f"{k}-{v[0]}-{v[-1]}.csv",url=url)
def parse(b,item):
    ds=item["url"].split("&vintage_date=")[1].split("&")[0].split(",")
    x=pd.read_csv(io.BytesIO(b),index_col=0,parse_dates=True)
    assert list(x)==[item["series"]+"_"+d.replace("-","") for d in ds]
    assert x.index.is_monotonic_increasing and x.index.is_unique and (x.index.dayofweek==4).all()
    for t,k in zip(ds,x):
        a=x[k].dropna()
        assert 40<=len(a)<=46 and a.index[-1]<=pd.Timestamp(t) and a.index[0]>=pd.Timestamp(t)-pd.Timedelta(days=320)
    return x
def fetch(q):
    p=folder/q["file"]
    try:
        if p.exists():b=p.read_bytes()
        else:
            with urlopen(q["url"],timeout=55) as f:b=f.read(300000)
            parse(b,q)
            p.write_bytes(b);time.sleep(.8)
        parse(b,q)
        return dict(**q,status="ok",sha256=hashlib.sha256(b).hexdigest())
    except Exception as e:
        code=str(getattr(e,"code",type(e).__name__))
        if code in ["403","429","451"]:raise
        return dict(**q,status=code,sha256="")
def run():
    folder.mkdir(exist_ok=True)
    locked=Path("r1351/registry.csv")
    if locked.exists():
        for row in pd.read_csv(locked).to_dict("records"):
            if row["status"]=="ok":assert fetch(row)["sha256"]==row["sha256"]
        return
    plan=[]
    for q in pd.read_csv("r1331/registry.csv").to_dict("records"):
        dates=q["url"].split("&vintage_date=")[1].split("&")[0].split(",")
        plan.append(request(q["series"],dates))
    assert len(plan)==150
    records=[]
    with ThreadPoolExecutor(3) as pool:
        for i in range(0,len(plan),9):
            records.extend(pool.map(fetch,plan[i:i+9]))
            a=pd.DataFrame(records)
            out(a,folder/"steps.csv")
            print(len(a),a.status.value_counts().to_dict(),flush=True)
            if a.status.ne("ok").mean()>.2:raise RuntimeError("inspect failed batches")
        for j,r in enumerate(records):
            if r["status"]!="ok":records[j]=fetch(plan[j])
    a=pd.DataFrame(records)
    if a.status.ne("ok").any():
        out(a,folder/"retry.csv");raise RuntimeError("incomplete archive")
    out(a,locked)
if __name__=="__main__":run()
