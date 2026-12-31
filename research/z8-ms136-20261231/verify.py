"""Offline MS136–138 checks. Only the Python standard library is needed."""
from pathlib import Path
import datetime,json,csv,math,hashlib
if not __debug__:raise ValueError('Assertions required')
root=Path(__file__).resolve().parent
r=root/'data/local/soxs_template'
d=r/'research/z8-ms136-138_20261231'
a=d/'01b-stability';cat=r/'backtest_catalog'/d.name
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(p):
 with p.open(encoding='utf-8-sig')as file:return list(csv.DictReader(file))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-10),(x,y)
for file,h in read(root/'manifest.json').items():assert sha(root/file)==h,file
b=read(cat/'MS138.binding.json')
for field,f in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS138.html'),('code',root/'tools/soxs_template'/b['file'])]:assert sha(f)==b[field]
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
def group(filename):
 groups={}
 for r in rows(a/filename):
  path=groups.setdefault((r['key'],r['cost']),[])
  assert int(r['i'])==len(path)
  path.append((r['day'],float(r['nav'])))
 return groups
nav=group('nav.csv');cal=group('calendar.csv')
assert len(nav)==len(cal)==12
def dd(t):
 p=worst=0
 for _,n in t:
  p=max(p,n);worst=max(worst,1-n/p)
 return worst
stats=rows(a/'metrics.csv')
assert len(stats)==96
for m in stats:
 k=m['key'],m['cost'];cs=nav[k];ds=cal[k]
 assert len(cs)==1410 and len(ds)==2048 and cs[1091][0]=='2025-09-05'
 i,j=[next(i for i,r in enumerate(cs)if r[0]==m[t])for t in ('start','end')]
 l,h=[next(i for i,r in enumerate(ds)if r[0]==m[t])for t in ('start','end')]
 assert j-i==int(m['periods'])
 mult=cs[j][1]/cs[i][1];ann=mult**(365.25/(h-l))-1
 eq(mult,m['multiple']);eq(ann,m['cagr']);eq(dd(ds[l:h+1]),m['dd']);eq(ann/dd(cs[i:j+1]),m['calmar'])
 returns=[cs[t+1][1]/cs[t][1]-1 for t in range(i,j)]
 eq(sum(returns)*math.sqrt(252/len(returns)/sum(min(0.,q)**2 for q in returns)),m['sortino'])
grid=rows(a/'grid.csv');scores=rows(a/'phase.csv')
identity=lambda r:tuple(r[s]for s in ['key','ref','width','phase'])
by={}
for r in grid:
 if r['valid']=='1':by.setdefault(identity(r),[]).append(r)
assert len(grid)==43914
for r in scores:
 x=by.get(identity(r),[])
 n=len(x)//2
 assert int(r['usable'])==n
 assert all(x[j]['offset']==x[j+n]['offset'] for j in range(n))
 wins=sum(int(x[j]['passed'])*int(x[j+n]['passed'])for j in range(n))
 assert wins==int(r['both'])
 if n:eq(wins/n,r['fraction'])
wd=rows(d/'04-review-r1/withdraw.csv')
assert len(wd)==26
for r in wd:eq((1+float(r['direct']))*(1+float(r['later']))-1,r['turnBack'])
for s in rows(d/'04-review-r1/stress.csv'):
 if s['key']=='129E':assert int(s['hits'])==0 and int(s['minutes'])==1
assert read(d/'state.json')['promoted'] is False
print('Verified 12 historical paths, 96 metrics rows, 43914 grid entries, 26 interventions and all sealed records')
