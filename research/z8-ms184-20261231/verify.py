"""MS184–187 read-only audit using only Python's standard library."""
from pathlib import Path
import hashlib, math, json, statistics, csv, zipfile, struct
if not __debug__:raise ValueError('请启用断言')
root=Path(__file__).resolve().parent
r=root/'data/local/soxs_template'
d=r/'research/z8-ms184-187_20261231'
a=d/'07-metrics';cat=r/'backtest_catalog'/d.name
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(f):
 with f.open(encoding='utf-8-sig')as fp:return list(csv.DictReader(fp))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-10),(x,y)
def floats(path,key):
 with zipfile.ZipFile(path)as z:b=z.read(key+'.npy')
 assert b[:8]==b'\x93NUMPY\x01\x00'
 i=10+struct.unpack_from('<H',b,8)[0];assert b'<f8' in b[:i]
 return struct.unpack('<'+str((len(b)-i)//8)+'d',b[i:])
for file,h in read(root/'manifest.json').items():assert sha(root/file)==h,file
b=read(cat/'MS187.binding.json')
for field,f in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS187.html'),('code',root/'tools/soxs_template'/b['file'])]:assert sha(f)==b[field]
assert sha(root/'tools/soxs_template/z8_mts_display.py')==b['display']
for name,h in b['seals'].items():
 p=d/name
 assert sha(p/'results.json')==h
 res=read(p/'results.json');assert res['protocol_sha256']==sha(p/'protocol.json')
 for file,v in res['artifacts_sha256'].items():assert sha(p/file)==v,file
 for file,v in read(p/'protocol.json')['data_visibility']['code'].items():assert sha(root/'tools/soxs_template'/file)==v,file
 record=read(cat/name/'backtest_record.json')['artifacts_sha256']
 assert record['results']==h and record['protocol']==res['protocol_sha256']
def group(file):
 out={}
 for v in rows(a/file):
  k=v['key'],v['cost'],v['series']
  q=out.setdefault(k,[])
  assert len(q)==int(v['i'])
  q.append((v['day'],float(v['nav'])))
 return out
nav=group('nav.csv');calendar=group('calendar.csv')
grids=[d/name for name in ('01-earth','02-metal','03-fire','04-lean')]
choices={row['key']:p for p in grids for row in rows(p/'fit-main.csv')}
cnt=10; assert len(choices)==cnt
assert set(nav)==set(calendar)
assert all((k,c,m)in nav for k in choices for c in ('main','stress')for m in ('raw','risk'))
def dd(x):
 top=worst=0.
 for n in x:
  top=max(top,n);worst=max(worst,1.-n/top)
 return worst
def vol(x):return statistics.stdev(y/v-1. for v,y in zip(x,x[1:]))*math.sqrt(252.)
metrics=rows(a/'metrics.csv');assert len(metrics)==len(set((q['key'],q['ref'],q['series'],q['phase'],q['cost'])for q in metrics))
for v in metrics:
 k=v['key'],v['cost'],v['series']
 ref=v['ref'],v['cost'],v['series']
 paths=nav[k];daily=calendar[k]
 assert len(paths)==1410 and len(daily)==2048 and paths[1091][0]=='2025-09-05'
 l,h=[next(i for i,t in enumerate(paths)if t[0]==v[f])for f in ['start','end']]
 i,j=[next(i for i,t in enumerate(daily)if t[0]==v[f])for f in ['start','end']]
 for g,fields in [(k,('cagr','calmar','vol','dd')),(ref,('refCAGR','refCM','baseVol','refDD'))]:
  x=[u[1]for u in nav[g][l:h+1]]
  ann=(x[-1]/x[0])**(365.25/(j-i))-1.
  for field,val in zip(fields,[ann,ann/dd(x),vol(x),dd([u[1]for u in calendar[g][i:j+1]])]):eq(val,v[field])
 eq((paths[h][1]/paths[l][1])/(nav[ref][h][1]/nav[ref][l][1])-1,v['relative'])
 if v['phase']=='design'and v['series']=='risk'and v['ref'].startswith('ref-')and v['key']in choices:
  flag=next(t for t in rows(choices[v['key']]/('fit-'+v['cost']+'.csv')) if t['key']==v['key'])
  x,y=float(v['vol']),float(v['baseVol'])
  gap=abs((y/x if flag['high']=='157T'else x/y)-1.)
  eq(flag['gap'],gap);assert int(flag['matched'])==(gap<=.005)
s=read(d/'state.json')
assert len(s['rounds'])==4 and not s['promoted']and not s['orders']
assert s['rounds']==[read(g/'results.json')['results']['selected']for g in grids]
for z in grids:
 q=rows(z/'frontier.csv')
 def rank(v):return (-float(v['rawHits'])-float(v['riskHits']),int(v['matched']),float(v['risk']),float(v['raw']),float(v['riskSort']),-float(v['cap']))
 assert max(q[3:],key=rank)['key']==read(z/'results.json')['results']['leading']
 if z!=grids[-1]:continue
 for v in q:
  k=v['key']
  for t in ('raw','risk'):
   for stop,f in [(922,t),(1409,t+'Full')]:
    cm=[]
    for c in ('main','stress'):
     x=[j[1]for j in nav[k,c,t][:stop+1]]
     dt=[j[0]for j in calendar[k,c,t]].index(nav[k,c,t][stop][0])
     cm.append(((x[-1]/x[0])**(365.25/dt)-1.)/dd(x))
     eq(cm[-1],v[f+'_'+c])
    eq(min(cm),v[f])
   if k not in choices:continue
   for c in ('main','stress'):
    fr=next(r for r in rows(choices[k]/('fit-'+c+'.csv'))if r['key']==k)
    suffix='matched' if t=='risk'and float(fr['scale'])!=float(v['scale'])else 'raw'
    x=floats(choices[k]/(c+'-'+k+'-'+suffix+'.npz'),'nav')
    assert len(x)==1410
    for j,(_,r)in zip(x,nav[k,c,t]):eq(j,r)
for c in ('main','stress'):
 sc=rows(d/'05-stress'/('scenes-'+c+'.csv'));assert len(sc)==8*6*4
 days=rows(d/'05-stress'/('daily-'+c+'.csv'));assert len(days)==8*6*1300
 for row in sc:
  if row['phase']!='full':continue
  x=[float(v['pressure'])for v in days if v['series']==row['series']and v['key']==row['key']and v['case']==row['case']]
  eq(max(x),row['pressure']);eq(sum(j>=1 for j in x),row['hits'])
 assert len([v for v in rows(d/'06-replay'/('test-'+c+'.csv'))if v['typ']=='event'and v['phase']=='full'])==14
p=next(v for v in rows(d/'08-audit/pbo.csv')if v['scope']=='union' and v['phase']=='full' and v['blocks']=='8')
assert int(p['total'])==748
signals=rows(d/'00-plan/signal.csv')
spec=read(d/'00-plan/protocol.json')['parameters']['detail']['family']
forecasts=0
for k in choices:
 for c in ('main','stress'):
  path=choices[k]/(c+'-'+k+'-raw.npz')
  cond=floats(path,'conditional')
  assert len(cond)==1300*14
  for i in range(0,len(cond),14):
   h=cond[i:i+14]
   assert max(h[12:])<=1.450000001
   if h[11]:assert max(h[12:])<=h[11]+1.e-9
   if h[6]:
    eq(h[4],max(0,1.-h[5]/.85))
    leg=int(h[6]-1);g=signals[(2600 if c=='stress'else 0)+leg*1300+i//14]
    assert int(g['same'])==1 and g['cost']==c and int(g['leg'])==leg
    eq(h[leg],1.25)
    fast,mid,slow=[float(g[u])for u in ['fast','mid','slow']]
    weak=min(mid,slow); q=spec[k]['rule']
    power=max(0.,mid if 'S'in q else weak)
    strength=power/(1.+power)if 'F'in q or 'S'in q else 1.
    if 'L'in q:strength=2.*min(abs(float(g[x])-.5)for x in ['vote63','vote252'])
    dec=max(0.,min(1.,1.+fast-max(0,mid)))if 'M'in q else max(0.,min(1.,1.+weak))if 'D'in q else 1.
    margin=h[4]if 'E'in q else 1.
    add=.15+.3*h[4] if q=='B'else .15+(.10+(spec[k]['cap']-.25)*margin*strength)*dec
    eq(h[7],strength);eq(h[8],dec);eq(h[leg+2],1.+add);eq(h[10],add-.25)
    forecasts+=1
  active=[r for r in rows(a/'activity.csv')if r['key']==k and r['cost']==c and r['phase']=='full'and r['series']=='raw'][0]
  eq(sum(max(x,y)>1.25000001 for x,y in zip(cond[12::14],cond[13::14])),active['over'])
print(forecasts,'conditional grants checked')
print('PASS',len(b['seals']),'seals',len(nav),'paths',len(metrics),'comparisons',p['total'],'trials, 8 scenarios, 14 withdrawals')
