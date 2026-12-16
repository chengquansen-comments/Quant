"""Finite, cached real-time panels from ALFRED. Only vintages through 2026-12-09."""
from get1273 import pd,Path,hashlib,urlopen,ThreadPoolExecutor,time
from turn422 import out
import re,io
root=Path(".local/week1331")
types=["NFCICREDIT","NFCIRISK"]
def dates(k):
    dest=root/(k+".html")
    if not dest.exists():
        if k=="NFCICREDIT" and Path(".local/form1331.html").exists():
            b=Path(".local/form1331.html").read_bytes()
        else:
            with urlopen("https://alfred.stlouisfed.org/series/downloaddata?seid="+k,timeout=45) as f:b=f.read()
        assert b"form_selected_vintage_dates" in b
        dest.write_bytes(b)
    s=dest.read_text(encoding="utf8")
    items=re.findall(r'<option value="(\d{4}-\d\d-\d\d)">',s)
    a=[u for u in items if u<="2026-12-09"]
    assert sorted(set(a))==a and len(a)>700 and a[-1]=="2026-12-09"
    return a
def design(k,days):
    a=[(pd.Timestamp(d)-pd.Timedelta(days=120)).strftime("%Y-%m-%d") for d in days]
    z="https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="+",".join([k]*len(days))+"&vintage_date="+",".join(days)+"&cosd="+",".join(a)+"&coed="+",".join(days)
    return dict(series=k,start=days[0],end=days[-1],n=len(days),file=k+"-"+days[0]+"-"+days[-1]+".csv",url=z)
def validate(b,job):
    days=job["url"].split("&vintage_date=")[1].split("&")[0].split(",")
    x=pd.read_csv(io.BytesIO(b),index_col=0,parse_dates=True)
    assert list(x)==[job["series"]+"_"+s.replace("-","") for s in days]
    assert x.index.is_unique and x.index.is_monotonic_increasing and (x.index.dayofweek==4).all()
    for k,d in zip(x,days):
        v=x[k].dropna();t=pd.Timestamp(d)
        assert 14<=len(v)<=18 and v.index.min()>=t-pd.Timedelta(days=120) and v.index.max()<=t
    return x
def retrieve(job):
    p=root/job["file"]
    try:
        if p.exists():b=p.read_bytes()
        else:
            with urlopen(job["url"],timeout=50) as f:b=f.read(300000)
            validate(b,job)
            p.write_bytes(b);time.sleep(.75)
        validate(b,job)
        return dict(**job,status="ok",sha256=hashlib.sha256(b).hexdigest())
    except Exception as e:
        code=str(getattr(e,"code",type(e).__name__))
        if code in ("403","429","451"):raise
        return dict(**job,status=code,sha256="")
def run():
    root.mkdir(exist_ok=True)
    lock=Path("r1331/registry.csv")
    if lock.exists():
        for item in pd.read_csv(lock).to_dict("records"):
            if item["status"]=="ok":assert retrieve(item)["sha256"]==item["sha256"]
        return
    plan=[];calendar=[]
    for k in types:
        times=dates(k)
        calendar.extend(dict(series=k,version=t) for t in times)
        plan.extend(design(k,times[j:j+10]) for j in range(0,len(times),10))
    out(pd.DataFrame(calendar),root/"dates.csv")
    print("batches",len(plan),flush=True)
    rows=[]
    for job in plan[:1]:
        result=retrieve(job)
        if result["status"]!="ok":raise RuntimeError(result["status"])
    with ThreadPoolExecutor(3) as pool:
        for j in range(0,len(plan),9):
            results=list(pool.map(retrieve,plan[j:j+9]))
            rows+=results
            out(pd.DataFrame(rows),root/"steps.csv")
            print(len(rows),pd.Series(r["status"] for r in rows).value_counts().to_dict(),flush=True)
    print("preliminary round completed")
if __name__=="__main__":run()
