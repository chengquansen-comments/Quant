"""Recover dated Brent spot archives. Explicit lists of observation dates and vintage dates."""
from get1583 import pd,Path,hashlib,urlopen,ThreadPoolExecutor,time,re,io,root,daylist
from turn422 import out
from get1331 import design
name="DCOILBRENTEU"
def parse(b,job):
    dates=job["url"].split("&vintage_date=")[1].split("&")[0].split(",")
    a=pd.read_csv(io.BytesIO(b),index_col=0,parse_dates=True)
    assert list(a)==[name+"_"+s.replace("-","") for s in dates] and a.index.is_unique and a.index.is_monotonic_increasing
    a.columns=pd.to_datetime(dates)
    for v in a.columns:
        x=a[v].dropna()
        assert 40<=len(x)<=90 and (x>0).all() and x.index.max()<=v and x.index.min()>=v-pd.Timedelta(days=120)
    return a
def load(job):
    p=root/job["file"]
    b=p.read_bytes()
    assert hashlib.sha256(b).hexdigest()==job["sha256"]
    return parse(b,job)
def fetch(job):
    p=root/job["file"]
    try:
        if p.exists():b=p.read_bytes()
        else:
            with urlopen(job["url"],timeout=45) as f:b=f.read(400000)
            parse(b,job)
            p.write_bytes(b)
            time.sleep(.75)
        parse(b,job)
        return dict(job,status="ok",sha256=hashlib.sha256(b).hexdigest())
    except Exception as e:return dict(job,status=repr(e))
def run():
    v=daylist(name);assert len(v)==812
    jobs=[design(name,v[j:j+10]) for j in range(0,len(v),10)]
    first=fetch(jobs[0])
    if first["status"]!="ok":raise ValueError(first["status"])
    rows=[]
    with ThreadPoolExecutor(2) as pool:
        for j in range(0,len(jobs),10):
            rows.extend(pool.map(fetch,jobs[j:j+10]))
            out(pd.DataFrame(rows),root/"steps.csv")
            print(len(rows),sum(r["status"]=="ok" for r in rows),flush=True)
if __name__=="__main__":run()
