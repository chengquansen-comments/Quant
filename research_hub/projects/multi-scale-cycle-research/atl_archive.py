"""Dated public GDPNow and real GDP snapshots. Finite retrieval, no spreadsheet execution."""
from get1386 import root,hashlib,files,base,urlopen,Path,ThreadPoolExecutor,BytesIO
from get1387 import sources
from turn422 import pd,np,out
import re,time
from update import put,read
def dates(code):
    pinned=Path("r1386/calendar.csv")
    if pinned.exists():
        d=pd.read_csv(pinned)
        return d.loc[d.series.eq(code),"vintage"].tolist()
    f=root/("nowcast" if code=="GDPNOW" else "gdp")
    d=pd.DatetimeIndex(re.findall(r'<option value="(\d{4}-\d{2}-\d{2})">',f.read_text(encoding="utf8")))
    assert d.is_monotonic_increasing and d.is_unique
    if code=="GDPC1":d=d[d>="2014-04-01"]
    return d[d<="2026-12-15"].strftime("%Y-%m-%d").tolist()
def request(k,v):
    left=[str(((pd.Period(t,freq="Q")-5).start_time).date()) for t in v]
    url="https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="+",".join([k]*len(v))+"&vintage_date="+",".join(v)+"&cosd="+",".join(left)+"&coed="+",".join(v)
    return dict(series=k,start=v[0],end=v[-1],n=len(v),file=f"{k}-{v[0]}-{v[-1]}.csv",url=url)
def parse(b,q):
    ds=q["url"].split("&vintage_date=")[1].split("&")[0].split(",")
    x=pd.read_csv(BytesIO(b),index_col=0,parse_dates=True)
    assert list(x)==[q["series"]+"_"+d.replace("-","") for d in ds]
    assert x.index.is_monotonic_increasing and x.index.is_unique and x.index.is_quarter_start.all()
    for t,k in zip(ds,x):
        a=x[k].dropna()
        assert 2<=len(a)<=6 and a.index[-1]<=pd.Timestamp(t) and a.index[0]>=(pd.Period(t,freq="Q")-5).start_time
    return x
def fetch(q):
    p=root/q["file"]
    try:
        if p.exists():b=p.read_bytes()
        else:
            with urlopen(q["url"],timeout=55) as f:b=f.read(300000)
            parse(b,q)
            p.write_bytes(b);time.sleep(.7)
        parse(b,q)
        return dict(**q,status="ok",sha256=hashlib.sha256(b).hexdigest())
    except Exception as e:
        code=str(getattr(e,"code",type(e).__name__))
        if code in ["403","429","451"]:raise
        return dict(**q,status=code,sha256="")
def run():
    root.mkdir(exist_ok=True)
    lock=Path("r1387/registry.csv")
    if lock.exists():
        for q in pd.read_csv(lock).to_dict("records"):
            if q["status"]=="ok":assert fetch(q)["sha256"]==q["sha256"]
        return
    plan=[]
    for code in ["GDPC1","GDPNOW"]:
        d=dates(code)
        for j in range(0,len(d),10):plan.append(request(code,d[j:j+10]))
        print(code,len(d),flush=True)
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
