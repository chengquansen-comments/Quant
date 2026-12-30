"""Offline standard-library verification for MS69–80."""
from pathlib import Path
import csv,json,math,datetime,hashlib
base=Path(__file__).resolve().parent
r=base/'data/local/soxs_template';h=r/'research/z8-ms69-80_20261230'
cat=r/'backtest_catalog'/h.name
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(f):
 with f.open(encoding='utf-8-sig')as fd:return list(csv.DictReader(fd))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1e-8,abs_tol=1e-10),(x,y)
if not __debug__:raise ValueError('Enable assertions')
for file,tag in read(base/'manifest.json').items():assert sha(base/file)==tag,file
binding=read(cat/'MSZ.binding.json')
for label,f in [('html',cat/'MSZ.html'),('report',h/'report.md'),('state',h/'state.json')]:assert sha(f)==binding[label]
assert sha(base/'tools/soxs_template'/binding['file'])==binding['code']
for folder,tag in binding['seals'].items():
 d=h/folder;assert sha(d/'results.json')==tag
 t=read(d/'results.json');assert t['protocol_sha256']==sha(d/'protocol.json')
 for k,v in t['artifacts_sha256'].items():assert sha(d/k)==v,k
 for k,v in read(d/'protocol.json')['data_visibility']['code'].items():assert sha(base/'tools/soxs_template'/k)==v,k
audit=h/'05-audit'
paths={}
for v in rows(audit/'daily.csv'):
 a=paths.setdefault((v['key'],v['cost']),[('2021-05-03',1.)])
 assert v['day']==a[-1][0] and v['end']>v['day']
 eq(a[-1][1]*(1+sum(float(v[k])for k in ('crypto','semi','third'))),v['nav'])
 a.append((v['end'],float(v['nav'])))
assert len(paths)==36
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
import zipfile
P=h/'02-parity-r2';Z=r/'research/z8-ms63-68_20261230/01-exact-r2'
def arrays(p):
 with zipfile.ZipFile(p)as z:return {n:hashlib.sha256(z.read(n)).hexdigest()for n in z.namelist()}
fields=intervals=0
for c in ('main','stress'):
 for v in rows(P/(c+'.csv')):
  k=v['key'];s=v['case'];ref='63'+k[-1]
  assert int(v['error'])==0
  assert len(arrays(Z/f'{s}-{c}-{ref}.npz'))==int(v['arrays'])
  fields+=int(v['arrays']);intervals+=int(v['n'])
  if s=='normal':assert arrays(P/f'{c}-{k}.npz')==arrays(Z/f'{c}-{ref}.npz')
assert fields==598 and intervals==31576
assert len(rows(h/'03-removal/screen.csv'))==11
for row in rows(audit/'risk.csv'):
 assert int(row['hits'])==int(row['added'])+int(row['remain'])
 assert int(row['before'])==int(row['avoided'])+int(row['remain'])
for c in ['main','stress']:
 for folder in ['05-controls','07-vote']:
  for v in rows(h/folder/('equal-'+c+'.csv')):
   eq(v['gap'],abs(float(v['gross'])-float(v['otherGross'])))
   assert bool(int(v['matched']))==(float(v['gap'])<=.001)
print('Verified',len(paths),'paths,',n,'windows, four parent NAV panels, pressure, matched exposure,',fields,'parity fields counted')
