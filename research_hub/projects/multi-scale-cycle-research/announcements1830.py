"""Check the two date conflicts and a sample spanning each year of market scoring."""
from bulletin1828 import feed,root,pd,out,json,hashlib,re
from get1817 import fetch,urljoin,ThreadPoolExecutor
sample="201508 201710 201810 201910 202005 202110 202204 202303 202401".split()
def pages():
    rows=[]
    for j in range(1,16):
        k=f"page{j}.json"
        f=feed/k
        for v in json.loads(f.read_bytes()):
            assert v["Url"].startswith("https://www.chicagofed.org/publications/cfnai/")
            rows.append(dict(page=j,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),month=v["Date"],url=v["Url"]))
    return pd.DataFrame(rows)
def get(r):
    stem="bulletin/"+r.month
    page=fetch((stem+".html",r.url))
    if page["status"]!="ok":return [page]
    s=(root/page["file"]).read_text(encoding="utf8")
    links=re.findall(r'href="([^"]+cfnai[^"]+\.pdf[^"]*)"',s,re.I)
    assert len(links)==1,links
    pdf=fetch((stem+".pdf",urljoin(r.url,links[0])))
    return [page,pdf]
def run():
    d=pages()
    s=d[d.month.isin(sample)]
    assert len(s)==len(sample) and s.month.is_unique
    with ThreadPoolExecutor(2) as p:
        f=pd.DataFrame([r for pair in p.map(get,s.itertuples()) for r in pair])
    out(f,feed/"checks.csv")
    print(f.groupby("status").size())
if __name__=="__main__":run()
