"""Public candles used only for the Z8.R10 historical extension."""
import datetime as dt
import json, time, threading, hashlib, calendar
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tools.data_center.storage import atomic_write

ROOT=Path(__file__).resolve().parents[2]
HOME=ROOT/'data/local/soxs_template/research'
RAW=HOME/'z8-r10-market_20261229'
BTC=ROOT/'data/local/market_research/aiyuan_btc_cycle_aligned_inputs/hourly'
START=dt.datetime(2016,5,25,20,tzinfo=dt.timezone.utc)
END=dt.datetime(2021,10,13,20,tzinfo=dt.timezone.utc)
URL='https://api.exchange.coinbase.com/products/ETH-USD/candles?'
lock=threading.Lock()
slot=0.
def page(start):
    global slot
    end=min(start+dt.timedelta(days=12),END)
    q=URL+urlencode(dict(start=start.isoformat(),end=end.isoformat(),granularity=3600))
    p=RAW/'ETH'/(str(start.date())+'.json')
    if not p.exists():
        for i in range(5):
            try:
                with lock:
                    time.sleep(max(0.,slot-time.monotonic()))
                    slot=time.monotonic()+.31
                with urlopen(Request(q,headers={'User-Agent':'Mozilla/5.0'}),timeout=16)as r:b=r.read()
                a=json.loads(b)
                assert isinstance(a,list) and len(a)>0 and all(len(x)==6 and x[0]%3600==0 for x in a)
                atomic_write(p,b)
                break
            except Exception:
                if i==4:raise
                time.sleep(2**i)
    return (p.name,q,hashlib.sha256(p.read_bytes()).hexdigest())
def fetch():
    (RAW/'ETH').mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(5) as pool:
        pages=list(pool.map(page,[START+dt.timedelta(days=i)for i in range(0,(END-START).days,12)]))
    z=json.dumps(pages,indent=1).encode()
    p=RAW/'ETH.json'
    if not p.exists():atomic_write(p,z)
    assert p.read_bytes()==z
    print('ETH',len(pages))
if __name__=='__main__':fetch()
