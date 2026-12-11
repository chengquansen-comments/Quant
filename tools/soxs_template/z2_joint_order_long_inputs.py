"""Collect the longer native execution window and retain public archive checksums."""

from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
from csv import reader
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPException
from io import TextIOWrapper
from time import sleep
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np

from tools.market import jm8_v11
from . import z2_joint_order_replay as joint
from .backtest_catalog import read_json

x,e=joint.x,joint.e
FIRST='2026-07-29'
RUN=joint.RUN.parent/'z2-joint-order-long_20261211'
BASE='https://data.binance.vision/data/futures/um/monthly'
START=x.r.closes(FIRST)
BOUNDARY=joint.feed.START
END=joint.feed.END
V7_BOUNDARY=x.PH.F.schedule('2026-11-25','2026-11-25')['2026-11-25'][1]
MINUTE=joint.MINUTE
SYMBOLS=joint.feed.SYMBOLS
SEMI=SYMBOLS[-3:]


def fetch(uri):
    for i in range(4):
        try:
            with urlopen(uri,timeout=35) as response:
                return response.read()
        except (OSError,HTTPException):
            if i==3:
                raise
            sleep(i+1.)


def acquire(item):
    symbol,kind,month=item
    key=f'{symbol}-1m-2026-{month:02d}.zip'
    uri=f'{BASE}/{kind}/{symbol}/1m/{key}'
    expected=fetch(uri+'.CHECKSUM').decode().split()[0].lower()
    file=RUN/'public_archive'/f'{kind}-{key}'
    if not file.is_file() or sha256(file.read_bytes()).hexdigest()!=expected:
        content=fetch(uri)
        if sha256(content).hexdigest()!=expected:
            raise ValueError(f'{key} archive checksum mismatch')
        file.write_bytes(content)
    return symbol,kind,month,file,dict(url=uri,sha256=expected)


def rows(file):
    with ZipFile(file) as archive:
        names=archive.namelist()
        if len(names)!=1:
            raise ValueError(f'Unrecognized archive {file}')
        with TextIOWrapper(archive.open(names[0]),encoding='utf-8-sig') as stream:
            for row in reader(stream):
                if row[0]!='open_time':
                    yield row


def load_funding(symbol):
    rows=[]; receipts=[]
    begin=START
    while begin<V7_BOUNDARY:
        end=min(begin+10*24*60*MINUTE,V7_BOUNDARY)
        batch,proof=joint.feed.get('fundingRate',dict(symbol=symbol,startTime=begin,endTime=end-1,limit=1000))
        assert len(batch)<1000 and all(f['symbol']==symbol and begin<=int(f['fundingTime'])<end for f in batch)
        rows.extend(batch)
        receipts.append(proof)
        begin=end
    assert len({int(f['fundingTime']) for f in rows})==len(rows)
    return symbol,rows,receipts


def run():
    (RUN/'public_archive').mkdir(parents=True,exist_ok=True)
    jobs=[(s,k,m) for k,universe in (('klines',SYMBOLS),('markPriceKlines',SEMI)) for s in universe for m in range(7,12)]
    with ThreadPoolExecutor(max_workers=10) as pool:
        files=list(pool.map(acquire,jobs))
        funds=list(pool.map(load_funding,SEMI))
    new=read_json(joint.DATA/'minute_tape.json')
    assert (new['start'],new['end'])==(BOUNDARY,END)
    size=(END-START)//MINUTE
    arrays={s:np.full((size,6),np.nan) for s in SYMBOLS}
    windows=x.PH.F.schedule(FIRST,e.LAST)
    marks_at={t for q in windows.values() for t in q if t<=V7_BOUNDARY}
    marks={s:{} for s in SEMI}
    for symbol,kind,month,file,_ in files:
        begin=int(datetime(2026,month,1,tzinfo=timezone.utc).timestamp()*1000)
        finish=begin+monthrange(2026,month)[1]*24*60*MINUTE
        seen=set()
        for row in rows(file):
            t=int(row[0])
            if not begin<=t<finish or t%MINUTE or int(row[6])+1!=t+MINUTE or t in seen:
                raise ValueError(f'invalid timestamp {file}/{t}')
            seen.add(t)
            if kind=='markPriceKlines':
                if t+MINUTE in marks_at:
                    marks[symbol][t+MINUTE]=float(row[4])
            elif START<=t<BOUNDARY:
                o,h,l,c,v,b=map(float,[*row[1:6],row[9]])
                if not 0.<l<=min(o,c)<=max(o,c)<=h or not 0.<=b<=v+1e-8:
                    raise ValueError(f'invalid price/size {file}/{t}')
                arrays[symbol][(t-START)//MINUTE]=o,h,l,c,v,min(b,v)
            elif BOUNDARY<=t<END and (t-BOUNDARY)//MINUTE<len(new['prices'][symbol]):
                # The downloaded REST segment is the prior study's frozen reference.
                close=new['prices'][symbol][(t-BOUNDARY)//MINUTE]
                if close[0]!=t or any(float(row[i])!=j for i,j in zip((1,2,3,4),close[1:5])):
                    raise ValueError(f'trade archives and frozen live capture disagree {symbol}/{t}')
    n=(BOUNDARY-START)//MINUTE
    for symbol,series in arrays.items():
        series[n:]=np.asarray(new['prices'][symbol])[:,1:]
        if not np.isfinite(series).all():
            invalid=np.flatnonzero(~np.isfinite(series[:,0]))
            raise ValueError(f'{symbol} 缺 {len(invalid)} 分钟，首个 {START+int(invalid[0])*MINUTE}')
    assert all(marks_at<=set(q) for q in marks.values())
    np.savez_compressed(RUN/'minute_tape.npz',**arrays)
    x.Z1.verify_hashes({p:r['sha256'] for _,_,_,p,r in files})
    jm8_v11.write_frozen(RUN/'market_manifest_native.json',dict(start=START,end=END,filters=new['filters'],
        marks={s:{str(t):q for t,q in v.items()} for s,v in marks.items()},funding={s:r for s,r,_ in funds},
        funding_receipts={s:p for s,_,p in funds},archives=[r for *_,r in files],
        minute_tape_sha256=x.Z1.digest(RUN/'minute_tape.npz'),tail_sha256=x.Z1.digest(joint.DATA/'minute_tape.json')))
    print('长窗市场输入核验完成',len(files),'个交易与标记归档',flush=True)


if __name__=='__main__':
    run()
