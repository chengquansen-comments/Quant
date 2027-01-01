"""Replay-free, read-only consistency check using the Python standard library."""
import json,hashlib,csv,math,statistics,datetime,struct,zipfile
from pathlib import Path
from collections import defaultdict
if not __debug__:raise ValueError('须启用断言')
base=Path(__file__).resolve().parent
r0=r=base/'data/local/soxs_template'
d=r/'research/z8-ms215-200_20270101';cat=r/'backtest_catalog'/d.name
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
binding=read(cat/'MS215.binding.json')
src=base/'tools/soxs_template'
for k,path in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS215.html'),('code',src/binding['file']),('display',src/'z8_mub_view.py')]:assert sha(path)==binding[k],k
for folder,h in binding['seals'].items():
 path=d/folder
 assert sha(path/'results.json')==h
 q=read(path/'results.json')
 assert sha(path/'protocol.json')==q['protocol_sha256']
 for k,v in q['artifacts_sha256'].items():assert sha(path/k)==v,k
 for k,v in read(path/'protocol.json')['data_visibility']['code'].items():assert sha(src/k)==v,k
 assert read(cat/folder/'backtest_record.json')['artifacts_sha256']==dict(protocol=q['protocol_sha256'],results=h)
assert not read(d/'state.json')['promoted']
def dd(v):
 t=q=0
 for y in v:
  t=max(t,y);q=max(q,1.-y/t)
 return q
def vol(v):return statistics.stdev(y/x-1. for x,y in zip(v,v[1:]))*math.sqrt(252)
def load(name):
 z=defaultdict(list)
 for row in rows(d/'02-robust'/(name+'.csv')):
  k=row['key'],row['cost'],row['mode'];z[k].append(float(row['nav']))
 return z
nav=load('nav');cal=load('calendar')
dates=[row['day']for row in rows(d/'02-robust/nav.csv')if row['cost']=='main'and row['key']=='185EM' and row['mode']=='raw']
assert [dates[i] for i in [0,109,922,1091,1409]]==['2021-05-03','2021-10-06','2024-12-31','2025-09-05','2026-12-10']
day=lambda s:(datetime.date.fromisoformat(s)-datetime.date(2021,5,3)).days
assert len(nav)==len(cal)==16
stats=rows(d/'02-robust/metrics.csv')
for v in stats:
 l,h=dates.index(v['first']),dates.index(v['end']);i,j=day(dates[l]),day(dates[h])
 for k,f in [('key',('cagr','dd','calmar','vol')),('ref',('refYear','refDD','refCM','refVol'))]:
  t=v[k],v['cost'],v['mode'];x=nav[t][l:h+1];q=cal[t][i:j+1]
  aa=(x[-1]/x[0])**(365.25/(j-i))-1
  for field,val in zip(f,[aa,dd(q),aa/dd(x),vol(x)]):eq(v[field],val)
 c=v['cost'];x=nav[v['key'],c,v['mode']];q=nav[v['ref'],c,v['mode']]
 eq(x[h]/x[l]*q[l]/q[h]-1,v['relative'])
reg=read(d/'state.json')
assert reg['ceiling']==2 and not reg['promoted']
for v in rows(d/'00-plan/fit.csv'):
 x=nav[v['key'],v['cost'],v['mode']]
 eq(vol(x[109:923]),v['trainVol']);eq(vol(x[1091:]),v['postVol'])
 if v['mode']=='risk':
  base0=nav['185EM',v['cost'],'risk']
  eq(vol(x[109:923])/vol(base0[109:923])-1,v['gap'])
  assert abs(float(v['gap']))<=.005
for v in rows(d/'02-robust/hype.csv'):
 z=next(t for t in stats if v['cost']==t['cost'] and v['mode']==t['mode'] and v['key']==t['key'] and t['phase']=='post')
 eq(v['relative'],z['relative']);eq(v['cm_delta'],z['excessCM'])
 eq(v['dd_delta'],float(z['dd'])-float(z['refDD']))
 passed=float(v['relative'])>=0 and float(v['cm_delta'])>=0 and float(v['dd_delta'])<=0
 assert (v['status']=='通过')==passed
pr=read(d/'00-plan/protocol.json')
for k in ('185EM','210L','210S','212O'):
 for c in ('main','stress'):
  for mode in ('raw','risk'):
   packed=arr(d/'01-pressure'/(c+'-'+mode+'-'+k+'.npz'),'daily')
   assert len(packed)==8*1300*2
   for u in rows(d/'01-pressure'/'union.csv'):
    if (u['key'],u['cost'],u['mode'])!=(k,c,mode):continue
    l,h,_=pr['windows'][u['phase']];a,b=dates.index(l)-109,dates.index(h)-109
    j=int(u['test']=='fixed')
    peaks=[max(packed[z*2600+i*2+j] for z in range(8))for i in range(a,b)]
    eq(max(peaks),u['peak']);eq(sum(x>=1 for x in peaks),u['warning']);eq(sum(x>2 for x in peaks),u['over'])
for v in rows(d/'04-challenge/checks.csv'):
 x=arr(d/'04-challenge'/(v['cost']+'-'+v['source']+'-normal.npz'),'nav')
 y=nav['185EM',v['cost'],'raw'];first,end,n=pr['windows'][v['phase']]
 l,h=dates.index(first),dates.index(end)
 eq(x[h]/x[l]*y[l]/y[h]-1,v['relative'])
for v in rows(d/'06-walk/metrics.csv'):
 x=arr(d/'06-walk'/(v['cost']+'-'+v['key']+'-'+v['mode']+'.npz'),'nav')
 b=nav['185EM',v['cost'],v['mode']]
 l,h,_=pr['windows'][v['phase']];i,j=dates.index(l),dates.index(h)
 eq(x[j]/x[i]*b[i]/b[j]-1,v['relative'])
 if v['mode']=='risk':eq(vol(x[109:923])/vol(b[109:923])-1,v['gap'])
for v in rows(d/'08-179X/union.csv'):
 z=[arr(d/'08-179X'/(v['cost']+'-179X-'+sc+'-'+v['mode']+'.npz'),v['test'])for sc in pr['parameters']['scenarios']]
 m=[max(q)for q in zip(*z,strict=True)]
 eq(max(m),v['peak']);eq(sum(x>=1 for x in m),v['alerts']);eq(sum(x>2 for x in m),v['over'])
sources=rows(d/'03-history/sources.csv')
for q in sources:
 f=d.parent/q['path'].replace(chr(92),'/');res=f.parent/'results.json';protocol=f.parent/'protocol.json'
 assert sha(protocol)==q['protocol'] and sha(res)==q['results'] and sha(f)==q['artifact']
 info=read(res)
 assert info['artifacts_sha256'][f.name]==q['artifact']and info['protocol_sha256']==q['protocol']
pool=rows(d/'09-finalpool/pool.csv')
assert len(pool)==len(set(q['version']for q in pool))==reg['pool']['candidates']
assert [q['name']for q in pool if q['both']=='通过']==reg['pool']['hype']
assert all(x['verdict']=='未通过' for x in rows(d/'07b-audit/verdict.csv'))
assert all(int(v['records'])==1366 for v in rows(d/'05-family/pbo.csv'))
print('Verified',len(binding['seals']),'stages;',len(nav),'NAV paths;',len(stats),'metrics;',len(sources),'sources;',len(pool),'versions, pressure and returns')
