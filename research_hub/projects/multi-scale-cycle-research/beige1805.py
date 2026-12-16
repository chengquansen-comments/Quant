"""National summaries only. Retrieve public URLs from the published Minneapolis Fed sitemap."""
from source1805 import root,fetch,pd,Path,hashlib,time,urlopen
from concurrent.futures import ThreadPoolExecutor
from turn422 import out
import re
catalog_url="https://www.minneapolisfed.org/sitemap.xml"
def catalog():
    path=root/"catalog.xml"
    if not path.exists():
        with urlopen(catalog_url,timeout=50) as f:b=f.read(12000000)
        assert b"beige-book-reports" in b
        path.write_bytes(b)
    rows=[]
    for url in re.findall(r"<loc>(.*?)</loc>",path.read_text(encoding="utf8")):
        if "/beige-book-reports/" not in url or not url.endswith(("-su","-national-summary")):continue
        k=url.split("/")[-1]
        if not ("1997"<=k[:4]<="2026"):continue
        assert re.fullmatch(r"\d{4}-\d\d-(?:su|national-summary)",k),k
        rows.append(dict(code=k[:7],file=k+".html",url=url.replace("https://minneapolisfed.org/","https://www.minneapolisfed.org/")))
    a=pd.DataFrame(rows).sort_values("code",ascending=False)
    assert a.code.is_unique
    return a
def one(r):
    status=fetch(r.file,r.url)
    return dict(code=r.code,file=r.file,url=r.url,status="ok" if len(status)==64 else status,
                sha256=status if len(status)==64 else "")
def run():
    root.mkdir(exist_ok=True)
    todo=list(catalog().itertuples())
    rows=[]
    with ThreadPoolExecutor(2) as pool:
        for i in range(0,len(todo),12):
            block=list(pool.map(one,todo[i:i+12]))
            rows.extend(block)
            out(pd.DataFrame(rows),root/"retrieval.csv")
            print(len(rows),sum(r["status"]=="ok" for r in rows),flush=True)
            if any(r["status"]=="429" for r in block):break
if __name__=="__main__":run()
