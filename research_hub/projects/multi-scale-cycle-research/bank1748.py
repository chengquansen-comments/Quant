"""Use the release heading or the older document code, not an assumed month offset."""
from mir1748 import pd,Path,urlopen,re,time,hashlib,ThreadPoolExecutor,root,site,index,out,fetch
def catalog():
    d=index()
    assert len(d)==276 and d.day.is_unique
    d["period"]=pd.period_range("2003-11","2026-10",freq="M").astype(str)[::-1]
    for r in d.itertuples():
        if ":" in r.title:
            assert r.title.lower().endswith(pd.Timestamp(r.period+"-01").strftime("%B %Y").lower())
        else:assert "mir"+r.period.replace("-","")[-4:] in r.url
    d["href"]="https://www.ecb.europa.eu"+d.url.str.split("?").str[0]
    d["file"]=d.period+"."+d.href.str.split(".").str[-1]
    return d[["period","day","href","file"]]
def get(r):
    stamp=fetch(r.file,r.href)
    return dict(period=r.period,day=r.day,file=r.file,href=r.href,status="ok" if len(stamp)==64 else stamp,digest=stamp if len(stamp)==64 else "")
if __name__=="__main__":
    tasks=list(catalog().itertuples())
    rows=[]
    with ThreadPoolExecutor(2) as pool:
        for i in range(0,len(tasks),10):
            results=list(pool.map(get,tasks[i:i+10]))
            rows.extend(results)
            out(pd.DataFrame(rows),root/"status.csv")
            print(len(rows),sum(r["status"]=="ok" for r in rows),flush=True)
            if any("429" in r["status"] for r in results):break
