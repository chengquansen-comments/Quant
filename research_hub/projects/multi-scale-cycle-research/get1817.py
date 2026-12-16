"""Chicago Fed official real-time national activity history. Cache public sources."""
from get1273 import pd,Path,urlopen,hashlib,ThreadPoolExecutor,time
from turn422 import out
import re,json
from urllib.parse import urljoin
root=Path(".local/activity1817")
base="https://www.chicagofed.org/research/data/cfnai/"
urls={k+".html":base+k for k in ("historical-data","current-data","past-releases")}
def fetch(item):
    k,u=item;dest=root/k
    try:
        if not dest.exists():
            with urlopen(u,timeout=55) as f:b=f.read(40000000)
            assert len(b)>100 and len(b)<40000000
            dest.write_bytes(b);time.sleep(.75)
        return dict(file=k,url=u,status="ok",sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
    except Exception as e:return dict(file=k,url=u,status=repr(e))
def get():
    root.mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:
        for v in pool.map(fetch,urls.items()):print(v["file"],v["status"])
if __name__=="__main__":get()
