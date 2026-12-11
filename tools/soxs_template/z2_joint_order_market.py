"""Collect and hash the covered public minute prints for the Z2 execution replay."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from time import sleep
from urllib.parse import urlencode
from urllib.request import urlopen

from tools.market import jm8_v11

from . import z2_bottom_entry_through_latest as official
from . import z2_joint_order_v7_inputs as v7

RUN=v7.RUN
SYMBOLS=('BTCUSDT','ETHUSDT','SOLUSDT','HYPEUSDT','SOXLUSDT','SOXSUSDT','SPYUSDT')
MINUTE=60_000
START=official.x.r.closes(v7.FIRST)
END=official.x.r.closes(official.LAST)+official.HOUR


def get(path, parameters):
    url='https://fapi.binance.com/fapi/v1/'+path+'?'+urlencode(parameters)
    for attempt in range(3):
        try:
            with urlopen(url,timeout=20) as response:
                payload=response.read()
            return json.loads(payload),dict(url=url,sha256=sha256(payload).hexdigest())
        except (OSError,ValueError):
            if attempt==2:
                raise
            sleep(1.+attempt)


def load(job):
    symbol,begin,end=job
    rows,receipt=get('klines',dict(symbol=symbol,interval='1m',startTime=begin,endTime=end-1,limit=1500))
    stamps=list(range(begin,end,MINUTE))
    if [int(k[0]) for k in rows]!=stamps or any(k[6]+1!=k[0]+MINUTE for k in rows):
        raise ValueError(f'{symbol} 分钟数据断层 {begin} {end}')
    out=[]
    for t,o,h,l,c,vol,_,_,_,buy,*_ in rows:
        a,b,d,e,v,q=map(float,(o,h,l,c,vol,buy))
        assert 0.<d<=min(a,e)<=max(a,e)<=b and 0.<=q<=v+1e-10
        out.append([t,a,b,d,e,v,min(v,q)])
    return symbol,begin,out,receipt


def run():
    tick_data,proof=get('exchangeInfo',{})
    specs={r['symbol']:{f['filterType']:f for f in r['filters']} for r in tick_data['symbols'] if r['symbol'] in SYMBOLS}
    assert len(specs)==len(SYMBOLS)
    size=1500*MINUTE
    agenda=[(s,t,min(t+size,END)) for s in SYMBOLS for t in range(START,END,size)]
    series={s:[] for s in SYMBOLS}; ledger=[]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for s,t,rows,receipt in pool.map(load,agenda):
            series[s].extend(rows)
            ledger.append(dict(symbol=s,begin=t,count=len(rows),**receipt))
            if len(ledger)%20==0:
                print('已验证分钟行情页',len(ledger),'／',len(agenda),flush=True)
    RUN.mkdir(parents=True,exist_ok=True)
    jm8_v11.write_frozen(RUN/'minute_tape.json',dict(start=START,end=END,prices=series,filters=specs,
                         filters_receipt=proof,receipts=ledger))


if __name__=='__main__':
    run()
