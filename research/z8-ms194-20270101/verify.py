"""Replay-free, read-only consistency check using the Python standard library."""
import json,hashlib,csv,math,statistics,datetime,struct,zipfile
from pathlib import Path
from collections import defaultdict
if not __debug__:raise ValueError('须启用断言')
base=Path(__file__).resolve().parent
r=base/'data/local/soxs_template'
d=r/'research/z8-ms194-197_20270101';cat=r/'backtest_catalog'/d.name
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
binding=read(cat/'MS197.binding.json')
src=base/'tools/soxs_template'
for k,path in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS197.html'),('code',src/binding['file']),('display',src/'z8_mtv_view.py')]:assert sha(path)==binding[k],k
for folder,h in binding['seals'].items():
 path=d/folder
 assert sha(path/'results.json')==h
 q=read(path/'results.json')
 assert sha(path/'protocol.json')==q['protocol_sha256']
 for k,v in q['artifacts_sha256'].items():assert sha(path/k)==v,k
 for k,v in read(path/'protocol.json')['data_visibility']['code'].items():assert sha(src/k)==v,k
 assert read(cat/folder/'backtest_record.json')['artifacts_sha256']==dict(protocol=q['protocol_sha256'],results=h)
assert read(d/'01b-wood/protocol.json')['parameters']['detail']['failed']==read(base/'first-run.json')['original_sha256']
assert not read(d/'state.json')['promoted']
def dd(v):
 t=q=0
 for y in v:
  t=max(t,y);q=max(q,1.-y/t)
 return q
def vol(v):return statistics.stdev(y/x-1. for x,y in zip(v,v[1:]))*math.sqrt(252)
def load(name):
 z=defaultdict(list)
 for row in rows(d/'08-metrics'/(name+'.csv')):
  k=row['key'],row['cost'],row['mode'];z[k].append(float(row['nav']))
 return z
nav=load('nav');cal=load('calendar')
dates=[row['day']for row in rows(d/'08-metrics/nav.csv')if row['cost']=='main'and row['key']=='185EM' and row['mode']=='raw']
assert [dates[i] for i in [0,109,922,1091,1409]]==['2021-05-03','2021-10-06','2024-12-31','2025-09-05','2026-12-10']
day=lambda s:(datetime.date.fromisoformat(s)-datetime.date(2021,5,3)).days
assert len(nav)==len(cal)==48
stats=rows(d/'08-metrics/metrics.csv')
for v in stats:
 l,h=dates.index(v['first']),dates.index(v['end']);i,j=day(dates[l]),day(dates[h])
 for k,f in [('key',('cagr','dd','calmar','vol')),('ref',('refYear','refDD','refCM','refVol'))]:
  t=v[k],v['cost'],v['mode'];x=nav[t][l:h+1];q=cal[t][i:j+1]
  aa=(x[-1]/x[0])**(365.25/(j-i))-1
  for field,val in zip(f,[aa,dd(q),aa/dd(x),vol(x)]):eq(v[field],val)
 c=v['cost'];x=nav[v['key'],c,v['mode']];q=nav[v['ref'],c,v['mode']]
 eq(x[h]/x[l]*q[l]/q[h]-1,v['relative'])
reg=read(d/'state.json');best=reg['winner'];assert best=='196WR'
fit=rows(d/'05-match/fit.csv')
assert len(fit)==24
for v in fit:
 k,c=v['key'],v['cost']
 p=nav[k,c,'risk'][109:923];q=nav['185EM',c,'risk'][109:923];w=nav['D06',c,'risk'][109:923]
 eq(vol(p)/vol(q)-1,v['gap']);eq(vol(p)/vol(w)-1,v['motherGap'])
 for mode in ['risk','raw']:
  x=nav[k,c,mode][109:923]
  eq(((x[-1]/x[0])**(365.25/(day(dates[922])-day(dates[109])))-1)/dd(x),v[mode+'_cm'])
for cost in ['main','stress']:
 for k in ['194W','194T','195F','195WF','196R','196WR','196A','197S','197L']:
  folder={'194':'01b-wood','195':'02-fire','196':'03-restore','197':'04-lean'}[k[:3]]
  path=d/folder/(cost+'-'+k+'-normal.npz')
  v=arr(path,'nav')
  for i,t in enumerate(v):eq(t,nav[k,cost,'raw'][i])
  changes=arr(path,'formation')
  assert len(changes)==1300*14*3
  for i in range(0,len(changes),14):
   row=changes[i:i+14];q,alt,held,pl,avg,px=row[:6]
   assert (q>0)==(alt>0)
   eq(q*(1.+row[13]),alt)
   if px>0:eq(held/px*(px-avg),pl)
   if k in ('195F','195WF','196A','197S')and alt>q+1.e-10:
    assert pl>0 and .52*(alt-q)<=pl+1.e-9 and held>0 and i>=42 and changes[i-42]>0
  if k=='194T':
   for i in range(0,len(changes),42):eq(sum(changes[i:i+42:14]),sum(changes[i+1:i+42:14]))
 for k in ['185EM','D06','R010',best]:
  seq=defaultdict(list)
  for sc in read(d/'00-plan/protocol.json')['parameters']['scenarios']:
   for v in rows(d/'06-risk'/(cost+'-'+sc+'-'+k+'.csv')):
    seq[v['mode'],sc].append((float(v['peak']),float(v['heavy']),v['day']))
  for v in rows(d/'06-risk/union.csv'):
   if v['cost']!=cost or v['key']!=k:continue
   start,end,_=read(d/'00-plan/protocol.json')['windows'][v['phase']]
   rr=[item for sc in read(d/'00-plan/protocol.json')['parameters']['scenarios'][:int(v['n'])]for item in seq[v['mode'],sc]if start<=item[2]<end]
   eq(max(w[0]for w in rr),v['peak'])
   for i,m in enumerate(['hits','heavy']):eq(len(set(w[2]for w in rr if w[i]>=1)),v[m])
 rr=rows(d/'07-tests/replay.csv')
 for ref in ['D06','185EM']:
  assert len([v for v in rr if v['cost']==cost and v['phase']=='actual'and v['ref']==ref and v['case'].startswith('E')and v['case'].endswith('-'+ref)])==14
assert all(int(r['records'])==1318 for r in rows(d/'09-audit/pbo.csv')if r['scope']=='union')
floor=rows(d/'08-metrics/hype.csv')
assert len(floor)==44
for q in floor:
 z=next(r for r in stats if r['key']==q['key'] and r['ref']=='185EM' and r['phase']=='post' and r['mode']==q['mode'] and r['cost']==q['cost'])
 good=float(z['relative'])>=0 and float(z['excessCM'])>=0 and float(z['dd'])<=float(z['refDD'])
 assert good==(q['status']=='通过')
assert not reg['hype_pass']
for cost in ['main','stress']:
 for k in ['195F','195WF','196A','197S']:
  file=d/'12-isolate'/(cost+'-'+k+'-normal.npz')
  r=next(v for v in rows(d/'12-isolate/compare.csv')if v['key']==k and v['phase']=='post'and v['cost']==cost)
  x=arr(file,'nav');b=nav['185EM',cost,'raw']
  eq(x[-1]/x[1091]*b[1091]/b[-1]-1.,r['relative'])
print('Verified',len(binding['seals']),'sealed stages,',len(stats),'metrics,',len(nav),'paths, 14 event groups per reference, 8 stresses')
