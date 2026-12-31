"""Offline MS162 checks. Only the Python standard library is needed."""
from pathlib import Path
import datetime,json,csv,math,hashlib
if not __debug__:raise ValueError('Assertions required')
root=Path(__file__).resolve().parent
r=root/'data/local/soxs_template'
d=r/'research/z8-ms158-162_20261231'
a=d/'02-controls';cat=r/'backtest_catalog'/d.name
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(p):
 with p.open(encoding='utf-8-sig')as file:return list(csv.DictReader(file))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-10),(x,y)
for file,h in read(root/'manifest.json').items():assert sha(root/file)==h,file
b=read(cat/'MS162.binding.json')
for field,f in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS162.html'),('code',root/'tools/soxs_template'/b['file'])]:assert sha(f)==b[field]
for name,h in b['seals'].items():
 p=d/name
 assert sha(p/'results.json')==h
 res=read(p/'results.json');assert res['protocol_sha256']==sha(p/'protocol.json')
 for file,v in res['artifacts_sha256'].items():assert sha(p/file)==v,file
 for file,v in read(p/'protocol.json')['data_visibility']['code'].items():assert sha(root/'tools/soxs_template'/file)==v,file
 record=read(cat/name/'backtest_record.json')['artifacts_sha256']
 assert record['results']==h and record['protocol']==res['protocol_sha256']
for name,h in b['failures'].items():
 p=d/name
 assert sha(p/'failed_run.json')==h and read(p/'failed_run.json')['protocol_sha256']==sha(p/'protocol.json')
def group(file):
 out={}
 for v in rows(a/file):
  key=v['key'],v['cost'],v['series']
  q=out.setdefault(key,[])
  assert len(q)==int(v['i'])
  q.append((v['day'],float(v['nav']),float(v.get('ref',1))))
 return out
nav=group('nav.csv');calendar=group('calendar.csv')
assert len(nav)==len(calendar)==40
def dd(x):
 top=worst=0.
 for n in x:
  top=max(top,n);worst=max(worst,1.-n/top)
 return worst
def vol(x):
 import statistics
 return statistics.stdev(y/v-1. for v,y in zip(x,x[1:]))*math.sqrt(252.)
metrics=rows(a/'metrics.csv');assert len(metrics)==272
for v in metrics:
 k=v['key'],v['cost'],v['series'];paths=nav[k];daily=calendar[k]
 assert len(paths)==1410 and len(daily)==2048 and paths[1091][0]=='2025-09-05'
 l,r0=[next(i for i,t in enumerate(paths)if t[0]==v[f])for f in ['start','end']]
 i,j=[next(i for i,t in enumerate(daily)if t[0]==v[f])for f in ['start','end']]
 ref=v['ref'],v['cost'],v['series']
 for g,fields in [(k,('cagr','calmar','vol','dd')),(ref,('refCAGR','refCM','baseVol','refDD'))]:
  x=[u[1]for u in nav[g][l:r0+1]]
  ann=(x[-1]/x[0])**(365.25/(j-i))-1.
  for field,val in zip(fields,[ann,ann/dd(x),vol(x),dd([u[1]for u in calendar[g][i:j+1]])]):eq(val,v[field])
 eq((paths[r0][1]/paths[l][1])/(nav[ref][r0][1]/nav[ref][l][1])-1,v['relative'])
 if v['phase']=='design'and v['series']=='risk'and v['key']=='157T'and v['ref']=='E':
  gap=abs(float(v['vol'])/float(v['baseVol'])-1.)
  flag=next(t for t in rows(d/'06-audit/calibration.csv') if t['key']==v['key'] and t['cost']==v['cost'])
  eq(gap,flag['gap']);assert gap<=.005
s=read(d/'state.json')
assert not any(s[k]for k in ('forwardGate','nominalGate','promoted','orders'))
assert s['selected']=='157T' and len(s['gates'])==44
for c in ('main','stress'):
 for typ in ('raw','risk'):
  u=nav['157T',c,typ]
  for tag,dt in [('158D1','2026-05-12'),('158D2','2026-05-15'),('158D12','2026-05-12'),('158Month','2026-05-04')]:
   q=nav[tag,c,typ]
   for j,(day,n,_)in enumerate(u):
    if day<=dt:eq(n,q[j][1])
   assert abs(u[-1][1]-q[-1][1])>1.e-5
 assert sum(int(x['n']) for x in rows(d/('05-events/clusters-'+c+'.csv')) if x['phase']=='last+22')==42
 for line in rows(d/'07-bridge/paired.csv'):
  if line['cost']!=c:continue
  day=line['day']
  i=next(t for t,r in enumerate(u)if r[0]==day)
  eq(u[i][1]/nav['158D12',c,'risk'][i][1]-1,line['relative'])
  eq((float(line['returnOn'])-float(line['returnOff']))*75000,float(line['total']))
  eq(sum(float(line[x])for x in ('crypto','semi','third')),line['total'])
 cohorts=rows(d/'07-bridge/joint.csv')
 for r in rows(d/'07-bridge/capacity.csv'):
  if r['phase']!='full'or r['cost']!=c:continue
  x=[q for q in cohorts if q['key']==r['key']and q['cost']==c]
  assert len(x)==1300
  for col,f in [('fixed11','mildHits'),('all13','hits'),('fixed15','heavy')]:
   eq(sum(float(q[col])>=1 for q in x),r[f])
p=next(v for v in rows(d/'06-audit/pbo.csv')if v['scope']=='union' and v['phase']=='full' and v['blocks']=='8')
assert (p['total'],p['unique'])==('658','610')
print('OK: 8 evidence packages, 40 NAV paths, 272 paired metrics, 42 steps per cost, daily attribution and stress checks')
