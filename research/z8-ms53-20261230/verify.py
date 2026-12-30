"""Offline standard-library verification for MS53–62."""
from pathlib import Path
import csv,json,math,datetime,hashlib
base=Path(__file__).resolve().parent
r=base/'data/local/soxs_template';h=r/'research/z8-ms53-62_20261230'
cat=r/'backtest_catalog'/h.name
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(f):
 with f.open(encoding='utf-8-sig')as fd:return list(csv.DictReader(fd))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1e-8,abs_tol=1e-10),(x,y)
if not __debug__:raise ValueError('Enable assertions')
for file,tag in read(base/'manifest.json').items():assert sha(base/file)==tag,file
binding=read(cat/'MSV.binding.json')
for label,f in [('html',cat/'MSV.html'),('report',h/'report.md'),('state',h/'state.json')]:assert sha(f)==binding[label]
assert sha(base/'tools/soxs_template/z8_msv_report_r2.py')==binding['code']
for folder,tag in binding['seals'].items():
 d=h/folder;assert sha(d/'results.json')==tag
 t=read(d/'results.json');assert t['protocol_sha256']==sha(d/'protocol.json')
 for k,v in t['artifacts_sha256'].items():assert sha(d/k)==v,k
 for k,v in read(d/'protocol.json')['data_visibility']['code'].items():assert sha(base/'tools/soxs_template'/k)==v,k
audit=h/'15-performance'
paths={}
for v in rows(audit/'daily.csv'):
 a=paths.setdefault((v['key'],v['cost']),[('2021-05-03',1.)])
 assert v['day']==a[-1][0] and v['end']>v['day']
 eq(a[-1][1]*(1+sum(float(v[k])for k in ('crypto','semi','third'))),v['nav'])
 a.append((v['end'],float(v['nav'])))
assert len(paths)==34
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
assert len(binding['seals'])==20
for i in range(1,11):
 folder=h/f'{i:02d}-MS{i+52}'
 assert (folder/'review.md').exists()and read(folder/'results.json')['results']['review']==(folder/'review.md').read_text(encoding='utf-8').strip()
 assert len(rows(folder/'execution.csv'))==6
for k,v in read(h/'16-neighbor-r2/protocol.json')['parameters']['snapshot'].items():assert sha(h/'16-neighbor-r1'/k)==v
for d in ['14-cross-r1','15-evidence']:
 for row in rows(h/d/'pressure.csv'):
  assert int(row['hits'])==int(row['added'])+int(row['remain'])
  assert int(row['before'])==int(row['avoided'])+int(row['remain'])
 for row in rows(h/d/'cash.csv'):
  eq(float(row['coin'])+float(row['semi'])+float(row['third']),row['net'])
for v in rows(h/'00-ledger-r1/reconciliation.csv'):assert float(v['errorU'])<1e-9
for v in rows(h/'00-parity/off.csv'):eq(v['error'],0)
for v in rows(h/'15-evidence/order.csv'):
 assert int(float(v['overlap']))<=int(float(v['swap']))
for c in ['main','stress']:
 for folder in ['13-controls-r1','16-neighbor-r2']:
  for v in rows(h/folder/('matched-'+c+'.csv')):
   eq(v['gap'],abs(float(v['gross'])-float(v['otherGross'])))
   assert bool(int(v['matched']))==(float(v['gap'])<=.001)
assert len(rows(h/'15-evidence/gates.csv'))==10
print('Verified 10 reviews,',len(paths),'paths and',n,'windows, cash, stress and exposure checks')
