"""Offline verification for MS119–120, using the Python standard library only."""
from pathlib import Path
import csv,json,math,datetime,hashlib
if not __debug__:raise ValueError('Enable assertions')
root=Path(__file__).resolve().parent
top=root/'data/local/soxs_template'
y=top/'research/z8-ms119-120_20261230'
cat=top/'backtest_catalog'/y.name
a=y/'05-audit-r1'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(f):
 with f.open(encoding='utf-8-sig')as fd:return list(csv.DictReader(fd))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1e-8,abs_tol=1e-10),(x,y)
for file,d in read(root/'manifest.json').items():assert sha(root/file)==d,file
b=read(cat/'MTC.binding.json')
for k,v in [('html',cat/'MTC.html'),('report',y/'report.md'),('state',y/'state.json'),('code',root/'tools/soxs_template'/b['file'])]:
 assert sha(v)==b[k]
for p,d in b['seals'].items():
 v=y/p;assert sha(v/'results.json')==d
 t=read(v/'results.json');assert t['protocol_sha256']==sha(v/'protocol.json')
 for f,h in t['artifacts_sha256'].items():assert sha(v/f)==h
 for f,h in read(v/'protocol.json')['data_visibility']['code'].items():assert sha(root/'tools/soxs_template'/f)==h
for p,d in b['failures'].items():assert sha(y/p/'failed_run.json')==d
assert sha(cat/'MTC.calendar.csv')==b['calendar']
cal=rows(cat/'MTC.calendar.csv')
caldays=[v['date']for v in cal]
assert len(cal)==2048
assert all((datetime.date.fromisoformat(t)-datetime.date.fromisoformat(s)).days==1 for s,t in zip(caldays,caldays[1:]))
paths={}
for v in rows(a/'daily.csv'):
 x=paths.setdefault((v['key'],v['cost']),[('2021-05-03',1.,0.)])
 assert x[-1][0]==v['day']<v['end']
 ret=sum(float(v[name])for name in ['crypto','v7','third'])
 eq(x[-1][1]*(1+ret),v['nav'])
 x.append((v['end'],float(v['nav']),ret))
assert len(paths)==16
stats=rows(a/'metrics.csv')
assert len(stats)==6*len(paths)
for v in stats:
 x=paths[v['key'],v['cost']]
 assert len(x)==1410 and x[1091][0]=='2025-09-05' and x[-1][0]=='2026-12-10'
 ds=[e[0]for e in x]
 i,j=ds.index(v['start']),ds.index(v['end'])
 assert j-i==int(v['n'])
 age=(datetime.date.fromisoformat(ds[j])-datetime.date.fromisoformat(ds[i])).days/365.25
 mult=x[j][1]/x[i][1];eq(mult,v['multiple'])
 peak=dd=0.
 for _,t,_ in x[i:j+1]:peak=max(peak,t);dd=max(dd,1.-t/peak)
 ann=mult**(1/age)-1
 eq(ann,v['cagr']);eq(ann/dd,v['calmar'])
 ret=[r[2]for r in x[i+1:j+1]]
 eq(sum(ret)*math.sqrt(252/len(ret)/sum(min(0.,t)**2 for t in ret)),v['sortino'])
 assert float(v['dd'])+1.e-9>=dd
 start,end=caldays.index(ds[i]),caldays.index(ds[j])
 key=v['key']+'-'+v['cost']
 seq=[float(z[key]) for z in cal[start:end+1]]
 eq(seq[0],x[i][1]);eq(seq[-1],x[j][1])
 peak=worst=0.
 for z in seq:
  peak=max(peak,z);worst=max(worst,1-z/peak)
 eq(worst,v['dd'])

yroot=y
for c in ('main','stress'):
 for b,k in [('109b','119'),('118','120')]:
  budget=rows(a/'daily.csv')
  series={u:[v for v in budget if v['cost']==c and v['key']==u]for u in [b,k,k+'c',k+'t']}
  for step in (k,k+'c',k+'t'):
   for x,y in zip(series[b],series[step]):
    assert x['day']==y['day']
    eq(y['third'],0)
    eq(y['t'],0)
    eq(y['reserve'],x['reserve'] if step==k+'c' else 0)
  changes=[v for v in rows(a/'decompose.csv')if v['phase']=='full'and v['pair']==k and v['cost']==c]
  assert len(changes)==3
  eq(math.prod(1+float(v['relative'])for v in changes),paths[k,c][-1][1]/paths[b,c][-1][1])
  cash=sum(sum(float(x[h])for h in ['crypto','v7','third'])for x in series[k])-sum(sum(float(x[h])for h in ['crypto','v7','third'])for x in series[b])
  eq(cash*75000,sum(float(v['net'])for v in changes))
 for folder,tolerance in [('03-rebuttal',.001),('06-volatility',.0015)]:
  for v in rows(yroot/folder/('match-'+c+'.csv')):
   u,w=('gross','otherGross') if folder=='03-rebuttal'else ('vol','otherVol')
   eq(v['gap'],abs(float(v[u])-float(v[w])))
   assert bool(int(v['matched']))==(float(v['gap'])<=tolerance)
for v in rows(a/'minute.csv'):assert int(v['minutes'])==2723100 and max(float(v[f])for f in ('maxSubmit','maxClose'))<1.e-5
assert not read(yroot/'state.json')['promoted']
print('Verified',len(paths),'paths,',len(stats),'periods, zero third exposure, reserve and cost bridges, exposure matching and volatility matching.')
