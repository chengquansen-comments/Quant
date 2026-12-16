"""ECB public monthly archive. Store each original in the local cache only."""
from get1681 import *
from turn422 import out
def schedule():
    s=(root/"index.html").read_text(encoding="utf8")
    reg=r'<dt isoDate="([^"]+)">.*?</dt>\s*<dd><div class="title"><a href="([^"]+)"[^>]*>([^<]+)</a>'
    a=pd.DataFrame(re.findall(reg,s,re.S),columns=["day","url","title"])
    d=a[a.title.str.contains('monetary developments',case=False)&~a.title.str.contains('annex|table|correction',case=False)].copy()
    d["m"]=d.url.str.extract(r"m[db](\d{4})")
    d.loc[d.url.str.contains("m3release.pdf",regex=False),"m"]="1001"
    months=pd.period_range("1998-11","2026-10",freq="M")
    assert len(d)==len(months) and d.m.is_unique and set(months.strftime("%y%m"))==set(d.m)
    d["period"]=d.m.map(dict(zip(months.strftime("%y%m"),months.astype(str))))
    d["href"]="https://www.ecb.europa.eu"+d.url.str.split("?").str[0]
    d["file"]=d.period+"."+d.href.str.split(".").str[-1]
    return d[["period","day","file","href"]].sort_values("period",ascending=False)
def get(r):
    p=root/r.file
    cached=p.exists()
    result=fetch(r.href,p)
    if not cached:time.sleep(1.2)
    return dict(period=r.period,day=r.day,file=r.file,href=r.href,status="ok" if p.exists() else result,sha256=result if p.exists() else "")
def run():
    items=list(schedule().itertuples())
    results=[]
    with ThreadPoolExecutor(2) as pool:
        for i in range(0,len(items),16):
            batch=list(pool.map(get,items[i:i+16]))
            results+=batch
            out(pd.DataFrame(results),root/"progress.csv")
            print(len(results),sum(r["status"]=="ok" for r in results),flush=True)
            if any("429" in r["status"] for r in batch):break
if __name__=="__main__":run()
