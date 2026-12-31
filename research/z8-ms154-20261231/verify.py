"""Offline MS157 checks. Only the Python standard library is needed."""
from pathlib import Path
import datetime,json,csv,math,hashlib
if not __debug__:raise ValueError('Assertions required')
root=Path(__file__).resolve().parent
r=root/'data/local/soxs_template'
d=r/'research/z8-ms154-157_20261231'
a=d/'07-audit-r1';cat=r/'backtest_catalog'/d.name
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(p):
 with p.open(encoding='utf-8-sig')as file:return list(csv.DictReader(file))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-10),(x,y)
for file,h in read(root/'manifest.json').items():assert sha(root/file)==h,file
b=read(cat/'MS157.binding.json')
for field,f in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS157.html'),('code',root/'tools/soxs_template'/b['file'])]:assert sha(f)==b[field]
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
assert len(nav)==len(calendar)==62
def dd(x):
 top=worst=0.
 for n in x:
  top=max(top,n);worst=max(worst,1.-n/top)
 return worst
def vol(x):
 import statistics
 return statistics.stdev(y/v-1. for v,y in zip(x,x[1:]))*math.sqrt(252.)
metrics=rows(a/'metrics.csv');assert len(metrics)==496
for v in metrics:
 k=v['key'],v['cost'],v['series'];paths=nav[k];daily=calendar[k]
 assert len(paths)==1410 and len(daily)==2048 and paths[1091][0]=='2025-09-05'
 l,r0=[next(i for i,t in enumerate(paths)if t[0]==v[f])for f in ['start','end']]
 i,j=[next(i for i,t in enumerate(daily)if t[0]==v[f])for f in ['start','end']]
 for z,fields in [(1,('cagr','calmar','vol')),(2,('otherCAGR','otherCM','refVol'))]:
  x=[u[z]for u in paths[l:r0+1]]
  ann=(x[-1]/x[0])**(365.25/(j-i))-1.
  for field,val in zip(fields,[ann,ann/dd(x),vol(x)]):eq(val,v[field])
 eq(dd([u[1]for u in daily[i:j+1]]),v['dd'])
 eq((paths[r0][1]/paths[l][1])/(paths[r0][2]/paths[l][2])-1,v['relative'])
 if v['phase']=='design'and v['series']=='risk'and v['key'][:2]=='15':
  gap=abs(float(v['vol'])/float(v['refVol'])-1.)
  flag=next(t for t in rows(a/'calibration.csv') if t['key']==v['key'] and t['cost']==v['cost']);eq(gap,flag['gap']);assert bool(int(flag['matched']))==(gap<=.005)
s=read(d/'state.json')
assert not any(s[k]for k in ('forwardGate','nominalGate','promoted','orders'))
assert s['rounds']==['154G','155S','156T','157E']
for c in ('main','stress'):
 for k in ('raw','risk'):
  assert nav['156T',c,k]==nav['157E',c,k]
  assert calendar['156T',c,k]==calendar['157E',c,k]
 for case in rows(d/'05-pressure'/('cases-'+c+'.csv')):
  if case['phase']=='full':assert int(case['hits'])==0
 for v in rows(d/'06-validation'/('validation-'+c+'.csv')):
  if v['test']=='withdraw':eq(1+float(v['relative']),float(v['multiple'])/nav[v['ref'],c,'raw'][-1][1])
for r in rows(a/'integrity.csv'):
 assert float(r['minObligation'])>=-1.e-9 and float(r['maxError'])<1.e-7
for v in rows(a/'legs.csv'):
 eq(sum(float(v[q]) for q in ['soxx','smh','direction','shared','resize']),v['total'])
assert len(rows(a/'integrity.csv'))==32
for p in rows(d/'04b-parity/same.csv'):assert float(p['maxDiff'])==0
print('Verified 62 paths, 496 windows, 32 stress rows, equivalence, withdrawal and sleeve reconciliation')
