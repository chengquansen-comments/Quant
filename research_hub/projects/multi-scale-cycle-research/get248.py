from get246 import Path,hashlib,urllib,concurrent,starts
import pandas as pd
folder=Path(".local/month248")
names=["SOLUSDT","HYPEUSDT"]
def files():
    for k in names:
        for m in pd.period_range(starts[k],"2026-09",freq="M"):
            yield k,f"{k}-fundingRate-{m}.zip"
def pull(p):
    k,name=p
    url="https://data.binance.vision/data/futures/um/monthly/fundingRate/"+k+"/"+name
    try:
        for ext in [".CHECKSUM",""]:
            target=folder/(name+ext)
            if not target.exists():
                with urllib.request.urlopen(url+ext,timeout=18) as r:b=r.read()
                if ext:
                    assert len(b.split()[0])==64
                else:assert hashlib.sha256(b).hexdigest()==(folder/(name+".CHECKSUM")).read_text().split()[0]
                target.write_bytes(b)
        return True
    except Exception as e:
        print(name,type(e).__name__,str(e)[:70],flush=True)
        return False
if __name__=="__main__":
    folder.mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:ok=list(pool.map(pull,files()))
    print(sum(ok),len(ok))
