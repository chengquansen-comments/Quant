"""Freeze the national summary URL set. Dates come from each original heading in the next step."""
from beige1805 import pd,Path,hashlib,root,catalog,catalog_url,out
from source1805 import links,fetch
from update import put,read
def entries():
    a=catalog()
    a["listed"]=True
    add=pd.DataFrame([dict(code="2025-09",file="2025-09-su.html",url="https://www.minneapolisfed.org/beige-book-reports/2025/2025-09-su",listed=False)])
    a=pd.concat([a,add],ignore_index=True).sort_values("code")
    assert len(a)==240 and a.code.is_unique and a.code.str[:4].nunique()==30 and a.groupby(a.code.str[:4]).size().eq(8).all()
    return a
def run():
    d=Path("r1805");d.mkdir(exist_ok=True)
    sources={k:dict(url=u,sha256=hashlib.sha256((root/k).read_bytes()).hexdigest()) for k,u in
             [("catalog.xml",catalog_url),("minneapolis",links["minneapolis"]),("2025-09-su.html",entries().query("not listed").url.iloc[0])]}
    for key in ("archive","now","faq","paper"):
        sources[key]=dict(url=links[key],initial_http=403)
    f=d/"sources.json"
    if f.exists():assert read(f)==sources
    else:put(f,sources)
    out(entries(),d/"catalog.csv")
if __name__=="__main__":run()
