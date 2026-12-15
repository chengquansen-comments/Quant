"""Chinese official monthly index and immutable release snapshots. No cross-period backfill."""
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor
import hashlib,csv,time,re
root=Path(".local/china790")
base="https://www.stats.gov.cn/sj/zxfb/"
def fetch(pair):
    name,url=pair
    p=root/name
    if not p.exists():
        try:
            with urlopen(url,timeout=24) as f:b=f.read()
            time.sleep(.55)
            if b"<html" not in b[:2000].lower():return "format"
            p.write_bytes(b)
        except Exception as e:return str(getattr(e,"code",type(e).__name__))
    return hashlib.sha256(p.read_bytes()).hexdigest()
def extract(s):
    result=[]
    for li in re.findall(r"(?s)<li\b[^>]*>(.*?)</li>",s):
        cell=re.search(r"""<a class="fl pc_1600"\s+href="([^"]+)"[^>]*title='([^']+)'""",li)
        day=re.search(r"<span>\s*(\d{4}-\d\d-\d\d)\s*</span>",li)
        if not cell or not day:continue
        path,title=cell.groups()
        for kind,fragment in [("PMI","中国采购经理指数运行情况"),("PPI","工业生产者出厂价格"),("CPI","居民消费价格"),("IP","规模以上工业增加值")]:
            if not re.match(r"20\d\d年\d{1,2}(?:—\d{1,2}|-\d{1,2})?月份?(?:全国)?"+fragment,title):continue
            if not path.startswith("./"):continue
            result.append((path.split("/")[-1],urljoin(base,path),day[1],title,kind))
    return result
def download():
    root.mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:
        pages=[("index.html",base)]+[(f"index_{i}.html",base+f"index_{i}.html") for i in range(1,67)]
        sha=list(pool.map(fetch,pages))
        rows=[]
        for (name,u),h in zip(pages,sha):
            if len(h)!=64:print(name,h,flush=True);continue
            rows.extend([r+(name,) for r in extract((root/name).read_text(encoding="utf8"))])
        print(len(rows),len(set(r[0] for r in rows)),flush=True)
        with (root/"registry.csv").open("w",encoding="utf8",newline="") as fp:
            writer=csv.writer(fp)
            writer.writerow(["name","url","posted","title","kind","page","response"])
            for i,(r,v) in enumerate(zip(rows,pool.map(fetch,[a[:2] for a in rows]))):
                writer.writerow([*r,v]);fp.flush()
                if i%40==0:print(i,r[2],v[:12],flush=True)
if __name__=="__main__":download()
