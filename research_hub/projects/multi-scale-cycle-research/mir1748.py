"""Collect original ECB monthly bank interest-rate publications from the public release index."""
from get1331 import pd,Path,urlopen,re,time,hashlib,ThreadPoolExecutor
from turn422 import out
root=Path(".local/mir1748")
site="https://www.ecb.europa.eu/press/stats/mfi/html/index.en.html"
def fetch(k,url):
    p=root/k
    try:
        if not p.exists():
            with urlopen(url,timeout=50) as r:b=r.read(10000000)
            assert b"interest rate" in b.lower() or b.startswith(b"%PDF")
            p.write_bytes(b);time.sleep(1.5)
        return hashlib.sha256(p.read_bytes()).hexdigest()
    except Exception as e:return repr(e)
def index():
    root.mkdir(exist_ok=True)
    print(fetch("index.html",site),flush=True)
    s=(root/"index.html").read_text(encoding="utf8")
    reg=r'<dt isoDate="([^"]+)">.*?</dt>\s*<dd><div class="title"><a href="([^"]+)"[^>]*>([^<]+)</a>'
    return pd.DataFrame(re.findall(reg,s,re.S),columns=["day","url","title"])
if __name__=="__main__":
    d=index()
    print(len(d));print(d.iloc[[0,-1]].to_string(index=False))
