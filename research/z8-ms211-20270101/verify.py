"""Replay-free, read-only consistency check using the Python standard library."""
import json,hashlib,csv,math,statistics,datetime,struct,zipfile
from pathlib import Path
from collections import defaultdict
if not __debug__:raise ValueError('须启用断言')
base=Path(__file__).resolve().parent
r0=r=base/'data/local/soxs_template'
d=r/'research/z8-ms211-214_20270101';cat=r/'backtest_catalog'/d.name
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
binding=read(cat/'MS214.binding.json')
src=base/'tools/soxs_template'
for k,path in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS214.html'),('code',src/binding['file']),('display',src/'z8_mua_view.py')]:assert sha(path)==binding[k],k
for folder,h in {**binding['seals'],**{q:sha(d/q/'results.json') for q in ["12-local","14-timing","15-review150","16b-peak150","17b-check150","18-family150","19-audit150","20b-review200"]}}.items():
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
reg=read(d/'state.json');best=reg['winner'];assert best in reg['registry']
fit=rows(d/'05-match/fit.csv')
assert len(fit)==24
for v in fit:
 k,c=v['key'],v['cost']
 p=nav[k,c,'risk'][109:923];q=nav['185EM',c,'risk'][109:923];w=nav['210S',c,'risk'][109:923]
 eq(vol(p)/vol(q)-1,v['gap']);eq(vol(p)/vol(w)-1,v['motherGap'])
 for mode in ['risk','raw']:
  x=nav[k,c,mode][109:923]
  eq(((x[-1]/x[0])**(365.25/(day(dates[922])-day(dates[109])))-1)/dd(x),v[mode+'_cm'])
for cost in ['main','stress']:
 for k in ['211H','211U','212O','212Q','213P','213A','214L','214S']:
  folder={'211':'01-room','212':'02-queue','213':'03-protect','214':'04-lean'}[k[:3]]
  path=d/folder/(cost+'-'+k+'-normal.npz')
  x=arr(path,'nav')
  for i,t in enumerate(x):eq(t,nav[k,cost,'raw'][i])
  sigma=arr(d/'00-input'/(cost+'.npz'),'cov')
  for mode in ['raw','risk']:
   g=d/'05-match'/(cost+'-'+k+'-normal.npz')
   data=arr(g if mode=='risk' and g.exists() else path,'allocationX')
   assert len(data)==1300*16*3
   for i in range(1300):
    f=[data[i*48+16*j:i*48+16*j+16]for j in range(3)]
    before=[j[0]for j in f];after=[j[1]for j in f]
    q=lambda w:sum(sigma[9*i+3*j+l]*w[j]*w[l]for j in range(3)for l in range(3))
    budget=[j[4]for j in f]
    assert abs(sum(after)-sum(budget))<=1.e-12 and q(after)<=q(budget)+1.e-12
    assert sum(j[8]for j in f)<=sum(j[6]for j in f)+1.e-10
    prev=prior if i else [0.,0.,0.]
    for n,j in enumerate(f):
     assert (j[0]>0)==(j[1]>0)
     assert abs(j[3])<=.10000001
     eq(j[4],j[0]*(1+j[3]))
     assert j[6]<=max(0.,j[4]-j[10]-j[12])+1.e-10
     assert j[4]-j[1]<=j[6]+1.e-11
     eq(max(j[1]-j[4],0),j[8])
     assert j[4]-j[1]<=max(0.,j[0]-prev[n])+1.e-11
     eq(j[4],j[1])
    prior=before
   src0=g if mode=='risk'and g.exists()else path
   a=arr(src0,'reviewA')
   orders=arr(src0,'preA')
   for j in range(0,len(orders),9):
    y=orders[j:j+9]
    assert 0<=y[3]<=y[2]+1.e-10 and y[2]<=y[1]+1.e-10
    assert y[6]<=max(.80,y[4])+1.e-9
    if k in ('211H','211U','214L'):eq(y[1],y[2])
   for i in range(1300):
    w=a[13*i:13*i+13]
    assert 0<=w[4]<=1.
    eq(w[9],w[8]*w[4]if w[8]>0 else w[8])
    if k not in ('211U','212O'):eq(w[4],max(0.,1-w[2]/w[0]))
    if k=='211U'and w[2]>=w[0]:eq(w[4],0.)
    if k=='212O':eq(w[8],w[9])
    j=48*i
    eq(w[9],sum(data[j+16*n+1]-data[j+16*n] for n in range(3)))
 for k in ['185EM','210S','R010','Equal',best]:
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
 for ref in ['210S','185EM']:
  assert len([v for v in rr if v['cost']==cost and v['phase']=='actual'and v['ref']==ref and v['case'].startswith('E')and v['case'].endswith('-'+ref)])==14
assert all(int(r['records'])==1360 for r in rows(d/'09-audit/pbo.csv')if r['scope']=='union')
floor=rows(d/'08-metrics/hype.csv')
assert len(floor)==44
for q in floor:
 z=next(r for r in stats if r['key']==q['key'] and r['ref']=='185EM' and r['phase']=='post' and r['mode']==q['mode'] and r['cost']==q['cost'])
 good=float(z['relative'])>=0 and float(z['excessCM'])>=0 and float(z['dd'])<=float(z['refDD'])
 assert good==(q['status']=='通过')
newKeys=['211H','211U','212O','212Q','213P','213A','214L','214S']
assert reg['hype_pass']==[k for k in newKeys if all(r['status']=='通过' for r in floor if r['key']==k)]
for t in rows(d/'11-flow/interaction.csv'):
 eq((1+float(t['early']))*(1+float(t['order']))*(1+float(t['interaction'])),1+float(t['joint']))
for t in rows(d/'12-local/attribution.csv'):
 k=t['key'];c=t['cost']
 left,right,_=read(d/'00-plan/protocol.json')['windows'][t['phase']]
 l,h=dates.index(left),dates.index(right)
 x=arr(d/'12-local'/(c+'-'+k+'-normal.npz'),'nav')
 b=nav['185EM',c,'risk']
 eq(x[h]/x[l]*b[l]/b[h]-1,t['relative'])
 eq(vol(x[109:923])/vol(b[109:923])-1,t['gap'])
 assert int(t['trial']) in range(4)
assert len(rows(d/'12-local/attribution.csv'))==24
line=read(base/'review200.json')
assert line['ceiling']==2.0 and line['warning']==1.0 and not line['promoted']
assert sha(d/'16-peak150/protocol.json')==read(d/'16b-peak150/protocol.json')['parameters']['detail']['original']
assert (d/'16-peak150/failed_run.json').exists()
assert sha(d/'17-check150/failed_run.json')==read(d/'17b-check150/protocol.json')['parameters']['detail']['failed']
for f in (d/'17b-check150').glob('*.npz'):
 with zipfile.ZipFile(f)as ok, zipfile.ZipFile(d/'17-check150'/f.name)as old:
  for field in ('nav','cal','goal','rows'):assert ok.read(field+'.npy')==old.read(field+'.npy')
winner=read(d/'15-review150/results.json')['results']['winner']
assert winner==line['winner']
for cost in ('main','stress'):
 for k in ('185EM','210S',best,winner,'Equal','R010'):
  root=d/('16b-peak150'if k==winner else '06-risk')
  by=defaultdict(list)
  for sc in read(d/'00-plan/protocol.json')['parameters']['scenarios']:
   for r in rows(root/(cost+'-'+sc+'-'+k+'.csv')):
    by[r['mode'],sc].append((r['day'],float(r['peak']),float(r['heavy'])))
   if k==winner:
    for mode in ['risk','raw']:
     f=root/(cost+'-'+k+'-'+sc+'-'+mode+'.npz')
     q=arr(f,'nav')
     if sc=='normal':
      for x,y in zip(q,nav[k,cost,mode],strict=True):eq(x,y)
     for col,ix in [('pressure',1),('heavy',2)]:
      for x,y in zip(arr(f,col),by[mode,sc],strict=True):eq(x,y[ix])
  for r in rows(d/'20b-review200/union.csv'):
   if (r['key'],r['cost'])!=(k,cost):continue
   l,h,_=read(d/'00-plan/protocol.json')['windows'][r['phase']]
   observations=[v for sc in read(d/'00-plan/protocol.json')['parameters']['scenarios'][:int(r['n'])]for v in by[r['mode'],sc] if l<=v[0]<h]
   for ix,peak,alert,exceed in [(1,'peak','alert','exceed'),(2,'heavy','heavyAlert','heavyExceed')]:
    eq(max(q[ix]for q in observations),r[peak])
    eq(len(set(q[0]for q in observations if q[ix]>=1)),r[alert])
    eq(len(set(q[0]for q in observations if q[ix]>2.0)),r[exceed])
    eq(len(set(q[0]for q in observations if q[ix]>1.5)),r['oldExceed' if ix==1 else 'oldHeavyExceed'])
assert all(int(v['records'])==1362 for v in rows(d/'18-family150/pbo.csv'))
print('Verified',8+len(binding['seals']),'sealed stages',len(stats),'metrics',len(nav),'NAV paths, 44 HYPE gates, 41600 risk periods, order bounds, 100%, 150% and 200% thresholds')
