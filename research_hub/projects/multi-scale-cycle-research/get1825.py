"""Public INDPRO and CPI vintage snapshots, for intra-month availability."""
from get1331 import pd,Path,hashlib,urlopen,ThreadPoolExecutor,time,re,design,out
from urllib.parse import parse_qs,urlparse
root=Path(".local/macro1825")
codes={"I":"INDPRO","P":"CPIAUCSL"}
def get(job):
    f=root/job["file"]
    try:
        if not f.exists():
            with urlopen(job["url"],timeout=55) as r:b=r.read(400000)
            assert len(b)<400000
            if f.suffix==".csv":assert b.startswith(b"observation_date,")
            else:assert b"form_selected_vintage_dates" in b
            f.write_bytes(b);time.sleep(1)
        return dict(job,status="ok",sha256=hashlib.sha256(f.read_bytes()).hexdigest())
    except Exception as e:return dict(job,status=str(getattr(e,"code",type(e).__name__)))
def load(k):
    row=get(dict(file=k+".html",url="https://alfred.stlouisfed.org/series/downloaddata?seid="+k,series=k))
    assert row["status"]=="ok",row["status"]
    days=re.findall(r'<option value="(\d{4}-\d\d-\d\d)">',(root/row["file"]).read_text(encoding="utf8"))
    assert sorted(set(days))==days
    return row,[s for s in days if "2000-01-01"<=s<="2026-12-15"]
def run():
    root.mkdir(exist_ok=True)
    rows=[];batch=[]
    for k in codes.values():
        meta,days=load(k)
        print(k,len(days),days[0],days[-1],flush=True)
        rows.append(meta)
        for i in range(0,len(days),10):
            subset=days[i:i+10]
            row=design(k,subset)
            start=[str((pd.Timestamp(s)-pd.Timedelta(days=526)).date()) for s in subset]
            row["url"]=row["url"].split("&cosd=")[0]+"&cosd="+",".join(start)+"&coed="+",".join(subset)
            batch.append(row)
    with ThreadPoolExecutor(2) as p:
        for i in range(0,len(batch),6):
            done=list(p.map(get,batch[i:i+6]));rows.extend(done)
            out(pd.DataFrame(rows),root/"manifest.csv")
            print(len(rows),sum(r["status"]=="ok" for r in rows),flush=True)
            if any(r["status"] in ["429","403"] for r in done):break
if __name__=="__main__":run()
