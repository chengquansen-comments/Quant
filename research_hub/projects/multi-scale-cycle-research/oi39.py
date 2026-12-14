"""Finite public archive retrieval, no accounts and no persistent process."""
import csv,datetime as dt,io,hashlib,json,time,zipfile,urllib.request,urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
cache=Path(".local/oi39")
base="https://data.binance.vision/data/futures/um/daily/metrics/BTCUSDT/"
def get(date):
    key=str(date)
    file=cache/(key+".zip")
    for i in range(2):
        try:
            if file.exists():
                data=file.read_bytes()
            else:
                with urllib.request.urlopen(base+f"BTCUSDT-metrics-{key}.zip",timeout=10) as r:
                    data=r.read(1024*1024)
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                assert len(archive.infolist())==1 and archive.infolist()[0].file_size<1000000
                raw=archive.read(archive.namelist()[0])
            rows=list(csv.DictReader(io.StringIO(raw.decode("utf8"))))
            assert all(x["symbol"]=="BTCUSDT" for x in rows)
            if not file.exists():
                file.write_bytes(data)
            slots=[x["create_time"] for x in rows]
            valid=[x for x in rows if x["create_time"]==key+" 23:55:00"]
            value=float(valid[0]["sum_open_interest"]) if len(valid)==1 and valid[0]["sum_open_interest"] else None
            return dict(day=key,sha=hashlib.sha256(data).hexdigest(),n=len(rows),ordered=slots==sorted(slots),
                distinct=len(set(slots)),valid=bool(value and value>0),oi=value)
        except Exception as e:
            if getattr(e,"code",None) in [403,404,429,451] or i==1:
                return dict(day=key,error=str(e)[:90],valid=False)
            time.sleep(1)
def gather():
    cache.mkdir(parents=True,exist_ok=True)
    end=dt.date(2026,10,14)
    dates=[end-i*dt.timedelta(weeks=1) for i in reversed(range(252))]
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=[]
        for r in pool.map(get,dates):
            rows.append(r)
            if len(rows)%25==0:
                print(len(rows),sum(x["valid"] for x in rows),flush=True)
    (cache/"index.json").write_text(json.dumps(rows,indent=2),encoding="utf8")
if __name__=="__main__":
    gather()
