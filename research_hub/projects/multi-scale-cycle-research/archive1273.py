"""Finite monthly vintage retrieval. No credential, service, trigger, or recurring process."""
from get1273 import root,pd,series,path,url,fetch,hashlib,ThreadPoolExecutor,time,csv,Path
def download(job):
    status=fetch(job)
    if status in ("ok","404","403","429","451"):return status,status
    time.sleep(1)
    return status,fetch(job)
def run():
    root.mkdir(exist_ok=True)
    target=Path("r1273/registry.csv")
    if target.exists():
        data=pd.read_csv(target)
        for r in data[data.status=="ok"].itertuples():
            dest=root/r.file
            assert dest.name==r.file
            if not dest.exists():
                from get1273 import urlopen
                with urlopen(r.url,timeout=40) as stream:payload=stream.read(50000)
                assert hashlib.sha256(payload).hexdigest()==r.sha256
                dest.write_bytes(payload)
                time.sleep(.6)
            assert hashlib.sha256(dest.read_bytes()).hexdigest()==r.sha256
        return
    dates=pd.period_range("2012-01","2026-11",freq="M")
    todo=[(k,str(t.end_time.date())) for t in reversed(dates) for k in series]
    with ThreadPoolExecutor(3) as pool,open(root/"monthly.csv","w",newline="") as stream:
        wr=csv.writer(stream);wr.writerow(["series","date","url","initial","status","sha256"])
        for start in range(0,len(todo),15):
            items=todo[start:start+15]
            for (k,d),(first,final) in zip(items,pool.map(download,items)):
                wr.writerow([k,d,url(k,d),first,final,hashlib.sha256(path(k,d).read_bytes()).hexdigest() if final=="ok" else ""])
                stream.flush()
                if final in ["403","429","451"]:raise RuntimeError("Archive service returned "+final)
            if start%150==0:print(start+len(items),items[-1],flush=True)
    print(pd.read_csv(root/"monthly.csv").status.value_counts())
if __name__=="__main__":run()
