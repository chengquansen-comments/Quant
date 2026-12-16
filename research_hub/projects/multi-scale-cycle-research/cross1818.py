"""Reconcile Chicago's historical panel separately against the public ALFRED version calendar."""
from get1817 import *
from get1331 import design
series=["CFNAI","CFNAIMA3","CFNAIDIFF"]
def calendar(k):
    file=k+".html"
    doc=fetch((file,"https://alfred.stlouisfed.org/series/downloaddata?seid="+k))
    assert doc["status"]=="ok"
    days=[s for s in re.findall(r'<option value="(\d{4}-\d\d-\d\d)">',(root/file).read_text(encoding="utf8")) if s<="2026-12-15"]
    assert sorted(set(days))==days
    return days
def get(job):
    result=fetch((job["file"],job["url"]))
    return dict(job,**{k:result[k] for k in ("sha256","status") if k in result})
def run():
    batches=[]
    for k in series:
        days=calendar(k)
        for i in range(0,len(days),10):
            batch=days[i:i+10]
            row=design(k,batch)
            starts=[str((pd.Timestamp(v)-pd.Timedelta(days=235)).date()) for v in batch]
            row["url"]=row["url"].split("&cosd=")[0]+"&cosd="+",".join(starts)+"&coed="+",".join(batch)
            batches.append(row)
    rows=[]
    with ThreadPoolExecutor(2) as p:
        for i in range(0,len(batches),6):
            done=list(p.map(get,batches[i:i+6]));rows+=done
            print(len(rows),sum(r["status"]=="ok" for r in rows),flush=True)
            out(pd.DataFrame(rows),root/"progress.csv")
            if any("429" in r["status"] for r in done):break
if __name__=="__main__":run()
