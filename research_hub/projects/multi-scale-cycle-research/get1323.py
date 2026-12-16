"""Manual retrieval limited to three named historical versions. No scheduler."""
from get1273 import series,path,url,fetch,root,pd,time,ThreadPoolExecutor,hashlib,Path
from retry1273 import retrieve
from turn422 import out
from update import put,read
def now():return pd.Timestamp.now(tz="UTC")
limit=pd.Timestamp("2026-12-16 08:30",tz="America/New_York").tz_convert("UTC")
def run():
    frozen=Path("r1323/registry.csv")
    if frozen.exists():
        from archive1273 import urlopen
        for r in pd.read_csv(frozen).itertuples():
            p=root/r.file
            if not p.exists():
                with urlopen(r.url,timeout=45) as f:b=f.read(50000)
                assert hashlib.sha256(b).hexdigest()==r.sha256
                p.write_bytes(b);time.sleep(.6)
            assert hashlib.sha256(p.read_bytes()).hexdigest()==r.sha256
        return
    assert now()<limit
    jobs=[(k,"2026-12-"+d) for d in ["15","09","02"] for k in series]
    rows=[]
    for k,t in jobs:
        mode=retrieve((k,t))
        if mode not in ("default","extended"):raise RuntimeError((k,t,mode))
        name=path(k,t);link=url(k,t)
        if mode=="extended":
            name=root/("extended-"+name.name)
            link=link.split("&cosd=")[0]+"&cosd="+(pd.Timestamp(t)-pd.Timedelta(days=150)).strftime("%Y-%m-%d")+"&coed="+t
        rows.append(dict(series=k,date=t,url=link,file=name.name,sha256=hashlib.sha256(name.read_bytes()).hexdigest(),checked=now().isoformat()))
        print(k,t,mode,flush=True)
    assert now()<limit
    out(pd.DataFrame(rows),frozen)
if __name__=="__main__":run()
