from datetime import datetime,timedelta,timezone
import requests
tz=timezone(timedelta(hours=8))
def show(ms):return datetime.fromtimestamp(ms/1000,tz).isoformat()
def ms(s):return int(datetime.fromisoformat(s).replace(tzinfo=tz).timestamp()*1000)
syms=['ZEC','HYPE','BTC','ETH','SOL']
base='https://fapi.binance.com/fapi/v1/'

import time, json, hashlib,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
cache=Path('data/local/lead_zh_20261223')
def pull(job):
 sym,minutes,start,n=job
 filename=cache/f'{sym}_{minutes}m_{start}_{n}.json'
 if filename.exists():return
 dt=60000*minutes
 params=dict(symbol=sym+'USDT',interval=f'{minutes}m',startTime=start,endTime=start+n*dt-1,limit=n)
 for k in range(4):
    try:
        time.sleep(1)
        r=requests.get(base+'klines',params=params,timeout=(18,36))
        if r.status_code in (429,418):raise SystemExit('rate limit')
        r.raise_for_status()
        bars=r.json()
        assert len(bars)==n,(len(bars),n)
        assert all(q[0]==start+i*dt and q[6]==start+(i+1)*dt-1 and 0<float(q[3])<=min(float(q[1]),float(q[4]))<=max(float(q[1]),float(q[4]))<=float(q[2]) for i,q in enumerate(bars))
        filename.write_bytes(r.content)
        print('ok',filename.name,len(bars),bars[0][1],bars[-1][4],flush=True)
        return
    except Exception as e:
        print('retry',filename.name,str(e)[:135],flush=True)
        time.sleep(1+k)
 raise RuntimeError(filename)
def jobs():
 for s in syms:yield s,1,ms('2026-12-23 03:00'),180
 for s in syms:yield s,1,ms('2026-12-23 00:00'),360
 for i in reversed(range(8)):
    for s in syms:yield s,5,ms('2026-11-21')+i*4*86400000,1152
def recent(days=60):
 for i in range(1,days+1):
    for s in syms:yield s,1,ms('2026-12-23')-i*86400000,1440

if __name__=='__main__':
 cache.mkdir(parents=True,exist_ok=True)
 work=list(jobs())+list(recent())
 with ThreadPoolExecutor(max_workers=2) as pool:
    for i in range(0,len(work),2):
        list(pool.map(pull,work[i:i+2]))
