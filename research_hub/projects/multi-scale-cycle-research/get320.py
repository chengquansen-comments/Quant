from score313 import ASSETS,DAY,datetime,timezone,mature,sha256,Path,require
from concurrent.futures import ThreadPoolExecutor
import urllib.request
folder=Path(".local/hours194")
def fetch(name):
    p=folder/name
    for ext in [".CHECKSUM",""]:
        path=folder/(name+ext)
        if path.exists():continue
        sym,span,_=name.split("-",2)
        url=f"https://data.binance.vision/data/futures/um/daily/markPriceKlines/{sym}/{span}/{name}{ext}"
        with urllib.request.urlopen(url,timeout=20) as r:
            b=r.read(3000000)
        if ext:require(len(b.split()[0])==64 and b.split()[1].decode()==name,"metadata")
        else:require(sha256(b).hexdigest()==Path(str(p)+".CHECKSUM").read_text().split()[0],"digest")
        path.write_bytes(b)
    return name
if __name__=="__main__":
    mature(datetime.now(timezone.utc))
    with ThreadPoolExecutor(2) as pool:
        tasks=[pool.submit(fetch,f"{k}-{t}-{DAY}.zip") for k in ASSETS for t in ("1m","1d")]
        for x in tasks:
            try:print(x.result(),flush=True)
            except Exception as e:print(type(e).__name__,str(e)[:80])
