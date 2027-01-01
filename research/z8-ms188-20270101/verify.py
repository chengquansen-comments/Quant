"""Replay-free, read-only consistency check using the Python standard library."""
import json,hashlib,csv,math,statistics,datetime,struct,zipfile
from pathlib import Path
from collections import defaultdict
if not __debug__:raise ValueError('须启用断言')
base=Path(__file__).resolve().parent
r=base/'data/local/soxs_template'
d=r/'research/z8-ms188-189_20270101';cat=r/'backtest_catalog'/d.name
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):
 with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-9),(x,y)
def arr(f,k):
 with zipfile.ZipFile(f)as z:b=z.read(k+'.npy')
 assert b[:8]==b'\x93NUMPY\x01\x00'
 i=10+struct.unpack_from('<H',b,8)[0];assert b'<f8'in b[:i]
 return struct.unpack('<'+str((len(b)-i)//8)+'d',b[i:])
for k,v in read(base/'manifest.json').items():assert sha(base/k)==v,k
binding=read(cat/'MS189.binding.json')
src=base/'tools/soxs_template'
for k,path in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS189.html'),('code',src/binding['file']),('display',src/'z8_mtt_view.py')]:assert sha(path)==binding[k],k
for folder,h in binding['seals'].items():
 path=d/folder
 assert sha(path/'results.json')==h
 q=read(path/'results.json')
 assert sha(path/'protocol.json')==q['protocol_sha256']
 for k,v in q['artifacts_sha256'].items():assert sha(path/k)==v,k
 for k,v in read(path/'protocol.json')['data_visibility']['code'].items():assert sha(src/k)==v,k
 assert read(cat/folder/'backtest_record.json')['artifacts_sha256']==dict(protocol=q['protocol_sha256'],results=h)
assert read(d/'01b-raw/protocol.json')['parameters']['detail']['failure']==sha(d/'01-raw/failed_run.json')
assert not read(d/'state.json')['promoted']
def dd(v):
 t=q=0
 for y in v:
  t=max(t,y);q=max(q,1.-y/t)
 return q
def vol(v):return statistics.stdev(y/x-1. for x,y in zip(v,v[1:]))*math.sqrt(252)
def load(name):
 z=defaultdict(list)
 for row in rows(d/'07-metrics'/(name+'.csv')):
  k=row['key'],row['cost'];z[k].append(float(row['nav']))
 return z
nav=load('nav');cal=load('calendar')
dates=[row['day']for row in rows(d/'07-metrics/nav.csv')if row['cost']=='main'and row['key']=='185EM']
assert [dates[i] for i in [0,109,922,1091,1409]]==['2021-05-03','2021-10-06','2024-12-31','2025-09-05','2026-12-10']
day=lambda s:(datetime.date.fromisoformat(s)-datetime.date(2021,5,3)).days
assert len(nav)==len(cal)==12
stats=rows(d/'07-metrics/metrics.csv')
for v in stats:
 l,h=dates.index(v['first']),dates.index(v['end']);i,j=day(dates[l]),day(dates[h])
 for k,f in [('key',('cagr','dd','calmar','vol')),('ref',('refYear','refDD','refCM','refVol'))]:
  t=v[k],v['cost'];x=nav[t][l:h+1];q=cal[t][i:j+1]
  aa=(x[-1]/x[0])**(365.25/(j-i))-1
  for field,val in zip(f,[aa,dd(q),aa/dd(x),vol(x)]):eq(v[field],val)
 c=v['cost'];x=nav[v['key'],c];q=nav[v['ref'],c]
 eq(x[h]/x[l]*q[l]/q[h]-1,v['relative'])
for row in rows(d/'02-match/scales.csv'):
 c=row['cost'];i=0 if row['mode']=='joint'else 109
 p=nav[row['key'],c];q=nav[row['mode'],c];g=vol(p[i:923])/vol(q[i:923])-1
 eq(g,row['gap']);assert abs(g)<=.005
for c in ('main','stress'):
 for k in ['D06','R010','185EM']:
  f=d/'01b-raw'/(c+'-'+k+'-normal.npz')
  n=arr(f,'nav')
  for j,x in enumerate(n):eq(nav[k,c][j],x)
  if k=='185EM':continue
  fname=d/'04-challenge'/(c+'-'+k+'-noProxy.npz')
  q=arr(fname,'nav')
  for j in range(110):eq(q[j],nav['185EM',c][j])
  for j in range(109,len(n)):eq(q[j]/q[109],n[j]/n[109])
  for field in ['book','order','core','goal','rights']:assert arr(f,field)==arr(fname,field)
 for mode in ('joint','clean','raw'):
  for k in ['D06','R010']:
   path=d/'07-metrics/allocation.csv'
   for v in rows(path):
    if v['cost']==c and v['mode']==mode and v['key']==k:
     res=next(r for r in stats if r['key']==k and r['phase']==v['phase'] and r['mode']==mode and r['cost']==c)
     eq(math.log1p(float(res['relative'])),sum(float(v[j])for j in ['logCrypto','logSemi','logThird']))
window=read(d/'00-plan/protocol.json')['windows']
scenarios=read(d/'00-plan/protocol.json')['parameters']['scenarios']
for c in ('main','stress'):
 seq=defaultdict(list)
 for sc in scenarios:
  for row in rows(d/'03-stress'/(c+'-'+sc+'-pressure.csv')):
   seq[row['key'],sc].append([float(row['common']),float(row['heavy']),row['day']])
 for v in rows(d/'03-stress/union.csv'):
  if v['cost']!=c:continue
  a,b,_=window[v['phase']]
  values=[y for sc in scenarios[:int(v['count'])]for y in seq[v['key'],sc]if a<=y[2]<b]
  eq(max(q[0]for q in values),v['peak'])
  for i,k in enumerate(['hits','heavy']):eq(len(set(q[2] for q in values if q[i]>=1)),v[k])
print('Verified',len(binding['seals']),'sealed stages,',len(stats),'comparisons, 12 NAV paths, 4 proxy reversals and 8 scenarios')
