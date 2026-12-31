"""MS177–179 read-only audit using only Python's standard library."""
from pathlib import Path
import hashlib, math, json, statistics, csv, zipfile, struct
if not __debug__:raise ValueError('请启用断言')
root=Path(__file__).resolve().parent
r=root/'data/local/soxs_template'
d=r/'research/z8-ms177-179_20261231'
a=d/'06-metrics';cat=r/'backtest_catalog'/d.name
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(f):
 with f.open(encoding='utf-8-sig')as fp:return list(csv.DictReader(fp))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-10),(x,y)
def floats(path,key):
 with zipfile.ZipFile(path)as z:b=z.read(key+'.npy')
 assert b[:8]==b'\x93NUMPY\x01\x00'
 i=10+struct.unpack_from('<H',b,8)[0];assert b'<f8' in b[:i]
 return struct.unpack('<'+str((len(b)-i)//8)+'d',b[i:])
for file,h in read(root/'manifest.json').items():assert sha(root/file)==h,file
b=read(cat/'MS179.binding.json')
for field,f in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS179.html'),('code',root/'tools/soxs_template'/b['file'])]:assert sha(f)==b[field]
for name,h in b['seals'].items():
 p=d/name
 assert sha(p/'results.json')==h
 res=read(p/'results.json');assert res['protocol_sha256']==sha(p/'protocol.json')
 for file,v in res['artifacts_sha256'].items():assert sha(p/file)==v,file
 for file,v in read(p/'protocol.json')['data_visibility']['code'].items():assert sha(root/'tools/soxs_template'/file)==v,file
 record=read(cat/name/'backtest_record.json')['artifacts_sha256']
 assert record['results']==h and record['protocol']==res['protocol_sha256']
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
metrics=rows(a/'metrics.csv');assert len(metrics)==432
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
  flag=next(t for name in ['01-release','02-pool','03-slim'] for t in rows(d/name/('fit-'+v['cost']+'.csv')) if t['key']==v['key'])
  x,y=float(v['vol']),float(v['baseVol'])
  gap=abs((y/x if flag['high']=='157T'else x/y)-1.)
  eq(flag['gap'],gap);assert int(flag['matched'])==(gap<=.005)
stage={'177C':'01-release','177L':'01-release','178D':'02-pool','178P':'02-pool','179X':'03-slim','179S':'03-slim'}
checks=rows(d/'04b-slow/scenarios.csv')
for q in checks:
 if q['phase']!='full' or q['case']!='slow' or q['key']not in stage:continue
 k=q['key'];c=q['cost'];t=q['series'];f=d/stage[k]/(c+'-'+k+('-slow.npz'if t=='raw'else '-slowfit.npz'))
 v=floats(f,'nav');cal=floats(f,'cal')
 eq(v[-1]/v[0],q['multiple']);eq(dd(cal),q['dd']);eq((v[-1]/v[0])**(365.25/2047.)-1,q['cagr'])
 eq(float(q['cagr'])/dd(v),q['calmar'])
 normal=nav[k,c,t]
 eq(v[-1]/v[0]*normal[0][1]/normal[-1][1]-1,q['own'])
 old=floats(f,'prior');risk=floats(f,'decision')[22::24];goal=floats(f,'third');cap=floats(f,'room')[4::6]
 assert len(old)==len(risk)==len(goal)==len(cap)==1300
 assert all(w+1.e-9>=max(o,g)and h+1.e-9>=o for w,o,g,h in zip(risk,old,goal,cap))
s=read(d/'state.json')
assert s['rounds']==['177C','178D','179X']and not s['promoted']and not s['orders']
for c in ('main','stress'):
 sc=rows(d/'04-stress'/('scenes-'+c+'.csv'));assert len(sc)==8*6*4
 days=rows(d/'04-stress'/('daily-'+c+'.csv'));assert len(days)==8*6*1300
 for row in sc:
  if row['phase']!='full':continue
  x=[float(v['pressure'])for v in days if v['series']==row['series']and v['key']==row['key']and v['case']==row['case']]
  eq(max(x),row['pressure']);eq(sum(j>=1 for j in x),row['hits'])
 for row in rows(d/'04d-exit-clock'/('results-'+c+'.csv')):
  if row['phase']!='full':continue
  f=d/'04d-exit-clock'/(c+'-'+row['key']+'-delay'+row['delay']+'.npz')
  v=floats(f,'nav');eq(v[-1]/v[0],row['multiple'])
  hold=floats(f,'pauseTest')
  eq(sum(hold[1::4]),row['paused'])
  for i in range(0,len(hold),4):
   if hold[i+1]:eq(hold[i+2],hold[i+3])
 assert len([v for v in rows(d/'05-replay'/('test-'+c+'.csv'))if v['typ']=='event'and v['phase']=='full'])==14
p=next(v for v in rows(d/'07-audit/pbo.csv')if v['scope']=='union' and v['phase']=='full' and v['blocks']=='8')
assert int(p['total'])==707
print('Verified',len(b['seals']),'sealed stages, 44 NAV series, 432 comparisons, exit delays, 8 stress scenarios, 14 withdrawals, 707 trials')
