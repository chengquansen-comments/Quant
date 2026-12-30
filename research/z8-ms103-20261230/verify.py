"""Offline verification for MS103–114, using the Python standard library only."""
from pathlib import Path
import csv,json,math,datetime,hashlib
if not __debug__:raise ValueError('Enable assertions')
root=Path(__file__).resolve().parent
top=root/'data/local/soxs_template'
y=top/'research/z8-ms103-114_20261230'
cat=top/'backtest_catalog'/y.name
a=y/'15-comparison'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(f):
 with f.open(encoding='utf-8-sig')as fd:return list(csv.DictReader(fd))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1e-8,abs_tol=1e-10),(x,y)
for file,d in read(root/'manifest.json').items():assert sha(root/file)==d,file
b=read(cat/'MTA.review.binding.json')
assert sha(cat/'MTA.binding.json')==b['source'] and sha(root/'tools/soxs_template/z8_mta_copyedit.py')==b['editor']
for k,v in [('html',cat/'MTA.review.html'),('report',y/'review.md'),('state',y/'state.json'),('code',root/'tools/soxs_template'/b['file'])]:
 assert sha(v)==b[k]
for p,d in b['seals'].items():
 v=y/p;assert sha(v/'results.json')==d
 t=read(v/'results.json');assert t['protocol_sha256']==sha(v/'protocol.json')
 for f,h in t['artifacts_sha256'].items():assert sha(v/f)==h
 for f,h in read(v/'protocol.json')['data_visibility']['code'].items():assert sha(root/'tools/soxs_template'/f)==h
for p,d in b['failures'].items():assert sha(y/p/'failed_run.json')==d
assert sha(cat/'MTA.calendar.csv')==b['calendar']
cal=rows(cat/'MTA.calendar.csv')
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
assert len(paths)>=40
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
for n in range(103,115):
 folder=y/f'{n-102:02d}-MS{n}'
 r=read(folder/'results.json')['results']
 z=[v for v in stats if v['phase']=='full'and v['key']==str(n)]
 for tag in ['cagr','calmar','sortino']:eq(r[tag],min(float(x[tag]) for x in z))
for v in rows(a/'minute.csv'):
 assert int(v['minutes'])==2723100 and max(float(v[f]) for f in ['maxSubmit','maxClose'])<1.e-5
for c in ('main','stress'):
 for v in rows(y/'14-falsify'/('equal-'+c+'.csv')):
  eq(v['gap'],abs(float(v['gross'])-float(v['otherGross'])))
  assert bool(int(v['matched']))==(float(v['gap'])<=.001)
data=rows(a/'screen.csv')
assert len(data)==12*2*3*4
for rec in data:assert int(rec['n'])==2723100
for rec in rows(a/'attribution.csv'):
 if rec['condition']=='all':
  key,c,b=rec['key'],rec['cost'],rec['ref']
  i,j={'original':(109,1409),'dual':(109,1091),'post':(1091,1409)}[rec['phase']]
  tot=lambda k:paths[k,c][j][1]/paths[k,c][i][1]
  eq(tot(key)/tot(b)-1,rec['growth'])
  eq(sum(float(rec[n])for n in ['crypto','semi','third']),rec['cash'])
for c in ('main','stress'):
 for k in ('102','69J','85','109'):
  q=[z for z in rows(y/'17-native'/'orders.csv')if z['cost']==c and z['key']==k]
  v=next(z for z in rows(y/'17-native'/'timing.csv')if z['cost']==c and z['key']==k and z['scope']=='any')
  eq(sum(float(x['nominal'])for x in q)*float(v['ratio']),sum(float(x['filled'])for x in q))
  eq(sum(float(x['remaining'])for x in q),v['missing'])
  assert len(q)==int(v['orders'])
assert not read(y/'state.json')['promoted']
print('Verified',len(paths),'paths,',len(stats),'CAGR/Calmar/Sortino intervals and all twelve round reviews')
