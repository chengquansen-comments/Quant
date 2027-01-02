"""Public USD-M archive only. No account or credentials."""
import sys,hashlib,json,time,urllib.request as u,zipfile,io,os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from tools.data_center.storage import atomic_write
from tools.quant_research_slots import reserve
from tools.market.jm8_v11 import write_frozen
H=Path('data/local/soxs_template/research/z8-ms275e-may_20270102')
CAT=H.parent.parent/'backtest_catalog'/H.name
A=H/'00-data'
CACHE=H.parent.parent/'candidate_perp_inputs'/'ms275e-may-um'
BASE='https://data.binance.vision/data/futures/um/monthly/'
COINS=('BTCUSDT','ETHUSDT','SOLUSDT')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def url(rel):
    for i in range(4):
        try:
            with u.urlopen(BASE+rel,timeout=28) as r:return r.read()
        except Exception:
            if i==3:raise
            time.sleep(1+i*2)
def path(kind,s,m):
    iv='1m'if kind!='fundingRate' else 'fundingRate'
    return kind+'/'+s+('/1m/' if iv=='1m'else '/')+s+'-'+iv+'-2021-%02d.zip'%m
def fetch(rel):
    try:
        p=CACHE/rel;check=Path(str(p)+'.CHECKSUM')
        if not check.exists():atomic_write(check,url(rel+'.CHECKSUM'))
        h=check.read_text(encoding='utf8').split()[0].lower()
        if not p.exists():
            body=url(rel)
            if hashlib.sha256(body).hexdigest()!=h:raise ValueError('archive checksum')
            with zipfile.ZipFile(io.BytesIO(body))as f:assert len(f.namelist())==1
            atomic_write(p,body)
        assert digest(p)==h
        return dict(rel=rel,sha256=h,bytes=p.stat().st_size,url=BASE+rel)
    except Exception as ex:
        print('failed',rel,str(ex),flush=True)
        return dict(rel=rel,error=repr(ex))
def acquire():
    A.mkdir(parents=True,exist_ok=True)
    jobs=[path(k,s,m)for m in [5,6,7,8,9,4,10]for k in ['klines','fundingRate','markPriceKlines']for s in COINS]
    protocol=dict(strategy_id='Z8.MS275E-May-source',strategy_version='1.0.0',baseline='Z8.MS275E@0.1.0',jobs=jobs,source=BASE,
        purpose='补齐纽约2021-05-03至10-06分钟行情、成交量及主动买入量、标记价与资金费。4月用于报价预热，10月核对交界，不提前使用HYPE。只采集数据，不评收益。')
    if not (A/'protocol.json').exists():write_frozen(A/'protocol.json',protocol)
    assert read(A/'protocol.json')==protocol
    with reserve(maximum=1,startup_mib=60,per_process_mib=100),ThreadPoolExecutor(3)as pool:
        result=[]
        for row in pool.map(fetch,jobs):
            result.append(row)
            if len(result)%9==0:print(len(result),'/',len(jobs),flush=True)
        if any('error'in r for r in result):
            atomic_write(CACHE/'retry.json',json.dumps(result).encode());raise ValueError('未通过完整性核验')
        if not(A/'archives.json').exists():write_frozen(A/'archives.json',result)
        assert read(A/'archives.json')==result
        print('archives',len(result),sum(r['bytes']for r in result))
if __name__=='__main__':acquire()
