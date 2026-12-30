"""BZ-R01. Immutable public market observations. No credentials, no orders."""
import csv,json,datetime,zoneinfo,io,zipfile,sys,hashlib
from pathlib import Path
from tools.data_center.storage import atomic_write
from .z6_k84_r3 import verify,freeze,finish,store,read_json,digest,np
from tools.market.jm8_v11 import write_frozen
from .backtest_catalog import catalog_lock
R=Path('data/local/soxs_template/research').resolve()
rt=R/'z8-bzr01-08_20261230'
feed=rt/'feed'
def cat(d):return rt.parent.parent/'backtest_catalog'/rt.name/d.name/'backtest_record.json'
def seal(d,**details):
 finish(d,dict(forward=0,orders=False,**details))
 path=cat(d);path.parent.mkdir(parents=True,exist_ok=True)
 write_frozen(path,dict(strategy_id=read_json(d/'protocol.json')['strategy_id'],artifacts_sha256={'protocol.json':digest(d/'protocol.json'),'results.json':verify(d)}))
def write(d,n,rows):
 b=io.StringIO();w=csv.DictWriter(b,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 atomic_write(d/(n+'.csv'),b.getvalue().encode('utf-8-sig'))
import urllib.request as rq, urllib.parse as up
def readurl(u):
 with rq.urlopen(rq.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=10)as resp:return json.loads(resp.read())
def tm(d):return int(datetime.datetime.fromisoformat(d+'T21:00+00:00').timestamp()*1000)
def fetch(e,**args):return readurl('https://fapi.binance.com/fapi/v1/'+e+'?'+up.urlencode(args))
sym='BZUSDT'
end=tm('2026-12-29')
begin=tm('2026-12-01')

from concurrent.futures import ThreadPoolExecutor
import time
def pull(endpoint, kw):
 for d in range(3):
  try:return fetch(endpoint,**kw)
  except Exception as e: print(str(e));time.sleep(1)
 raise RuntimeError(endpoint)
def stock(n):
 with req.urlopen(req.Request(f'https://query1.finance.yahoo.com/v8/finance/chart/{n}?period1=1767225600&period2=1798588800&interval=1d&events=div%2Csplits',headers={'User-Agent':'Mozilla/5.0'}),timeout=12)as f:
  a=json.loads(f.read())['chart']['result'][0]
 return {datetime.datetime.fromtimestamp(t,datetime.timezone.utc).date().isoformat():v for t,v in zip(a['timestamp'],a['indicators']['adjclose'][0]['adjclose'])}
import urllib.request as req
a0=tm("2026-04-01")-12*3600000
def carry():
 events=[];start=a0
 while start<end:
  batch=pull("fundingRate",dict(symbol=sym,startTime=start,endTime=end,limit=1000))
  if not batch:break
  events+=batch;start=batch[-1]["fundingTime"]+1
  if len(batch)<1000:break
 return [(int(r['fundingTime']),float(r['fundingRate']),float(r['markPrice']))for r in events]
def series(t):
 bars=pull('markPriceKlines',dict(symbol=sym,interval='1h',startTime=t,endTime=min(end-1,t+1000*3600000-1),limit=1000))
 return [(q[6]+1,float(q[4]))for q in bars]

def dl(tag):
 url='https://data.binance.vision/data/futures/um/'+('monthly' if len(tag)<=7 else 'daily')+'/klines/BZUSDT/1m/BZUSDT-1m-'+tag+'.zip'
 cache=rt/'cache'/url.split('/')[-1]
 if not cache.exists():
  for j in range(3):
   try:
    raw=rq.urlopen(url,timeout=24).read();z=zipfile.ZipFile(io.BytesIO(raw))
    atomic_write(cache,raw);break
   except Exception as e:print(tag,e,flush=True);time.sleep(1)
 if cache.exists():
  z=zipfile.ZipFile(cache)
  data=csv.reader(io.StringIO(z.read(z.namelist()[0]).decode()))
  return [[int(r[0]),*map(float,r[1:6]),float(r[7]),float(r[10])] for r in data if r[0].isdigit() and int(r[0])<end]
 t=int(datetime.datetime.fromisoformat(tag+('-01'if len(tag)==7 else '')+'T00:00+00:00').timestamp()*1000)
 stop=min(end,t+(86400000 if len(tag)>7 else 31*86400000))
 return [[int(r[0]),*map(float,r[1:6]),float(r[7]),float(r[10])] for b in range(t,stop,60000000) for r in pull('klines',dict(symbol=sym,interval='1m',startTime=b,endTime=min(stop-1,b+60000000-1),limit=1000)) if datetime.datetime.fromtimestamp(r[0]/1000,datetime.timezone.utc).date().isoformat().startswith(tag)]
def collect():
 feed.mkdir(exist_ok=True,parents=True);(rt/'cache').mkdir(exist_ok=True)
 if (feed/'results.json').exists():verify(feed);return
 freeze(feed,dict(strategy_id='Z8.BZR01',strategy_version='0.1.0',parameters='BZUSDT monthly/daily Binance Vision 1m, FAPI fallback, mark hourly at NY close, signed USD funding per unit, no interpolation; Yahoo adj close for external checks only',code=digest(Path(__file__)),windows=['2026-04-01','2026-12-29']))
 with ThreadPoolExecutor(5)as pool:
  f=pool.submit(carry);ms=list(pool.map(series,range(a0,end,1000*3600000)))
  stocks=dict(zip(['LLY','GLD','SLV','BNO'],pool.map(stock,['LLY','GLD','SLV','BNO'])))
  f=f.result();write_frozen(feed/'stocks.json',stocks)
  try:
   file=zipfile.ZipFile(io.BytesIO(rq.urlopen('https://data.binance.vision/data/futures/um/monthly/fundingRate/BZUSDT/BZUSDT-fundingRate-2026-06.zip',timeout=15).read()))
   atomic_write(feed/'fund-jun.csv',file.read(file.namelist()[0]))
  except Exception as e:print(e)
  store(feed/'ticks.npz',fund=f,marks=[x for y in ms for x in y])
  print('fund',len(f),'marks',sum(map(len,ms)),flush=True)
  data=np.array([x for slab in pool.map(dl,['2026-%02d'%j for j in range(4,12)]+['2026-12-%02d'%j for j in range(1,30)])for x in slab])
 print(data.shape,data[0],data[-1],np.unique(np.diff(data[:,0]),return_counts=True))
 assert np.all(np.diff(data[:,0])>0)
 store(feed/'minutes.npz',bars=data)
 seal(feed,minutes=len(data),funding=len(f),missing_minutes=int((data[-1,0]-data[0,0])/60000)+1-len(data),sources={q.name:digest(q) for q in (rt/'cache').glob('*.zip')})
if __name__=='__main__':
 feed.mkdir(parents=True,exist_ok=True)
 with catalog_lock(feed):collect()

