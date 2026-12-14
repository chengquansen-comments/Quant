from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib,json,io,zipfile,urllib.request
import pandas as pd
import numpy as np
from archives55 import run,assets
from extend56 import crosscheck
from signals21 import write

def fetch(item):
    provider,k=item
    key=k[:-4]
    if provider=="kraken":
        name="XBT" if key=="BTC" else key
        url=f"https://api.kraken.com/0/public/OHLC?pair={name}USD&interval=1440"
    elif provider=="bitstamp":
        url="https://www.bitstamp.net/api/v2/ohlc/btcusd/?step=86400&limit=90"
    else:
        url=f"https://data.binance.vision/data/spot/monthly/klines/{k}/1h/{k}-1h-2026-11.zip"
    file=Path(".local",provider+("" if key=="BTC" else key)+"58.bin")
    for attempt in range(3):
        if file.exists():
            break
        try:
            with urllib.request.urlopen(url,timeout=15) as r:
                file.write_bytes(r.read())
        except Exception as e:
            if attempt==2:
                return str(e)
    b=file.read_bytes()
    if provider=="binance":
        with zipfile.ZipFile(io.BytesIO(b)) as archive:
            m=pd.read_csv(io.BytesIO(archive.read(archive.namelist()[0])),header=None)
        m.index=pd.to_datetime(m[0],unit="us")
        assert m.index.equals(pd.date_range("2026-11-01",periods=720,freq="h"))
        z=m.resample("D").agg({2:"max",3:"min",4:"last"})
        z.columns=["high","low","close"]
        return z,hashlib.sha256(b).hexdigest()
    obj=json.loads(b)
    if provider=="kraken":
        if obj["error"]:
            return str(obj["error"])
        table=next(obj["result"][t] for t in obj["result"] if t!="last")
        z=pd.DataFrame(table).rename(columns={0:"timestamp",2:"high",3:"low",4:"close"})
    else:
        z=pd.DataFrame(obj["data"]["ohlc"])
    z.index=pd.to_datetime(z.timestamp.astype(int),unit="s")
    z=z.loc["2026-10-22":"2026-12-12",["high","low","close"]].astype(float)
    if not z.index.equals(pd.date_range("2026-10-22","2026-12-12")):
        return "incomplete"
    return z,hashlib.sha256(z.to_csv(lineterminator="\n").encode()).hexdigest()
def calculate():
    rows=[]
    daily=crosscheck(run())
    keys=[(provider,k) for provider in ("binance","kraken") for k in assets]+[("bitstamp","BTCUSDT")]
    with ThreadPoolExecutor(max_workers=3) as t:
        for (provider,k),data in zip(keys,t.map(fetch,keys)):
            entry=dict(provider=provider,asset=k)
            if isinstance(data,str):
                rows.append(dict(**entry,status=data))
                continue
            z,sha=data
            w=daily[daily.asset==k].set_index("day").loc[z.index,z.columns]
            if provider=="binance":
                assert np.max(np.abs(w.values-z.values))<1e-8
            x=np.log(z.high/z.low)
            ref=np.log(w.high/w.low)
            rows.append(dict(**entry,status="ok",n=len(x),corr=x.corr(ref),nov14_logrange=x["2026-11-14"],
                rank=int(x.rank(ascending=False,method="min")["2026-11-14"]),sha=sha))
    a=pd.DataFrame(rows)
    print(a.drop(columns="sha").to_string(index=False))
    Path("r58").mkdir(exist_ok=True)
    dst=Path("r58/venues.csv")
    if dst.exists():
        old=pd.read_csv(dst)
        assert (old.sha.isna() | (old.sha==a.sha)).all()
    write(a,dst)
if __name__=="__main__":
    calculate()
