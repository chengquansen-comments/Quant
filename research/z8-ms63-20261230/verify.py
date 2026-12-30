"""Offline standard-library verification for MS63–68."""
from pathlib import Path
import csv,json,math,datetime,hashlib
base=Path(__file__).resolve().parent
r=base/'data/local/soxs_template';h=r/'research/z8-ms63-68_20261230'
cat=r/'backtest_catalog'/h.name
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(f):
 with f.open(encoding='utf-8-sig')as fd:return list(csv.DictReader(fd))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1e-8,abs_tol=1e-10),(x,y)
if not __debug__:raise ValueError('Enable assertions')
for file,tag in read(base/'manifest.json').items():assert sha(base/file)==tag,file
binding=read(cat/'MSW.binding.json')
for label,f in [('html',cat/'MSW.html'),('report',h/'report.md'),('state',h/'state.json')]:assert sha(f)==binding[label]
assert sha(base/'tools/soxs_template'/binding['file'])==binding['code']
for folder,tag in binding['seals'].items():
 d=h/folder;assert sha(d/'results.json')==tag
 t=read(d/'results.json');assert t['protocol_sha256']==sha(d/'protocol.json')
 for k,v in t['artifacts_sha256'].items():assert sha(d/k)==v,k
 for k,v in read(d/'protocol.json')['data_visibility']['code'].items():assert sha(base/'tools/soxs_template'/k)==v,k
audit=h/'04-audit-r1'
paths={}
for v in rows(audit/'daily.csv'):
 a=paths.setdefault((v['key'],v['cost']),[('2021-05-03',1.)])
 assert v['day']==a[-1][0] and v['end']>v['day']
 eq(a[-1][1]*(1+sum(float(v[k])for k in ('crypto','semi','third'))),v['nav'])
 a.append((v['end'],float(v['nav'])))
assert len(paths)==38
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
Z=r/'research/z8-ms53-62_20261230'
P=h/'01-exact-r2'
for k,v in read(Z/'16-neighbor-r2/protocol.json')['parameters']['snapshot'].items():assert sha(Z/'16-neighbor-r1'/k)==v
import zipfile,hashlib
def arrays(f):
 with zipfile.ZipFile(f)as z:return {n:hashlib.sha256(z.read(n)).hexdigest()for n in z.namelist()}
pairs=0;counts=0
for par,side in [('61','L'),('62b','J')]:
 for c in ('main','stress'):
  rr=(Z/'09-MS61'/f'{c}-61.npz' if side=='L'else Z/'11-neighbors'/f'{c}-62b.npz')
  assert arrays(P/f'{c}-63{side}.npz')==arrays(rr)
  for s in ('normal','single','stuck','half','exOil','half3','native'):
   if side=='J':a=arrays(Z/'16-neighbor-r1'/f'{c}-{s}.npz')
   else:
    a=arrays(Z/'12-stress'/f'{s}-{c}-61.npz') if s!='single' else {}
    if s in ('normal','stuck','single'):
     m='late' if s=='normal'else s
     a.update(arrays(Z/'09-MS61'/f'{m}-{c}-61.npz'))
   x=arrays(P/f'{s}-{c}-63{side}.npz')
   assert x==a,(par,c,s,[j for j in a if a[j]!=x.get(j)])
   pairs+=1;counts+=len(x)
assert (pairs,counts)==(28,598)
print('Reproduced original serialized arrays',pairs,counts)
for v in rows(audit/'risk.csv'):
 assert int(v['hits'])==int(v['remain'])+int(v['added'])
 assert int(v['before'])==int(v['avoided'])+int(v['remain'])
assert len(rows(audit/'review.csv'))==10
print('Verified',len(paths),'paths',n,'windows and paired risk data')
