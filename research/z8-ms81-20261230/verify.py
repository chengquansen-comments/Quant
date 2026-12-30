"""Offline standard-library verification for MS81–90."""
from pathlib import Path
import csv,json,math,datetime,hashlib
base=Path(__file__).resolve().parent
r=base/'data/local/soxs_template';h=r/'research/z8-ms81-87_20261230'
cat=r/'backtest_catalog'/h.name
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(f):
 with f.open(encoding='utf-8-sig')as fd:return list(csv.DictReader(fd))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1e-8,abs_tol=1e-10),(x,y)
if not __debug__:raise ValueError('Enable assertions')
for file,tag in read(base/'manifest.json').items():assert sha(base/file)==tag,file
binding=read(cat/'MSX.binding.json')
for label,f in [('html',cat/'MSX.html'),('report',h/'report.md'),('state',h/'state.json')]:assert sha(f)==binding[label]
assert sha(base/'tools/soxs_template'/binding['file'])==binding['code']
for folder,tag in binding['seals'].items():
 d=h/folder;assert sha(d/'results.json')==tag
 t=read(d/'results.json');assert t['protocol_sha256']==sha(d/'protocol.json')
 for k,v in t['artifacts_sha256'].items():assert sha(d/k)==v,k
 for k,v in read(d/'protocol.json')['data_visibility']['code'].items():assert sha(base/'tools/soxs_template'/k)==v,k
audit=h/'04-audit'
paths={}
for v in rows(audit/'daily.csv')+rows(h/'08-review'/'daily.csv'):
 a=paths.setdefault((v['key'],v['cost']),[('2021-05-03',1.)])
 assert v['day']==a[-1][0] and v['end']>v['day']
 eq(a[-1][1]*(1+sum(float(v[k])for k in ('crypto','semi','third'))),v['nav'])
 a.append((v['end'],float(v['nav'])))
assert len(paths)==50
n=0
for v in rows(audit/'metrics.csv')+rows(h/'08-review'/'metrics.csv'):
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
for row in rows(audit/'risk.csv'):
 assert int(row['hits'])==int(row['added'])+int(row['remain'])
 assert int(row['before'])==int(row['avoided'])+int(row['remain'])
assert len(rows(audit/'review.csv'))==6
for c in ['main','stress']:
 for v in rows(h/'03-controls'/('equal-'+c+'.csv')):
  eq(v['gap'],abs(float(v['gross'])-float(v['otherGross'])))
  assert bool(int(v['matched']))==(float(v['gap'])<=.001)
 for v in rows(h/binding['minute']/('summary-'+c+'.csv')):
  assert float(v['maxSubmittedError'])<1e-5 and float(v['maxCloseError'])<1e-5
  assert int(v['n'])==1300
 for v in rows(h/binding['minute']/('detail-'+c+'.csv')):
  eq(sum(float(v[k])for k in ('held','oldV','remainingC')),v['reserved'])
assert n==300
for v in rows(h/'08-review'/'minute.csv'):
 assert int(v['minutes'])==2723100 and max(float(v[k]) for k in ['maxSubmittedError','maxCloseError'])<1e-5
 if v['case']=='half' and v['stage']=='pending':
  assert int(v['pendingMinutes'])=={'69L':{'main':875,'stress':893},'85':{'main':47,'stress':44},'90':{'main':0,'stress':0}}[v['key']][v['cost']]
for v in rows(h/'08-review'/'union.csv'):
 if v['power']=='1.3'and v['key']in ('85','90','84'):assert int(v['hits'])==0
for v in rows(h/'08-review'/'pbo.csv'):
 if v['blocks']=='8'and v['scope']=='all':eq(v['pbo'],{'full':36,'pre':40,'post':68}[v['phase']]/70)
for c in ('main','stress'):
 l=paths['69L',c];fresh=paths['85',c];j=paths['69J',c]
 assert fresh[-1][1]>l[-1][1]and fresh[-1][1]<j[-1][1]
 assert fresh[1091][0]=='2025-09-05'and fresh[-1][1]/fresh[1091][1]<l[-1][1]/l[1091][1]
print('Verified',len(paths),'paths,',n,'windows, pressure, matching, and intraday ledger identity')
