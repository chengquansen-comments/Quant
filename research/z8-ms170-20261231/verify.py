"""MS170–172 verification with only the Python standard library."""
from pathlib import Path
import hashlib, math, json, statistics, csv
if not __debug__:raise ValueError('Assertions required')
root=Path(__file__).resolve().parent
r=root/'data/local/soxs_template'
d=r/'research/z8-ms170-172_20261231'
a=d/'06-metrics-r4';cat=r/'backtest_catalog'/d.name
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(f):
 with f.open(encoding='utf-8-sig')as fp:return list(csv.DictReader(fp))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-10),(x,y)
for file,h in read(root/'manifest.json').items():assert sha(root/file)==h,file
b=read(cat/'MS172.binding.json')
for field,f in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS172.html'),('code',root/'tools/soxs_template'/b['file'])]:assert sha(f)==b[field]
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
 f=p/'failed_run.json';v=read(f)
 assert v['protocol_sha256']==sha(p/'protocol.json')
 if name=='01-cycle':
  assert v['original_sha256']==h and v['path_redacted'] and '<USERPROFILE>' in v['error']
 else:assert sha(f)==h
def group(file):
 out={}
 for v in rows(a/file):
  k=v['key'],v['cost'],v['series']
  q=out.setdefault(k,[])
  assert len(q)==int(v['i'])
  q.append((v['day'],float(v['nav'])))
 return out
nav=group('nav.csv');calendar=group('calendar.csv')
assert len(nav)==len(calendar)==50
def dd(x):
 top=worst=0.
 for n in x:
  top=max(top,n);worst=max(worst,1.-n/top)
 return worst
def vol(x):return statistics.stdev(y/v-1. for v,y in zip(x,x[1:]))*math.sqrt(252.)
metrics=rows(a/'metrics.csv');assert len(metrics)==496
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
 if v['phase']=='design'and v['series']=='risk'and v['ref'].startswith('ref-')and v['key']!='168C':
  flag=next(t for name in ['01-cycle-r1','02-recall-r3','03-lean'] for t in rows(d/name/('fit-'+v['cost']+'.csv')) if t['key']==v['key'])
  x,y=float(v['vol']),float(v['baseVol'])
  gap=abs((y/x if flag['high']=='157T'else x/y)-1.)
  eq(flag['gap'],gap);assert int(flag['matched'])==(gap<=.005)
pos=rows(a/'leverage.csv')
for q in rows(a/'usage.csv'):
 if q['phase']!='full':continue
 p=[v for v in pos if v['cost']==q['cost']and v['key']==q['key']]
 assert len(p)==1300
 eq(sum(int(v['extra'])for v in p),q['count'])
 eq(max(float(v['held'])for v in p),q['maxHeld'])
 eq(sum(float(v['held'])for v in p)/len(p),q['meanHeld'])
 assert max(max(float(v[w])for w in ('crypto','semi'))for v in p)<=1.+float(q['ceiling'])+1.e-8
s=read(d/'state.json')
assert s['rounds']==['170G','171P2','172A'] and not s['promoted']and not s['orders']
assert not s['evaluation']['qualified']
for c in ('main','stress'):
 for folder in ('04-stress',):
  sc=rows(d/folder/('scenes-'+c+'.csv'));assert len(sc)==6*6*4
  days=rows(d/folder/('daily-'+c+'.csv'));assert len(days)==6*6*1300
  for r0 in sc:
   if r0['phase']!='full':continue
   v=[float(q['pressure'])for q in days if q['series']==r0['series']and q['key']==r0['key']and q['case']==r0['case']]
   eq(max(v),r0['pressure']);eq(sum(t>=1. for t in v),r0['hits'])
 for q in rows(d/'00b-settlement'/('parity-'+c+'.csv')):
  for col in ['maxNav','maxTarget','maxThird']:eq(q[col],0)
 sums=rows(d/'04b-lag'/('results-'+c+'.csv'))
 for q in rows(d/'04b-lag'/('effects-'+c+'.csv')):
  base={r['case']:float(r['multiple'])for r in sums if all(r[key]==q[key]for key in ('key','series','phase'))}
  for key,col in [('exit','slow'),('entry','entry'),('both','half3')]:eq(q[key],base[col]/base['normal']-1.)
  eq(q['interaction'],base['half3']*base['normal']/base['slow']/base['entry']-1)
 test=rows(d/'05-replay'/('test-'+c+'.csv'))
 assert len([v for v in test if v['typ']=='event' and v['phase']=='full'])==14
 assert sum(int(x['n'])for x in rows(d/'05-replay/walk.csv')if x['method']=='expand')==884
p=next(v for v in rows(d/'07-audit/pbo.csv')if v['scope']=='union' and v['phase']=='full' and v['blocks']=='8')
assert int(p['total'])==684
print('Verified',len(b['seals']),'sealed stages, 50 NAV series, 496 comparisons, caps and pressure tests, 14 withdrawals, 684 trials')
