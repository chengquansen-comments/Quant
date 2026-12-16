"""Published ECB annexes, distinct from today's consolidated series."""
from report1486 import pd,root,Path,out,ThreadPoolExecutor,urls,fetch,urljoin,re,hashlib
def plan():
    html=(root/"history.html").read_text(encoding="utf8")
    found=re.findall(r'<dt isoDate="([^"]+)".*?<dd>.*?<div class="title"><a href="([^"]+)"[^>]*>(.*?)</a>',html,re.S)
    items=[]
    for day,path,text in found:
        m=re.search(r'annex(\d{4}q[1-4])',path)
        if not m:continue
        q=pd.Period(m[1],freq="Q")
        items.append(dict(period=str(q+1),economic=str(q),listed=day,kind="pdf",url=urljoin(urls["history.html"],path),file=str(q)+"-annex.pdf"))
    assert len(items)==33
    return items
def run():
    target=Path("r1487/annexes.csv")
    if target.exists():
        for q in pd.read_csv(target).to_dict("records"):
            if q["status"]=="ok":assert fetch(q)["sha256"]==q["sha256"]
        return
    records=[]
    for q in plan():
        r=fetch(q);records.append(r)
        if len(records)%6==1:print(q["period"],r["status"],r["size"],flush=True)
        if len(records)>=3 and all(s["status"]!="ok" for s in records[-3:]):raise RuntimeError("archive unavailable")
    out(pd.DataFrame(records),target)
if __name__=="__main__":run()
