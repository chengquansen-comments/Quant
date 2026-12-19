"""Verify the five missing SOL archive dates separately before running."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from .z3_calendar_inputs import ROOT,fetch,p

def repair(day):
    f=ROOT/f'SOLUSDT-1m-{day}.zip'
    url='https://data.binance.vision/data/futures/um/daily/klines/SOLUSDT/1m/'+f.name
    expected=fetch(url+'.CHECKSUM').decode().split()[0]
    data=fetch(url)
    assert sha256(data).hexdigest()==expected
    f.write_bytes(data)
    return dict(url=url,sha256=expected)


if __name__=='__main__':
    with ThreadPoolExecutor(5) as pool:
        rows=list(pool.map(repair,['2022-02-26','2022-02-27','2022-02-28','2022-04-01','2022-04-02']))
    p.jm8_v11.write_frozen(ROOT/'supplement.json',rows)

