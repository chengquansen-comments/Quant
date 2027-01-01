"""Replay-free, read-only consistency check using the Python standard library."""
import json,hashlib,csv,math,statistics,datetime,struct,zipfile
from pathlib import Path
from collections import defaultdict
if not __debug__:raise ValueError('须启用断言')
base=Path(__file__).resolve().parent
r0=r=base/'data/local/soxs_template'
d=r/'research/z8-ms276-279-upstream_20270101';cat=r/'backtest_catalog'/d.name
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
binding=read(cat/'MS279.binding.json')
src=base/'tools/soxs_template'
for k,path in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS279.html'),('code',src/binding['file']),('display',src/'z8_mur_view.py')]:assert sha(path)==binding[k],k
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
assert len(nav)==len(cal)==32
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
active=['276D','277R','278W','278P','278J','279L']
controls=['185EM','275E'];allKeys=controls+active
stages=['01-down','02-up','03-funding','04-lean']
assert len(rows(d/'05-match/fit.csv'))==16
for r in rows(d/'05-match/fit.csv'):
 k,c=r['key'],r['cost']
 goal=vol(nav['185EM',c,'raw'][109:923]);eq(goal,r['goal']);eq(goal,reg['targets'][c])
 eq(vol(nav[k,c,'risk'][109:923])/goal-1.,r['gap'])
 assert (abs(float(r['gap']))<=.005)==bool(int(float(r['match'])))
 for mode in ('raw','risk'):
  x=nav[k,c,mode][109:923]
  eq(vol(x),r[mode+'_vol'])
  eq((x[-1]/x[0])**(365.25/(day(dates[922])-day(dates[109])))-1.,r[mode+'_cagr'])
for q in rows(d/'00-parity/proof.csv'):eq(q['maximum'],0);eq(q['minutes'],2723100)
for k in active:
 for c in ['main','stress']:
  for mode in ['raw','risk']:
   f=d/(stages[int(k[:3])-276] if mode=='raw'else '05-match')/(c+'-'+k+'-normal.npz')
   x=arr(f,'nav')
   eq(len(x),1410)
   for a,b0 in zip(x,nav[k,c,mode],strict=True):eq(a,b0)
   y=arr(f,'rows')
   for i in range(1409):eq(sum(y[i*8:i*8+3]),x[i+1]/x[i]-1.)
   rel=arr(f,'releaseRisk');gate=arr(f,'transfer');side=arr(f,'priority')
   action=arr(f,'intervention');mix=arr(f,'mix')
   for i in range(1300):
    r=action[15*i:15*i+15]
    for t in (3,4,8):
     limit=.05 if i and action[15*(i-1)+t]>1e-10 else .025
     assert -1e-12<=r[t]<=limit+1e-10
    if k not in ['276D','278P','278J','279L']:eq(r[3],0.)
    if k not in ['277R','278P','278J','279L']:eq(r[8],0.)
    if k not in ['278W','278J','279L']:eq(r[4],0.)
    eq(sum(mix[12*i+3:12*i+12:4]),r[2]+r[3])
    assert r[7]>=r[9]-1e-10 and r[9]>=1.-1e-10
    if abs(r[13])>1e-10:assert r[8]==0
    eq(r[8],(r[7]-r[9])*(r[2]+r[3])*r[11])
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
  a,b=arr(where(r['key']),flag),arr(where('275E'),flag)
  eq0=eq0 and a==b
  eq(max(abs(x-y)for x,y in zip(a,b,strict=True)),r[flag])
 assert (r['exact']=='True')==eq0
def check_permission(f):
 sell=arr(f,'sales');third=arr(f,'priority');pace=arr(f,'pace')
 for i in range(1300):
  sale=sell[3*i:3*i+3];prior=sell[3*i-3:3*i] if i else (0.,0.,0.)
  inc=[max(0,s-p)for p,s in zip(prior,sale)]
  limit=.025 if any(p<=1e-10 and t>1e-10 for p,t in zip(prior,inc)) else .05
  eq(limit,pace[i]);assert sum(inc)<=limit+1e-9
  t=third[11*i:11*i+11];active=i>0 and sum(third[11*i-4:11*i-2])>1e-10
  assert t[8]<=1.e-10 or active
  assert sum(t[7:9])<=(.05 if active else .025)+1.e-9
  assert sum(t[7:9])<=max(0.,2.*min(t[1],t[2])-max(0.,t[0]-t[3]))+1e-8
for t in rows(d/'13-effects/alignment.csv'):
 f=d/'06-pressure'/(t['cost']+'-'+t['key']+'-permissions-'+t['case']+'-'+t['mode']+'.npz')
 check_permission(f)
scenes=read(d/'00-plan/protocol.json')['parameters']['scenarios']
for k in allKeys:
 for c in ['main','stress']:
  for mode in ('raw','risk'):
   env=scenes
   def location(sc):return '06-pressure' if sc=='single' else '06-pressure'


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

for stage,c0 in [('08-checks','185EM'),('14-mother','275E')]:
 for q in rows(d/stage/'checks.csv'):
  x=arr(d/stage/(q['cost']+'-'+q['source']+'-normal.npz'),'nav');b=nav[c0,q['cost'],'raw']
  l,h,_=read(d/'00-plan/protocol.json')['windows'][q['phase']]
  i,j=dates.index(l),dates.index(h)
  eq(x[j]/x[i]*b[i]/b[j]-1.,q['relative'])
for r in rows(d/'17-scale/decomposition.csv'):
 eq((1+float(r['control']))*(1+float(r['rescale']))-1,r['net'])
for r in rows(d/'13-effects/interaction.csv'):
 eq(sum(float(r[f])for f in ('down','up','water','duplex','cross')),r['joint'])
for r in rows(d/'16-drawdowns/events.csv'):
 x=cal[r['key'],r['cost'],r['mode']]
 eq(1-x[day(r['low'])]/x[day(r['peakDate'])],r['depth'])
for r in rows(d/'07-metrics/hype.csv'):
 v=next(q for q in stats if q['mode']==r['mode'] and q['cost']==r['cost'] and q['key']==r['key'] and q['ref']=='185EM'and q['phase']=='post')
 eq(v['relative'],r['relative']);eq(v['excessCM'],r['cm_delta']);eq(float(v['dd'])-float(v['refDD']),r['dd_delta'])
 assert (r['status']=='通过')==(float(v['relative'])>=0 and float(v['dd'])<=float(v['refDD'])and float(v['excessCM'])>=0)
assert len(rows(d/'07-metrics/hype.csv'))==24
assert all(int(q['records'])==1653 for q in rows(d/'09-family/pbo.csv'))
assert len(rows(d/'06-pressure/scenarios.csv'))==1280
assert all(int(g['trials'])==1659 for g in rows(d/'10-audit/dsr.csv'))
for k in active:
 pressure=next(q for q in rows(d/'10-audit/gates.csv')if q['key']==k and q['gate']=='pressure')
 assert (pressure['status']=='通过')==all(float(q['peak'])<=2. for q in rows(d/'06-pressure/union.csv')if q['phase']=='actual' and q['key']==k)
for key in allKeys:
 for cost in ('main','stress'):
  for mode in (['raw'] if key=='185EM'else ['raw','risk']):
   f=d/'06-pressure'/(cost+'-'+key+'-funds-'+mode+'.npz')
   for cash,held,debt,owed in zip(*[arr(f,q)for q in ('cash','held','target','owed')],strict=True):
    assert cash+1.e-8>=held and owed+1.e-8>=max(held,debt)
for r in rows(d/'18-blockage/events.csv'):
 i=dates.index(r['decision'])
 def data(key,field):return arr(d/'06-pressure'/(r['cost']+'-'+key+'-'+r['case']+'-'+r['mode']+'.npz'),field)
 for tag,key in [('current',r['key']),('mother','275E')]:
  for field in ['goal','core']:
   eq(r[tag+'_'+field+'_SOL'],data(key,field)[(i-109)*7+2])
 eq(r['crypto'],(data(r['key'],'rows')[i*8]-data('275E','rows')[i*8])*75000)
print('Verified',len(binding['seals']),'stages,',len(nav),'paths,',len(stats),'metrics, flows, 24 HYPE cells, stresses and withdrawals')
