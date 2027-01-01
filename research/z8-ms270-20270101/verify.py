"""Replay-free, read-only consistency check using the Python standard library."""
import json,hashlib,csv,math,statistics,datetime,struct,zipfile
from pathlib import Path
from collections import defaultdict
if not __debug__:raise ValueError('须启用断言')
base=Path(__file__).resolve().parent
r0=r=base/'data/local/soxs_template'
d=r/'research/z8-ms270-272-lean_20270101';cat=r/'backtest_catalog'/d.name
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):
 with p.open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def eq(x,y):assert math.isclose(float(x),float(y),rel_tol=1.e-8,abs_tol=1.e-9),(x,y)
def arr(f,k):
 with zipfile.ZipFile(f)as z:b=z.read(k+'.npy')
 assert b[:8]==b'\x93NUMPY\x01\x00'
 i=10+struct.unpack_from('<H',b,8)[0];assert b'<f8'in b[:i]
 return struct.unpack('<'+str((len(b)-i)//8)+'d',b[i:])
for k,v in read(base/'manifest.json').items():assert sha(base/k)==v,k
binding=read(cat/'MS272.binding.json')
src=base/'tools/soxs_template'
for k,path in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS272.html'),('code',src/binding['file']),('display',src/'z8_mup_view.py')]:assert sha(path)==binding[k],k
for folder,h in binding['seals'].items():
 path=d/folder
 assert sha(path/'results.json')==h
 q=read(path/'results.json')
 assert sha(path/'protocol.json')==q['protocol_sha256']
 for k,v in q['artifacts_sha256'].items():assert sha(path/k)==v,k
 for k,v in read(path/'protocol.json')['data_visibility']['code'].items():assert sha(src/k)==v,k
 assert read(cat/folder/'backtest_record.json')['artifacts_sha256']==dict(protocol=q['protocol_sha256'],results=h)
assert not read(d/'state.json')['promoted']
def dd(v):
 t=q=0
 for y in v:
  t=max(t,y);q=max(q,1.-y/t)
 return q
def vol(v):return statistics.stdev(y/x-1. for x,y in zip(v,v[1:]))*math.sqrt(252)
def load(name):
 z=defaultdict(list)
 for row in rows(d/'07-metrics'/(name+'.csv')):
  k=row['key'],row['cost'],row['mode'];z[k].append(float(row['nav']))
 return z
nav=load('nav');cal=load('calendar')
dates=[row['day']for row in rows(d/'07-metrics/nav.csv')if row['cost']=='main'and row['key']=='185EM' and row['mode']=='raw']
assert [dates[i] for i in [0,109,922,1091,1409]]==['2021-05-03','2021-10-06','2024-12-31','2025-09-05','2026-12-10']
day=lambda s:(datetime.date.fromisoformat(s)-datetime.date(2021,5,3)).days
assert len(nav)==len(cal)==28
stats=rows(d/'07-metrics/metrics.csv')
for v in stats:
 l,h=dates.index(v['first']),dates.index(v['end']);i,j=day(dates[l]),day(dates[h])
 for k,f in [('key',('cagr','dd','calmar','vol')),('ref',('refYear','refDD','refCM','refVol'))]:
  t=v[k],v['cost'],v['mode'];x=nav[t][l:h+1];q=cal[t][i:j+1]
  aa=(x[-1]/x[0])**(365.25/(j-i))-1
  for field,val in zip(f,[aa,dd(q),aa/dd(x),vol(x)]):eq(v[field],val)
 c=v['cost'];x=nav[v['key'],c,v['mode']];q=nav[v['ref'],c,v['mode']]
 eq(x[h]/x[l]*q[l]/q[h]-1,v['relative'])
reg=read(d/'state.json')
assert reg['ceiling']==2 and not reg['promoted']
active=['270E','271L','272C','272W','272J']
controls=['185EM','254C'];allKeys=controls+active
stages=['01-credit','02-guard','03-collapse']
assert len(rows(d/'05-match/fit.csv'))==14
for r in rows(d/'05-match/fit.csv'):
 k,c=r['key'],r['cost']
 goal=vol(nav['185EM',c,'raw'][109:923]);eq(goal,r['goal']);eq(goal,reg['targets'][c])
 eq(vol(nav[k,c,'risk'][109:923])/goal-1.,r['gap'])
 assert (abs(float(r['gap']))<=.005)==bool(int(float(r['match'])))
 for mode in ('raw','risk'):
  x=nav[k,c,mode][109:923]
  eq(vol(x),r[mode+'_vol'])
  eq((x[-1]/x[0])**(365.25/(day(dates[922])-day(dates[109])))-1.,r[mode+'_cagr'])
for q in rows(d/'00-parity/proof.csv'):
 if q['key']=='270E':eq(q['max'],0);eq(q['changed'],0)
for q in rows(d/'04-compatible/proof.csv'):
 eq(q['max'],0);eq(q['changed'],0)
for c in ['main','stress']:
 for mode in ['raw','risk']:
  e=d/'04-compatible'/(c+'-271E-'+mode+'.npz')
  f=d/(stages[0] if mode=='raw'else '05-match')/(c+'-270E-normal.npz')
  for n in ('nav','cal','goal','book','core','order','turn','rows','rights','preProtect','third','prior','transfer','priority','releaseRisk'):
   assert arr(e,n)==arr(f,n)
for k in active:
 for c in ['main','stress']:
  for mode in ['raw','risk']:
   f=d/(stages[int(k[:3])-270] if mode=='raw'else '05-match')/(c+'-'+k+'-normal.npz')
   x=arr(f,'nav')
   eq(len(x),1410)
   for a,b0 in zip(x,nav[k,c,mode],strict=True):eq(a,b0)
   y=arr(f,'rows')
   for i in range(1409):eq(sum(y[i*8:i*8+3]),x[i+1]/x[i]-1.)
   rel=arr(f,'releaseRisk');gate=arr(f,'transfer');side=arr(f,'priority')
   credit=arr(f,'compact');sell=arr(f,'sales')
   for i in range(1300):
    old=0.
    for j in range(max(0,i-4),i+1):
     plus,minus=rel[j*4+2:j*4+4]
     tail=max(0.,plus-max(0.,minus-old));keep=max(0.,old-minus)
     old=keep+tail
    weak,sync,one,prev,limit,granted=credit[i*6:i*6+6]
    eq(sync,max(credit[j*6+2]*(1.-(i-j)/5.)for j in range(max(0,i-4),i+1)))
    raw=keep*(1.-weak)+tail
    eq(limit,raw-max(0.,raw-prev)*sync)
    eq(gate[13*i+6],limit);eq(gate[13*i+10],granted)
    assert granted<=gate[13*i+8]+1.e-8
    if gate[13*i+9]>1.e-10:assert gate[13*i+5]<.850001
    if k!='270E':assert sum(sell[i*3:i*3+3])<=.025000001
    if k in ('272W','272J'):eq(side[i*11+8],0)
   if mode=='raw':
    coin=arr(d/'12-attribution'/(c+'-'+k+'.npz'),'data')
    for i in range(1300):
     net=sum(coin[(i*4+j)*6]for j in range(4))
     assert abs(net-y[(i+109)*8]*75000)<1.e-4
for q in rows(d/'13-effects/peak.csv'):
 l,h,n=read(d/'00-plan/protocol.json')['windows'][q['phase']]
 x=nav[q['key'],q['cost'],q['mode']]
 eq(dd(x[dates.index(l):dates.index(h)+1]),q['cmDD'])
for r in rows(d/'13-effects/alignment.csv'):
 where=lambda k:d/'06-pressure'/(r['cost']+'-'+k+'-'+r['case']+'-'+r['mode']+'.npz')
 eq0=True
 for flag in ('nav','cal','pressure','heavy','parts','goal','core','order','rows'):
  a,b=arr(where(r['key']),flag),arr(where('254C'),flag)
  eq0=eq0 and a==b
  eq(max(abs(x-y)for x,y in zip(a,b,strict=True)),r[flag])
 assert (r['exact']=='True')==eq0
assert len(rows(d/'13-effects/identity.csv'))==32
for q in rows(d/'13-effects/identity.csv'):
 j=read(d/'06-pressure'/(q['cost']+'-270E-'+q['case']+'-'+q['mode']+'-checks.json'))
 assert j['score']==int(q['calls'])and j['permit']==int(q['authorizations'])
 assert j['key']=='Z8.MS271E@0.1.0' and j['permit']>=1299
scenes=read(d/'00-plan/protocol.json')['parameters']['scenarios']
for k in allKeys:
 for c in ['main','stress']:
  for mode in ('raw','risk'):
   env=scenes
   def location(sc):return '06-pressure'


   for field in ('pressure','heavy'):
    v=[arr(d/location(sc)/(c+'-'+k+'-'+sc+'-'+mode+'.npz'),field)for sc in env]
    t=[max(q)for q in zip(*v,strict=True)]
    for q in rows(d/'06-pressure/union.csv'):
     if (q['cost'],q['key'],q['mode'],q['type'])!=(c,k,mode,field):continue
     left,right,_=read(d/'00-plan/protocol.json')['windows'][q['phase']]
     i,j=dates.index(left),dates.index(right)
     u=t[i-109:j-109]
     eq(len(env),q['n']);eq(max(u),q['peak']);eq(sum(x>=1. for x in u),q['alerts']);eq(sum(x>2. for x in u),q['over'])
     assert q['dates']=='|'.join(dates[i+r]for r,x in enumerate(u)if x>=1.)
     eq(u[dates.index(q['date'])-i],q['peak'])

for q in rows(d/'08-checks/checks.csv'):
 x=arr(d/'08-checks'/(q['cost']+'-'+q['source']+'-normal.npz'),'nav');b=nav['185EM',q['cost'],'raw']
 l,h,_=read(d/'00-plan/protocol.json')['windows'][q['phase']]
 i,j=dates.index(l),dates.index(h)
 eq(x[j]/x[i]*b[i]/b[j]-1.,q['relative'])
for r in rows(d/'07-metrics/hype.csv'):
 v=next(q for q in stats if q['mode']==r['mode'] and q['cost']==r['cost'] and q['key']==r['key'] and q['ref']=='185EM'and q['phase']=='post')
 eq(v['relative'],r['relative']);eq(v['excessCM'],r['cm_delta']);eq(float(v['dd'])-float(v['refDD']),r['dd_delta'])
 assert (r['status']=='通过')==(float(v['relative'])>=0 and float(v['dd'])<=float(v['refDD'])and float(v['excessCM'])>=0)
assert len(rows(d/'07-metrics/hype.csv'))==20
assert all(int(q['records'])==1620 for q in rows(d/'09-family/pbo.csv'))
for v in rows(d/'14-parent/checks.csv'):
 f=d/'14-parent'/(v['cost']+'-'+v['source']+'-normal.npz')
 x=arr(f,'nav');y=nav[v['ref'],v['cost'],'raw']
 l,h,_=read(d/'00-plan/protocol.json')['windows'][v['phase']]
 i,j=dates.index(l),dates.index(h)
 eq(x[j]/x[i]*y[i]/y[j]-1.,v['relative'])
assert len(rows(d/'06-pressure/scenarios.csv'))==1120
assert all(int(g['trials'])==1626 for g in rows(d/'10-audit/dsr.csv'))
for k in active:
 pressure=next(q for q in rows(d/'10-audit/gates.csv')if q['key']==k and q['gate']=='pressure')
 assert (pressure['status']=='通过')==all(float(q['peak'])<=2. for q in rows(d/'06-pressure/union.csv')if q['phase']=='actual' and q['key']==k)
for key in allKeys:
 for cost in ('main','stress'):
  for mode in (['raw'] if key=='185EM'else ['raw','risk']):
   f=d/'06-pressure'/(cost+'-'+key+'-funds-'+mode+'.npz')
   for cash,held,debt,owed in zip(*[arr(f,q)for q in ('cash','held','target','owed')],strict=True):
    assert cash+1.e-8>=held and owed+1.e-8>=max(held,debt)
print('Verified',len(binding['seals']),'stages,',len(nav),'paths,',len(stats),'metrics, flows, 20 HYPE cells, stresses and withdrawals')
