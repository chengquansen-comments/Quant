"""Local copy only of PMMS via FRED."""
from pathlib import Path
import urllib.request,hashlib
from update import read,put
path=Path(".local/MORTGAGE30US711.csv")
url="https://fred.stlouisfed.org/graph/fredgraph.csv?id=MORTGAGE30US"
def check(download=False):
    if download and not path.exists():
        content=urllib.request.urlopen(url,timeout=25).read()
        assert b"MORTGAGE30US" in content[:80]
        path.write_bytes(content)
    r=dict(url=url,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),edition="2026-12-16",redistribute=False)
    record=Path("r711/source.json")
    if download and not record.exists():
        record.parent.mkdir(exist_ok=True)
        put(record,r)
    assert r==read(record)
if __name__=="__main__":check(True)
