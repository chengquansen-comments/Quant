"""Download and verify public USD-M candles for the historical crypto extension."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
import time
import json
from tools.market import jm8_v11
from .z3_exit_quotes import inp

ROOT=inp.ROOT/'z3-exit-history-inputs_20261219'
MONTHS=[f'{y}-{m:02d}' for y in [2021,2024,2025] for m in range(1,13)
        if (y==2021 and m>=10) or (y==2024 and m>=2) or (y==2025 and m<=9)]
NAMES=[(s+'USDT',d) for d in MONTHS for s in ('BTC','ETH','SOL','HYPE') if s!='HYPE' or d>='2025-07']


def get(url):
    for i in range(4):
        try:
            with urlopen(url,timeout=35) as stream:return stream.read()
        except OSError:
            if i==3:raise
            time.sleep(i+1)


def acquire(pair):
    s,d=pair
    f=ROOT/f'{s}-1m-{d}.zip'
    url=f'https://data.binance.vision/data/futures/um/monthly/klines/{s}/1m/{f.name}'
    chk=ROOT/(f.name+'.CHECKSUM')
    if not chk.exists():chk.write_bytes(get(url+'.CHECKSUM'))
    expected=chk.read_text().split()[0]
    if not f.exists() or sha256(f.read_bytes()).hexdigest()!=expected:
        content=get(url)
        assert sha256(content).hexdigest()==expected
        f.write_bytes(content)
    return dict(url=url,sha256=expected)


if __name__=='__main__':
    ROOT.mkdir(exist_ok=True)
    with ThreadPoolExecutor(6) as pool:log=list(pool.map(acquire,NAMES))
    jm8_v11.write_frozen(ROOT/'receipts.json',log)
    print('verified',len(log))

