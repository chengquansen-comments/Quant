"""H.10 spot prices. Research-only archive. See design722.md."""
from pathlib import Path
from update import read,put
from urllib.request import urlopen
import hashlib
fx={"JPY":"DEXJPUS","CAD":"DEXCAUS","GBP":"DEXUSUK","CHF":"DEXSZUS"}
root=Path(".local/h10722")
def sources(download=False):
    root.mkdir(exist_ok=True)
    manifest={}
    for name,k in fx.items():
        p=root/(k+".csv")
        u="https://fred.stlouisfed.org/graph/fredgraph.csv?id="+k
        if download and not p.exists():
            raw=urlopen(u,timeout=45).read()
            assert k.encode() in raw[:80]
            p.write_bytes(raw)
        manifest[name]=dict(file=p.name,url=u,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    dest=Path("r722/h10.json")
    if download and not dest.exists():
        dest.parent.mkdir(exist_ok=True)
        put(dest,manifest)
    assert read(dest)==manifest
if __name__=="__main__":sources(True)
