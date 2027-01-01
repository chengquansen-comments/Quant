"""Replay-free, read-only consistency check using the Python standard library."""
import json,hashlib,csv,math,statistics,datetime,struct,zipfile
from pathlib import Path
from collections import defaultdict
if not __debug__:raise ValueError('须启用断言')
base=Path(__file__).resolve().parent
r0=r=base/'data/local/soxs_template'
d=r/'research/z8-ms257-260-density_20270101';cat=r/'backtest_catalog'/d.name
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
binding=read(cat/'MS260.binding.json')
src=base/'tools/soxs_template'
for k,path in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS260.html'),('code',src/binding['file']),('display',src/'z8_mum_view.py')]:assert sha(path)==binding[k],k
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
assert len(nav)==len(cal)==40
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
active=['257V','258R','259J','260L']
controls=['185EM','246S','251B','252L','253P','254C'];allKeys=controls+active
stages=['01b-hot','02-room','03-joint','04-lean']
assert len(rows(d/'05-match/fit.csv'))==20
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
 eq(q['err'],0);eq(q['orders'],0)
for k in active:
 for c in ['main','stress']:
  for mode in ['raw','risk']:
   f=d/(stages[int(k[:3])-257] if mode=='raw'else '05-match')/(c+'-'+k+'-normal.npz')
   x=arr(f,'nav')
   eq(len(x),1410)
   for a,b0 in zip(x,nav[k,c,mode],strict=True):eq(a,b0)
   y=arr(f,'rows')
   heat=arr(f,'heat')
   features=arr(d/'00-input'/(c+'.npz'),'features')
   causes=arr(f,'transmission')
   exit0=arr(f,'exitEvidence')
   tr=arr(f,'transfer')
   for i in range(1409):
    eq(sum(y[8*i:8*i+3]),x[i+1]/x[i]-1)
   for i in range(1300):
    a,m,score,mu,delta,adj,prev,after,proposal,on=heat[i*10:(i+1)*10]
    eq(on,1.)
    for index,value in enumerate([a,m,score,mu]):eq(features[4*i+index],value)
    recent=[u for u in features[4*max(0,i-63):4*i:4]if u>1e-12]
    eq(m,statistics.mean(recent)if recent else a)
    eq(delta,min(1,max(-1,score-mu)))
    target=delta
    if min(a,m)>1e-12 and delta>0:
     if k=='260L':target=min(1,delta*m/a)
     elif m<a and k in ['257V','259J']:target=delta*m/a
     elif m>a and k in ['258R','259J']:target=delta+(1.-delta)*max(0,score)*(1.-a/m)
    eq(adj,target)
    assert abs(after)<=.10000001
    r=causes[i*14:i*14+14]
    assert 0.<=r[11]<=r[10]+1.e-8 and 0.<=r[10]<=r[9]+1.e-8
    eq(tr[i*13+10],r[11])
    if tr[i*13+9]>1.e-10:assert tr[13*i+5]<=.85001
    for j in range(4):
     h=(i*4+j)*5
     eq(sum(exit0[h+1:h+4]),exit0[h])
   if mode=='raw':
    coin=arr(d/'12-attribution'/(c+'-'+k+'.npz'),'data')
    for i in range(1300):
     net=sum(coin[(i*4+j)*6]for j in range(4))
     assert abs(net-y[(i+109)*8]*75000)<1.e-4
for q in rows(d/'15-causes/variance.csv'):
 x=nav[q['key'],q['cost'],q['mode']]
 start,end,count=read(d/'00-plan/protocol.json')['windows'][q['phase']]
 i,j=dates.index(start),dates.index(end)
 ret=[x[t+1]/x[t]-1. for t in range(i,j)]
 eq(statistics.variance(ret)*252,q['annualVar'])
 eq(sum(float(q[k+'Var'])for k in ('crypto','semi','third')),q['annualVar'])
 eq(252*sum(max(0,v)**2 for v in ret)/count,q['upPower'])
 eq(252*sum(min(0,v)**2 for v in ret)/count,q['downPower'])
for v in rows(d/'13-merged/peaks.csv'):
 item=next(q for q in stats if q['key']==v['key']and q['ref']=='185EM'and q['cost']==v['cost']and q['mode']==v['mode']and q['phase']==v['phase'])
 eq(float(v['commonDD'])*float(item['calmar']),item['cagr']);eq(v['calendarDD'],item['dd'])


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
assert len(rows(d/'07-metrics/hype.csv'))==16
assert all(int(q['records'])==1569 for q in rows(d/'09-family/pbo.csv'))
for v in rows(d/'14-withdraw/checks.csv'):
 f=d/'14-withdraw'/(v['cost']+'-'+v['source']+'-normal.npz')
 x=arr(f,'nav');y=nav[v['ref'],v['cost'],'raw']
 l,h,_=read(d/'00-plan/protocol.json')['windows'][v['phase']]
 i,j=dates.index(l),dates.index(h)
 eq(x[j]/x[i]*y[i]/y[j]-1.,v['relative'])
assert len(rows(d/'06-pressure/scenarios.csv'))==1600
assert all(int(g['trials'])==1575 for g in rows(d/'10-audit/dsr.csv'))
for k in active:
 pressure=next(q for q in rows(d/'10-audit/gates.csv')if q['key']==k and q['gate']=='pressure')
 assert (pressure['status']=='通过')==all(float(q['peak'])<=2. for q in rows(d/'06-pressure/union.csv')if q['phase']=='actual' and q['key']==k)
for key in allKeys:
 for cost in ('main','stress'):
  for mode in (['raw'] if key=='185EM'else ['raw','risk']):
   f=d/'06-pressure'/(cost+'-'+key+'-funds-'+mode+'.npz')
   for cash,held,debt,owed in zip(*[arr(f,q)for q in ('cash','held','target','owed')],strict=True):
    assert cash+1.e-8>=held and owed+1.e-8>=max(held,debt)
post=d/'17-switch'
q=read(post/'results.json')
assert sha(post/'protocol.json')==q['protocol_sha256']
for key,dig in q['artifacts_sha256'].items():assert sha(post/key)==dig
for r in rows(post/'comparison.csv'):
 a=[x for x in rows(post/'dates.csv') if x['mode']==r['mode'] and x['cost']==r['cost'] and x['case']==r['case'] and r['first']<=x['first']<r['end']]
 assert len(a)==2
 eq(sum(float(x['cryptoDelta']) for x in a),r['cryptoDelta'])
 for x in a:
  for k in ['258R','254C']:
   p=d/'06-pressure'/(x['cost']+'-'+k+'-'+x['case']+'-'+x['mode']+'.npz')
   i=dates.index(x['first'])
   eq(arr(p,'rows')[i*8]*75000,x[k+'_crypto'])
   for field,name in [('core','heldEnd'),('goal','target')]:
    data=arr(p,field)
    for u,s in enumerate(['BTC','ETH','SOL','HYPE']):eq(data[(i-109)*7+u],x[k+'_'+name+s])
print('Verified',len(binding['seals']),'stages,',len(nav),'paths,',len(stats),'metrics, flows, 16 HYPE cells, stresses and withdrawals')
