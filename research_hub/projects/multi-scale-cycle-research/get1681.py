"""ECB Monetary developments. Keep releases separate from live databases and other ECB surveys."""
from get1331 import pd,Path,hashlib,urlopen,ThreadPoolExecutor,time,re
root=Path(".local/monetary1681")
base="https://www.ecb.europa.eu/press/stats/md/html/"
index=base+"index.en.html"
def fetch(url,p):
    try:
        if not p.exists():
            with urlopen(url,timeout=50) as f:data=f.read(7000000)
            assert b"monetary" in data.lower() or data.startswith(b"%PDF")
            p.write_bytes(data)
        return hashlib.sha256(p.read_bytes()).hexdigest()
    except Exception as e:return str(e)
if __name__=="__main__":
    root.mkdir(exist_ok=True)
    print(fetch(index,root/"index.html"))
    print(fetch(base+"ecb.md2610~4bad1d63b5.en.html",root/"2026-10.html"))
