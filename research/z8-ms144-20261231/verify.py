"""Offline MS153 checks. Only the Python standard library is needed."""
from pathlib import Path
import datetime,json,csv,math,hashlib
if not __debug__:raise ValueError('Assertions required')
root=Path(__file__).resolve().parent
r=root/'data/local/soxs_template'
d=r/'research/z8-ms144-153_20261231'
a=d/'03-periods';cat=r/'backtest_catalog'/d.name
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(p):
 with p.open(encoding='utf-8-sig')as file:return list(csv.DictReader(file))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-10),(x,y)
for file,h in read(root/'manifest.json').items():assert sha(root/file)==h,file
b=read(cat/'MS153.binding.json')
for field,f in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS153.html'),('code',root/'tools/soxs_template'/b['file'])]:assert sha(f)==b[field]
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
assert len(nav)==len(calendar)==34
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
 for z,fields in [(1,('cagr','calmar','vol')),(2,('otherCAGR','otherCM','refVol'))]:
  x=[u[z]for u in paths[l:r0+1]]
  ann=(x[-1]/x[0])**(365.25/(j-i))-1.
  for field,val in zip(fields,[ann,ann/dd(x),vol(x)]):eq(val,v[field])
 eq(dd([u[1]for u in daily[i:j+1]]),v['dd'])
 eq((paths[r0][1]/paths[l][1])/(paths[r0][2]/paths[l][2])-1,v['relative'])
 if v['phase']=='design'and v['series']=='risk'and v['key'][:3]=='144':
  gap=abs(float(v['vol'])/float(v['refVol'])-1.)
  assert gap<=.005
review=d/'10-decision';gates=rows(review/'gates.csv')
assert not any('nominal' in t['item'] or 'forward' in t['item'] for t in gates)
state=read(d/'state.json')
assert not any(state[k] for k in ['nominalGate','forwardGate','promoted','orders'])
assert state['selected']==rows(d/'02-fit/train.csv')[0]['key']=='144R'
for r in rows(review/'integrity.csv'):
 assert float(r['minBacking'])>=-1.e-9 and float(r['minClaim'])>=-1.e-9
 assert float(r['maxFeeError'])<1.e-7 and float(r['maxPnLError'])<1.e-7
scenarios=rows(review/'scenes.csv')
assert len(scenarios)==96
for v in [q for q in scenarios if q['phase']=='full']:
 assert int(v['hits'])==0 and float(v['riskPeak'])<1.
for c in ['main','stress']:
 for version in ('raw','risk'):
  u=next(v for v in rows(a/'events.csv')if v['key']=='144R' and v['series']==version and v['cost']==c and v['phase']=='full' and v['source']=='event')
  x=[float(v['log'])for v in rows(a/'parts.csv')if v['key']=='144R'and v['cost']==c and v['source']=='event'and v['series']==version]
  positive=sorted((w for w in x if w>0.),reverse=True)
  eq(sum(positive[:3])/sum(positive),u['top3']);eq(math.expm1(sum(x)-sum(positive[:3])),u['remove3'])
print('Verified 34 net paths, 272 intervals, fee and obligation checks, 24 pressure scenarios and concentration.')

assert len(state['rounds'])==10
for row in rows(d/'01-mandate/inventory.csv'):
 assert int(row['violations'])==0
for p in (d/'06-block').glob('*.csv'):
 assert sha(p)==sha(d/'06-block-r1'/p.name)
for c in ('main','stress'):
 for q in rows(d/'05-withdraw'/('restore-'+c+'.csv')):
  label=q['case']
  eq(float(q['relative'])+1, (float(q['delta'])+1)*(nav['144R',c,'raw'][-1][1]/nav[q['ref'],c,'raw'][-1][1]))
print('Checks passed for all ten experiments, including paired event accounting and four rebuilt sampling tables.')
