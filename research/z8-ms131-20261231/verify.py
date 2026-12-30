"""Offline MS131–135 checks. Only the Python standard library is needed."""
from pathlib import Path
import datetime,json,csv,math,hashlib
if not __debug__:raise ValueError('Assertions required')
root=Path(__file__).resolve().parent
r=root/'data/local/soxs_template'
d=r/'research/z8-ms131-135_20261231'
a=d/'08-audit-r1';cat=r/'backtest_catalog'/d.name
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(p):
 with p.open(encoding='utf-8-sig')as file:return list(csv.DictReader(file))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-10),(x,y)
for file,h in read(root/'manifest.json').items():assert sha(root/file)==h,file
b=read(cat/'MS135.binding.json')
for field,f in [('report',d/'report.md'),('calendar',cat/'calendar.csv'),('state',d/'state.json'),('html',cat/'MS135.html'),('code',root/'tools/soxs_template'/b['file'])]:assert sha(f)==b[field]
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
paths={}
for v in rows(a/'daily.csv'):
 x=paths.setdefault((v['key'],v['cost']),[('2021-05-03',1.,0.)])
 assert x[-1][0]==v['day']<v['end']
 ret=sum(float(v[k])for k in ['crypto','v7','third'])
 eq(x[-1][1]*(1+ret),v['nav'])
 x.append((v['end'],float(v['nav']),ret))
assert len(paths)==42
cal=rows(cat/'calendar.csv')
cd=[u['day']for u in cal]
assert len(cd)==2048 and all((datetime.date.fromisoformat(y)-datetime.date.fromisoformat(x)).days==1 for x,y in zip(cd,cd[1:]))
stats=rows(a/'metrics.csv');assert len(stats)==294
for v in stats:
 key,c=v['key'],v['cost'];x=paths[key,c];ds=[z[0]for z in x]
 assert len(x)==1410 and ds[1091]=='2025-09-05' and ds[-1]=='2026-12-10'
 i,j=ds.index(v['start']),ds.index(v['end']);l,h=cd.index(ds[i]),cd.index(ds[j])
 assert j-i==int(v['n'])
 equity=[q[1]for q in x[i:j+1]]
 m=equity[-1]/equity[0];eq(m,v['multiple'])
 ann=m**(365.25/(h-l))-1;eq(ann,v['cagr'])
 def loss(values):
  peak=dd=0.
  for t in values:peak=max(peak,t);dd=max(dd,1-t/peak)
  return dd
 eq(ann/loss(equity),v['calmar'])
 daily=[float(q[key+'-'+c])for q in cal[l:h+1]]
 eq(daily[0],equity[0]);eq(daily[-1],equity[-1]);eq(loss(daily),v['dd'])
 rr=[t[2]for t in x[i+1:j+1]]
 eq(sum(rr)*math.sqrt(252/len(rr)/sum(min(0.,t)**2 for t in rr)),v['sortino'])
 eq(m/(paths['124E',c][j][1]/paths['124E',c][i][1])-1,v['relative'])
for c in ('main','stress'):
 assert paths['131C',c]==paths['134E',c] and paths['134C',c]==paths['134F',c]
 for v in rows(d/'06-replay'/('match-'+c+'.csv')):
  if v['phase']=='full':eq(abs(float(v['gross'])-float(v['otherGross'])),v['gap'])
  if v['phase']=='full':
   assert (float(v['gap'])<=.00010)==bool(int(v['matched']))
 entries=rows(d/'06-replay'/('receipts-'+c+'.csv'))
 assert len(entries)==1300 and max(float(v['maxError']) for v in entries[:-1])<1.e-7
 assert sum(int(v['hits']) for v in rows(a/'risk_days.csv') if v['key']=='129E' and v['source']=='all' and v['phase']=='full'and v['cost']==c)==0
for v in rows(a/'minutes.csv'):
 assert int(v['minutes'])==2723100 and max(float(v[k])for k in ('maxSubmit','maxClose'))<1.e-5
assert read(d/'state.json')['promoted'] is False
assert read(d/'state.json')['leaders']==['131C','131C','131C','134C']
assert sum(int(v['thirdTrials'])for v in rows(d/'07-inventory/inventory.csv'))==52000
assert sum(int(v['coreTrials'])for v in rows(d/'07-inventory/inventory.csv'))==364000
print('Verified',len(paths),'net paths,',len(stats),'windows, decisions, custody, equivalent path and pressure traces')


events=rows(a/'daily_authority.csv')
assert len(events)==1300*12
for x in events:
 eps=1.e-8
 assert float(x['used'])<=float(x['remainingAtOpen'])+eps
 assert float(x['newLimit'])<=.975+eps
 if float(x['approved'])>eps: assert float(x['confirmedCrypto'])>0
 assert abs(float(x['remainingAtOpen'])-float(x['newRisk']))<eps
assert all(abs(float(x['expected'])-float(x['observed']))<1.e-9 for x in rows(d/'07-inventory/proof_test.csv'))
print('Verified confirmed net reductions, remaining risk and price-only/partial/overlap tests')
