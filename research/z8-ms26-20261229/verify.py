"""Offline standard-library verification for MS26–40."""
from pathlib import Path
import csv,json,math,datetime,hashlib
base=Path(__file__).resolve().parent
r=base/'data/local/soxs_template';h=r/'research/z8-ms26-35_20261229'
cat=r/'backtest_catalog'/h.name
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(f):
 with f.open(encoding='utf-8-sig')as fd:return list(csv.DictReader(fd))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1e-8,abs_tol=1e-10),(x,y)
if not __debug__:raise ValueError('Enable assertions')
for file,tag in read(base/'manifest.json').items():assert sha(base/file)==tag,file
binding=read(cat/'MSR.binding.json')
for label,f in [('html',cat/'MSR.html'),('report',h/'report.md'),('state',h/'state.json')]:assert sha(f)==binding[label]
for folder,tag in binding['seals'].items():
 d=h/folder;assert sha(d/'results.json')==tag
 t=read(d/'results.json');assert t['protocol_sha256']==sha(d/'protocol.json')
 for k,v in t['artifacts_sha256'].items():assert sha(d/k)==v,k
 for k,v in read(d/'protocol.json')['data_visibility']['code'].items():assert sha(base/'tools/soxs_template'/k)==v,k
audit=h/'04-review'
paths={}
for v in rows(audit/'daily.csv'):
 a=paths.setdefault((v['key'],v['cost']),[('2021-05-03',1.)])
 assert v['day']==a[-1][0] and v['end']>v['day']
 eq(a[-1][1]*(1+sum(float(v[k])for k in ('crypto','semi','third'))),v['nav'])
 a.append((v['end'],float(v['nav'])))
assert len(paths)==26
n=0
for v in rows(audit/'metrics.csv'):
 key=v['key'],v['cost']
 if key not in paths:continue
 a=paths[key];assert len(a)==1410
 ds=[x[0]for x in a];i,j=ds.index(v['start']),ds.index(v['end'])
 years=(datetime.date.fromisoformat(ds[j])-datetime.date.fromisoformat(ds[i])).days/365.25
 peak=dd=0
 for _,x in a[i:j+1]:
  peak=max(peak,x);dd=max(dd,1-x/peak)
 ann=(a[j][1]/a[i][1])**(1/years)-1
 eq(ann,v['cagr']);eq(ann/dd,v['calmar']);n+=1
for folder,tag in binding['failures'].items():
 d=h/folder;assert sha(d/'failed_run.json')==tag
 assert read(d/'failed_run.json')['protocol_sha256']==sha(d/'protocol.json')
screen=rows(audit/'screen.csv')
assert len(screen)==8 and all(v['preserved']=='False'for v in screen)
for v in rows(h/'07-limit/pressure.csv'):
 eq(sum(float(v[k])for k in ('crypto','semi','third')),v['total'])
 eq(sum(float(v[k])for k in ('BTC','ETH','SOL','HYPE')),v['crypto'])
 eq(sum(float(v[k])for k in ('V1','V2','V3')),v['semi'])
for c in ('main','stress'):
 for v in rows(h/'01-facts'/(c+'.csv')):assert float(v['error'])==0
 for v in rows(h/'03-test-r1'/('matched-'+c+'.csv')):
  assert int(v['matched'])==1 and float(v['gap'])<=.001
  eq(float(v['gap']),abs(float(v['gross'])-float(v['otherGross'])))
 for v in rows(h/'03-test-r1'/('withdraw-'+c+'.csv')):
  if v['phase']=='full'and v['key']=='29'and v['case']==c+'3':assert float(v['relative'])<0
 for v in rows(h/'05-extra'/('paired-'+c+'.csv')):
  assert math.isfinite(float(v['relative']))
print('Verified',len(paths),'paths',n,'windows, all matched replays, pressure and reference checks')
