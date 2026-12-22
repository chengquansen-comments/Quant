"""Public archive and REST tail for the L1 historical shadow replay."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zipfile import ZipFile
import json, time, requests

CACHE=Path('data/local/lead_zh_20261223/l1_inputs')
OTHERS=['BNB','XRP','DOGE','ADA','AVAX','LINK','LTC','TRX']
LEAD=['ZEC','HYPE']
CUT=int(datetime(2026,12,22,tzinfo=timezone.utc).timestamp()*1000)
END=CUT+22*3600000


def jobs():
    for ticker in LEAD:
        s=ticker+'USDT'
        for n in range(60):
            d=date(2026,10,23)+timedelta(days=n)
            yield f'daily/metrics/{s}/{s}-metrics-{d}.zip'
    for ticker in OTHERS:
        s=ticker+'USDT'
        for m in ('10','11'):
            yield f'monthly/klines/{s}/5m/{s}-5m-2026-{m}.zip'
        for n in range(1,22):
            yield f'daily/klines/{s}/5m/{s}-5m-2026-12-{n:02}.zip'


def fetch(key):
    path=CACHE/key.split('/')[-1]
    if path.exists():
        return
    for i in range(3):
        try:
            r=requests.get('https://data.binance.vision/data/futures/um/'+key,timeout=(10,18))
            if r.status_code in (418,429):
                raise SystemExit('public archive rate limit')
            r.raise_for_status()
            from io import BytesIO
            with ZipFile(BytesIO(r.content)) as z:
                assert z.testzip() is None and len(z.namelist())==1
            path.write_bytes(r.content)
            return
        except Exception as exc:
            if i==2:
                print('failed',key,str(exc)[:140],flush=True)
            time.sleep(i+1)


def tail():
    for ticker in LEAD+OTHERS:
        out=CACHE/(ticker+'-tail.json')
        if out.exists():
            continue
        params=dict(symbol=ticker+'USDT',startTime=CUT,endTime=END-1,limit=500)
        if ticker in LEAD:
            url='https://fapi.binance.com/futures/data/openInterestHist'
            params.update(period='5m')
        else:
            url='https://fapi.binance.com/fapi/v1/klines'
            params.update(interval='5m')
        time.sleep(1.25)
        r=requests.get(url,params=params,timeout=20)
        r.raise_for_status()
        a=r.json()
        assert a and len(a)<=264
        out.write_bytes(r.content)
        print(ticker,len(a),flush=True)



def earlier_jobs():
    for s in LEAD:
        for i in range(60):
            d=date(2026,8,24)+timedelta(days=i)
            yield f'daily/metrics/{s}USDT/{s}USDT-metrics-{d}.zip'
    for m in ('08','09','10'):
        for s in LEAD+['BTC','ETH','SOL']+OTHERS:
            if s in OTHERS and m=='10':
                continue
            period='5m' if s in OTHERS else '1m'
            yield f'monthly/klines/{s}USDT/{period}/{s}USDT-{period}-2026-{m}.zip'
        for s in ('BTC','ETH','SOL'):
            yield f'monthly/fundingRate/{s}USDT/{s}USDT-fundingRate-2026-{m}.zip'
            yield f'monthly/markPriceKlines/{s}USDT/1m/{s}USDT-1m-{m}-mark.zip'


def early_fetch(k):
    if k.endswith('-mark.zip'):
        path=CACHE/k.split('/')[-1]
        if not path.exists():
            url='https://data.binance.vision/data/futures/um/'+k.replace('-mark.zip','.zip').replace('USDT-1m-','USDT-1m-2026-')
            r=requests.get(url,timeout=24)
            r.raise_for_status()
            path.write_bytes(r.content)
    else:
        fetch(k)

if __name__=='__main__':
    CACHE.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(5) as pool:
        work=list(jobs())+list(earlier_jobs())
        for i in range(0,len(work),5):
            list(pool.map(early_fetch,work[i:i+5]))
    tail()
