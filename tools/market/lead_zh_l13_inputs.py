"""Public archives for L1.3; no API keys or authenticated endpoints."""
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile
from pathlib import Path
from datetime import datetime,timedelta,timezone
import io,requests,time
from .lead_zh_l1_inputs import CACHE as OLD, OTHERS, LEAD
from .lead_zh_fetch import ms

POOL=LEAD+OTHERS
BASKET=['BTC','ETH','SOL']
CACHE=OLD.with_name('l13_inputs')
START=ms('2026-04-26')
END=ms('2026-12-22')
M=(END-START)//60000
assert M==240*1440


def local(key):
    name=key.split('/')[-1]
    if 'markPriceKlines' in key:
        name='mark-'+name
    if (OLD/name).exists():
        return OLD/name
    return CACHE/name


def get(key):
    out=local(key)
    if out.is_file():
        return
    for n in range(3):
        try:
            r=requests.get('https://data.binance.vision/data/futures/um/'+key,timeout=(9,30))
            if r.status_code in (418,429):
                raise SystemExit('archive limit')
            r.raise_for_status()
            with ZipFile(io.BytesIO(r.content)) as z:
                assert z.testzip() is None and len(z.namelist())==1
            out.write_bytes(r.content)
            return
        except Exception as err:
            if n==2:
                print('missing',key,str(err)[:100],flush=True)
            time.sleep(n+1)


def collect(keys):
    CACHE.mkdir(parents=True,exist_ok=True)
    keys=sorted(set(keys))
    needed=[k for k in keys if not local(k).is_file()]
    print('need',len(needed),'of',len(keys),flush=True)
    with ThreadPoolExecutor(5) as ex:
        for i in range(0,len(needed),5):
            list(ex.map(get,needed[i:i+5]))
    missing=[k for k in keys if not local(k).exists()]
    if missing:
        raise ValueError(missing[:4])


def bars(s):
    sym=s+'USDT'
    period='5m' if s in POOL else '1m'
    for m in range(4,12):
        yield f'monthly/klines/{sym}/{period}/{sym}-{period}-2026-{m:02}.zip'
    for d in range(1,22):
        yield f'daily/klines/{sym}/{period}/{sym}-{period}-2026-12-{d:02}.zip'


def rates(s):
    for m in range(4,11):
        yield f'monthly/fundingRate/{s}USDT/{s}USDT-fundingRate-2026-{m:02}.zip'
        yield f'monthly/markPriceKlines/{s}USDT/1m/{s}USDT-1m-2026-{m:02}.zip'


def metrics(s,stamp):
    day=datetime.fromtimestamp(stamp/1000,timezone.utc).date()
    return f'daily/metrics/{s}USDT/{s}USDT-metrics-{day}.zip'


def june(s):
    return f'daily/markPriceKlines/{s}USDT/1m/{s}USDT-1m-2026-06-29.zip'


if __name__=='__main__':
    collect(k for s in POOL for k in bars(s))
    collect(k for s in BASKET for k in list(bars(s))+list(rates(s)))
    collect(june(s) for s in BASKET)
