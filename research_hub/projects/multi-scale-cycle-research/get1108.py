"""Spot interval data, local cache only. Reuse the R223/R270 sources with published checksums."""
from pathlib import Path
import pandas as pd
import time,urllib.request,hashlib,csv
from concurrent.futures import ThreadPoolExecutor
root=Path(".local/spot1108")
paths=[Path(".local/spot223"),Path(".local/spot270"),root]
def filenames(sym,m):
    name=f"{sym}-5m-{m}.zip"
    url="https://data.binance.vision/data/spot/monthly/klines/"+sym+"/5m/"+name
    return name,url
def load(sym,m):
    name,url=filenames(sym,m)
    for r in paths:
        if (r/name).exists() and (r/(name+".CHECKSUM")).exists():break
    digest,actual=(r/(name+".CHECKSUM")).read_text().split()
    raw=(r/name).read_bytes()
    assert actual==name and hashlib.sha256(raw).hexdigest()==digest
    return raw,digest
def fetch(x):
    sym,m=x
    try:load(sym,m);return "ok"
    except FileNotFoundError:pass
    name,url=filenames(sym,m)
    for suffix in [".CHECKSUM",""]:
        f=root/(name+suffix)
        if f.exists():continue
        try:
            with urllib.request.urlopen(url+suffix,timeout=20) as reply:b=reply.read(3000000)
            if suffix and len(b.split()[0])!=64:return "invalid_checksum"
            if not suffix and not b.startswith(b"PK"):return "invalid_archive"
            f.write_bytes(b)
            time.sleep(.35)
        except Exception as e:return str(getattr(e,"code",type(e).__name__))
    load(sym,m)
    return "ok"
def run():
    root.mkdir(exist_ok=True)
    locked=Path("r1108/inputs.csv")
    if locked.exists():
        for v in pd.read_csv(locked).itertuples():
            if v.status=="ok":
                assert fetch((v.symbol,v.month))=="ok" and load(v.symbol,v.month)[1]==v.sha256
        return
    jobs=[(sym,str(m)) for m in reversed(pd.period_range("2017-08","2026-11",freq="M")) for sym in ["BTCUSDT","ETHUSDT"]]
    with ThreadPoolExecutor(2) as pool,open(root/"progress.csv","w",newline="") as stream:
        w=csv.writer(stream);w.writerow(["symbol","month","url","initial","status","sha256"])
        for job,first in zip(jobs,pool.map(fetch,jobs)):
            status=first if first in ["ok","403","404","429","451"] else fetch(job)
            w.writerow([*job,filenames(*job)[1],first,status,load(*job)[1] if status=="ok" else ""])
            stream.flush()
    print(pd.read_csv(root/"progress.csv").status.value_counts())
if __name__=="__main__":run()
