"""Offline MS139 checks. Only the Python standard library is needed."""
from pathlib import Path
import datetime,json,csv,math,hashlib
if not __debug__:raise ValueError('Assertions required')
root=Path(__file__).resolve().parent
r=root/'data/local/soxs_template'
d=r/'research/z8-ms139_20261231'
a=d/'04-review';cat=r/'backtest_catalog'/d.name
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(p):
 with p.open(encoding='utf-8-sig')as file:return list(csv.DictReader(file))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-10),(x,y)
for file,h in read(root/'manifest.json').items():assert sha(root/file)==h,file
b=read(cat/'MS139.binding.json')
for field,f in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS139.html'),('code',root/'tools/soxs_template'/b['file'])]:assert sha(f)==b[field]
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
  key=v['key'],v['cost']
  q=out.setdefault(key,[])
  assert len(q)==int(v['i'])
  q.append((v['day'],float(v['nav']),float(v['base'])))
 return out
nav=group('nav.csv');calendar=group('calendar.csv')
assert len(nav)==len(calendar)==6
def dd(x):
 top=worst=0.
 for n in x:
  top=max(top,n);worst=max(worst,1.-n/top)
 return worst
def vol(x):
 import statistics
 return statistics.stdev(y/v-1. for v,y in zip(x,x[1:]))*math.sqrt(252.)
metrics=[v for v in rows(a/'returns.csv')if v['ref']=='E']
assert len(metrics)==48
for v in metrics:
 k=v['key'],v['cost'];paths=nav[k];daily=calendar[k]
 assert len(paths)==1410 and len(daily)==2048 and paths[1091][0]=='2025-09-05'
 l,r0=[next(i for i,t in enumerate(paths)if t[0]==v[f])for f in ['start','end']]
 i,j=[next(i for i,t in enumerate(daily)if t[0]==v[f])for f in ['start','end']]
 for z,fields in [(1,('cagr','calmar','dd','vol')),(2,('otherCAGR','otherCM','otherDD','refVol'))]:
  x=[u[z]for u in paths[l:r0+1]];dailyx=[u[z]for u in daily[i:j+1]]
  ann=(x[-1]/x[0])**(365.25/(j-i))-1.
  for field,val in zip(fields,[ann,ann/dd(x),dd(dailyx),vol(x)]):eq(val,v[field])
 eq((paths[r0][1]/paths[l][1])/(paths[r0][2]/paths[l][2])-1,v['relative'])
 if v['phase']=='design':
  gap=abs(float(v['vol'])/float(v['refVol'])-1.)
  eq(gap,v['error']);assert (gap<=.005)==bool(int(v['matched']))
for v in rows(a/'rank.csv'):
 arms=[q for q in metrics if q['key']==v['key'] and q['phase']=='late']
 eq(min(float(q['calmar'])for q in arms),v['low'])
 assert len(arms)==2 and v['final']=='未通过'
gates=rows(a/'verdicts.csv')
assert not any('nominal' in t['gate'] or 'gross' in t['gate'] for t in gates)
assert read(d/'state.json')['notionalGate'] is False and read(d/'state.json')['promoted'] is False
for c in ['main','stress']:
 daily=rows(d/'02-pressure'/('daily-'+c+'.csv'))
 assert len(daily)==1300*18
 for v in rows(a/'risk.csv'):
  if v['cost']!=c or v['series']!='calibrated' or v['phase']!='full':continue
  q=[float(t['peak'])for t in daily if t['key']==v['key'] and t['case']==v['case']]
  assert len(q)==1300 and sum(w>=1. for w in q)==int(v['hits'])
  eq(max(q),v['peak'])
print('Verified primary pairs, 48 return periods, daily losses, training risk, ranking, 36 stress replays and sealed artifacts.')
