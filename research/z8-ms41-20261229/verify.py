"""Offline standard-library verification for MS41–52."""
from pathlib import Path
import csv,json,math,datetime,hashlib
base=Path(__file__).resolve().parent
r=base/'data/local/soxs_template';h=r/'research/z8-ms41-50_20261229'
cat=r/'backtest_catalog'/h.name
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(f):
 with f.open(encoding='utf-8-sig')as fd:return list(csv.DictReader(fd))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1e-8,abs_tol=1e-10),(x,y)
if not __debug__:raise ValueError('Enable assertions')
for file,tag in read(base/'manifest.json').items():assert sha(base/file)==tag,file
binding=read(cat/'MSU.binding.json')
for label,f in [('html',cat/'MSU.html'),('report',h/'report.md'),('state',h/'state.json')]:assert sha(f)==binding[label]
assert sha(h/'opportunity.csv')==binding['opportunity']
for folder,tag in binding['seals'].items():
 d=h/folder;assert sha(d/'results.json')==tag
 t=read(d/'results.json');assert t['protocol_sha256']==sha(d/'protocol.json')
 for k,v in t['artifacts_sha256'].items():assert sha(d/k)==v,k
 for k,v in read(d/'protocol.json')['data_visibility']['code'].items():assert sha(base/'tools/soxs_template'/k)==v,k
audit=h/'05-audit-r2'
paths={}
for v in rows(audit/'daily.csv'):
 a=paths.setdefault((v['key'],v['cost']),[('2021-05-03',1.)])
 assert v['day']==a[-1][0] and v['end']>v['day']
 eq(a[-1][1]*(1+sum(float(v[k])for k in ('crypto','semi','third'))),v['nav'])
 a.append((v['end'],float(v['nav'])))
assert len(paths)==24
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
for k,v in read(h/'03-native'/'protocol.json')['parameters']['snapshot'].items():assert sha(h/'03-fill-r1'/k)==v
screen=rows(audit/'screen.csv')
assert len(screen)==7 and not any(v['qualified']=='True'for v in screen)
for row in rows(audit/'shock.csv'):
 assert int(row['hits'])==int(row['added'])+int(row['remain'])
 assert int(row['before'])==int(row['avoided'])+int(row['remain'])
for row in rows(audit/'arrival.csv'):
 assert float(row['overlap'])<=float(row['swap'])
 assert float(row['maxFirst'])<=float(row['maxOrder'])+1e-8
for c in ('main','stress'):
 for folder,label in [('04-challenge','matched'),('06-pair','equal'),('07-neighbor-r1','match')]:
  for v in rows(h/folder/(label+'-'+c+'.csv')):
   eq(v['gap'],abs(float(v['gross'])-float(v['otherGross'])))
   assert bool(int(v['matched']))==(float(v['gap'])<=.001)
print('Verified',len(paths),'paths',n,'windows, matched replays, overlap and all archived seals')
