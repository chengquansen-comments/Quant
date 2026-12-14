from pathlib import Path
import urllib.request,zipfile,hashlib,io,csv,time
from concurrent.futures import ThreadPoolExecutor
assets=["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT"]
months=["2026-10","2026-11"]
days=[f"2026-12-{i:02d}" for i in range(1,13)]
cache=Path(".local/cal55")
def fetch(pair):
    k,stamp=pair
    freq="monthly" if len(stamp)==7 else "daily"
    name=f"{k}-1d-{stamp}.zip"
    path=cache/name
    for i in range(3):
        try:
            if not path.exists():
                url=f"https://data.binance.vision/data/spot/{freq}/klines/{k}/1d/{name}"
                with urllib.request.urlopen(url,timeout=12) as response:
                    b=response.read(500000)
            else:
                b=path.read_bytes()
            with zipfile.ZipFile(io.BytesIO(b)) as f:
                assert len(f.infolist())==1 and f.infolist()[0].file_size<500000
                raw=f.read(f.namelist()[0]).decode("utf8")
            if not path.exists():
                path.write_bytes(b)
            return hashlib.sha256(b).hexdigest(),list(csv.reader(io.StringIO(raw)))
        except Exception as e:
            if getattr(e,"code",None) in [403,404,429,451] or i==2:
                print("missing",name,e,flush=True)
                return None,[]
            time.sleep(2)
def run():
    cache.mkdir(exist_ok=True,parents=True)
    keys=[(k,d) for k in assets for d in months+days]
    with ThreadPoolExecutor(max_workers=3) as pool:
        out=dict(zip(keys,pool.map(fetch,keys)))
    print("verified zip CRC",sum(bool(x[0]) for x in out.values()),"of",len(keys))
    return out
if __name__=="__main__":
    run()
