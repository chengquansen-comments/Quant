"""Standard-library offline audit of public simulation evidence only."""
from pathlib import Path
import datetime,csv,json,math,statistics,hashlib
if not __debug__:raise ValueError('Assertions required')
root=Path(__file__).resolve().parent
r=root/'data/local/soxs_template'
d=r/'research/z8-ms163-166_20261231'
a=d/'05b-metrics';cat=r/'backtest_catalog'/d.name
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(f):
 with f.open(encoding='utf-8-sig')as fp:return list(csv.DictReader(fp))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-10),(x,y)
for file,h in read(root/'manifest.json').items():assert sha(root/file)==h,file
b=read(cat/'MS166.binding.json')
for field,f in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS166.html'),('code',root/'tools/soxs_template'/b['file'])]:assert sha(f)==b[field]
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
  k=v['key'],v['cost'],v['series']
  q=out.setdefault(k,[])
  assert len(q)==int(v['i'])
  q.append((v['day'],float(v['nav'])))
 return out
nav=group('nav.csv');calendar=group('calendar.csv')
assert len(nav)==len(calendar)==44
def dd(x):
 top=worst=0.
 for n in x:
  top=max(top,n);worst=max(worst,1.-n/top)
 return worst
def vol(x):return statistics.stdev(y/v-1. for v,y in zip(x,x[1:]))*math.sqrt(252.)
metrics=rows(a/'metrics.csv');assert len(metrics)==256
for v in metrics:
 k=v['key'],v['cost'],v['series']
 ref=v['ref'],v['cost'],v['series']
 paths=nav[k];daily=calendar[k]
 assert len(paths)==1410 and len(daily)==2048 and paths[1091][0]=='2025-09-05'
 l,h=[next(i for i,t in enumerate(paths)if t[0]==v[f])for f in ['start','end']]
 i,j=[next(i for i,t in enumerate(daily)if t[0]==v[f])for f in ['start','end']]
 for g,fields in [(k,('cagr','calmar','vol','dd')),(ref,('refCAGR','refCM','baseVol','refDD'))]:
  x=[u[1]for u in nav[g][l:h+1]]
  ann=(x[-1]/x[0])**(365.25/(j-i))-1.
  for field,val in zip(fields,[ann,ann/dd(x),vol(x),dd([u[1]for u in calendar[g][i:j+1]])]):eq(val,v[field])
 eq((paths[h][1]/paths[l][1])/(nav[ref][h][1]/nav[ref][l][1])-1,v['relative'])
 if v['phase']=='design'and v['series']=='risk':
  gap=max(float(v['vol']),float(v['baseVol']))/min(float(v['vol']),float(v['baseVol']))-1.
  flag=next(t for t in rows(d/'05a-locked'/('fit-'+v['cost']+'.csv'))if t['key']==v['key'])
  assert bool(int(flag['matched']))==(abs(float(flag['gap']))<=.005)
  assert abs(gap-abs(float(flag['gap'])))<.0001
s=read(d/'state.json')
assert s['rounds']==['163W','164D','163W']and not s['promoted'] and not s['orders']
assert not s['evaluation']['qualified']
for c in ('main','stress'):
 triggered=[v for v in rows(a/'days.csv')if v['cost']==c and v['key']=='163W' and int(v['active'])]
 assert len(triggered)==48
 matches=[v for v in rows(d/'05c-effects/timing.csv')if v['cost']==c and v['key']=='163W' and v['phase']=='full' and v['direction']=='all']
 eq(sum(float(v['cash'])for v in triggered),matches[0]['net'])
 scenes=rows(d/'05-pressure'/('scenes-'+c+'.csv'))
 assert len(scenes)==11*4*4
 test=rows(d/'06-tests'/('test-'+c+'.csv'))
 assert len([v for v in test if v['typ']=='event' and v['phase']=='full'])==14
 assert sum(int(x['n']) for x in rows(d/'06-tests/walk.csv')if x['method']=='expand')==884
p=next(v for v in rows(d/'07-audit/pbo.csv')if v['scope']=='union' and v['phase']=='full' and v['blocks']=='8')
assert int(p['total'])==666
print('OK',len(b['seals']),'seals, 44 NAV series, 256 comparisons, 48 step changes per cost, 11 scenarios, 14 withdrawals, 666 trials')
