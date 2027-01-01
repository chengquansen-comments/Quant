"""Replay-free, read-only consistency check using the Python standard library."""
import json,hashlib,csv,math,statistics,datetime,struct,zipfile
from pathlib import Path
from collections import defaultdict
if not __debug__:raise ValueError('须启用断言')
base=Path(__file__).resolve().parent
r0=r=base/'data/local/soxs_template'
d=r/'research/z8-ms229-232-core_20270101';cat=r/'backtest_catalog'/d.name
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
binding=read(cat/'MS232.binding.json')
src=base/'tools/soxs_template'
for k,path in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS232.html'),('code',src/binding['file']),('display',src/'z8_muf_view.py')]:assert sha(path)==binding[k],k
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
active=["229D","230R","231F","231J","232L"]
controls=['185EM','222T','226W'];allKeys=controls+active
stages=['01-risk','02b-return','03-trend','04-lean']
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
for q in rows(d/'00-parity/proof.csv'):
 eq(q['err'],0);eq(q['orders'],0)
for c in ('main','stress'):
 data=arr(d/'00-input'/(c+'.npz'),'base');d06=arr(d/'00-input'/(c+'.npz'),'demand')
 assert data[::4]==d06[::4]
 pnl={k:arr(d/'12-attribution'/(c+'-'+k+'.npz'),'data') for k in allKeys}
 for k,coin in pnl.items():
  assert len(coin)==1300*4*6
  for i in range(5200):
   earnings,buy,sell,fee,funding,gross=coin[6*i:6*i+6];eq(earnings,gross-fee-funding)
  if k not in active:continue
  p=d/stages[int(k[:3])-229]/(c+'-'+k+'-normal.npz')
  for mode in ('raw','risk'):
   f=d/'05-match'/(c+'-'+k+'-normal.npz')
   file=f if mode=='risk'and f.exists()else p
   level=1.075 if mode=='raw'else float(next(q['scale']for q in rows(d/'05-match/fit.csv')if q['key']==k and q['cost']==c))
   v=arr(file,'mixture');btc=arr(file,'nativeBTC');goal=arr(file,'goal');rights=arr(file,'rights');daily=arr(file,'rows')
   flow=arr(file,'softflow');log=arr(file,'capitalTest');sg=arr(d/'00-input'/(c+'.npz'),'signals')
   old=arr(file,'prior');target=arr(file,'third');cash=arr(file,'book');prev=0.
   for i in range(1300):
    a=v[48*i:48*i+48]
    actual,net,prior,used,ok=flow[5*i:5*i+5]
    eq(used,actual if k=='232L'else prior);eq(ok,1)
    assert cash[25*i+4]/75000>=max(old[i],target[i])-1.e-9
    profit,confirmed,missing,free,left,sweep,b1,b2,u1,u2,q1,q2,room,fast1,fast2,called=log[16*i:16*i+16]
    eq(missing,net);eq(free-left,sweep)
    eq(sweep,min(max(free-.025,0.),net,.025 if k=='232L' or prev<=1.e-10 else .05)if k in ('230R','231J','232L')else 0.)
    prev=sweep
    if called:
     x1,x2,z1,z2=sg[6*i:6*i+4]
     eq(x1,fast1);eq(x2,fast2)
     def reduce0(v,x,z):return v-min(.05,max(0,v-1)*max(0,min(1,-max(x,z))))if k in ('229D','231J','232L')else v
     eq(q1,reduce0(u1,x1,z1))
     w2=reduce0(u2,x2,z2)
     if k in ('231F','231J','232L')and confirmed and b2>1 and u2>1:
      assert profit>0
      w2+=min(.025,max(0,min(x2,z2,1))*max(0,min(1.25+.20*room,b2)-w2))
     eq(q2,w2)
    eq(btc[2*i],btc[2*i+1]);eq(btc[2*i],data[(109+i)*4]*level)
    for n in range(3):
     b,t,w,wish,g,adj,h,pl,pending,oldok,cap,ideal,mid,pull,fade,extra=a[16*n:16*n+16]
     eq(b,data[(109+i)*4+1+n]*level);eq(t,d06[(109+i)*4+1+n]*level)
     assert (g>1.e-10)==(b>1.e-10)
     assert abs(adj)<=.25+1.e-10
     eq(cap,min(w,max(t,h)) if t<b else w)
     eq(g,w+adj*b);eq(extra,0);eq(wish,cap)
     assert min(h,w)-1.e-10<=g<=w+1.e-10










     if i<982 and n==2:assert b==g==0.
     assert goal[7*i+n+1]<=rights[29*i+8+n]+1.e-8


    if mode=='raw':eq(sum(coin[i*24+j*6]for j in range(4)),daily[8*(i+109)]*75000)
 for q in rows(d/'12-attribution/cash.csv'):
  if q['cost']!=c:continue
  l,h,_=read(d/'00-plan/protocol.json')['windows'][q['phase']]
  a,b=(dates.index(l)-109)*24,(dates.index(h)-109)*24
  for ix,label in enumerate(['btc','eth','sol','hype']):
   delta=sum(v-w for v,w in zip(pnl[q['key']][a+ix*6:b:24],pnl[q['ref']][a+ix*6:b:24]))
   eq(delta,q[label])
  eq(sum(float(q[n])for n in ('btc','eth','sol','hype','semi','third')),q['net'])
for v in rows(d/'13-merged/cross.csv'):
 eq(float(v['interaction']),float(v['joint'])-float(v['earth'])-float(v['water'])-float(v['fire']))
for v in rows(d/'13-merged/coupling.csv'):
 eq(float(v['relative']),(1+float(v['split']))/(1+float(v['joint']))-1)

for v in rows(d/'17-bridge/attribution.csv'):
 i,j=dates.index(v['start']),dates.index(v['end'])
 x=nav[v['key'],v['cost'],v['mode']];y=nav[v['ref'],v['cost'],v['refmode']]
 eq(x[j]/x[i]*y[i]/y[j]-1.,v['relative'])
 eq(sum(float(v[k])for k in ('crypto','semi','third')),math.log1p(float(v['relative'])))
 eq(sum(float(v[k])for k in ('cU','sU','tU')),v['netU'])
a0=rows(d/'17-bridge/attribution.csv')
for k in ('230R','231J'):
 for c in ('main','stress'):
  vals=sorted([math.log1p(float(q['relative']))for q in a0 if (q['key'],q['phase'],q['ref'],q['mode'],q['block'],q['cost'])==(k,'actual','226W','raw','event',c)],reverse=True)
  assert len(vals)==13
  share=sum(vals[:3])/sum(max(v,0.)for v in vals)
  assert share>.8
  print(k,c,'parent top 3',round(share,6),'ex top 3',round(math.expm1(sum(vals[3:])),6))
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

for q in rows(d/'08b-checks/checks.csv'):
 x=arr(d/'08b-checks'/(q['cost']+'-'+q['source']+'-normal.npz'),'nav');b=nav['185EM',q['cost'],'raw']
 l,h,_=read(d/'00-plan/protocol.json')['windows'][q['phase']]
 i,j=dates.index(l),dates.index(h)
 eq(x[j]/x[i]*b[i]/b[j]-1.,q['relative'])
for r in rows(d/'07-metrics/hype.csv'):
 v=next(q for q in stats if q['mode']==r['mode'] and q['cost']==r['cost'] and q['key']==r['key'] and q['ref']=='185EM'and q['phase']=='post')
 eq(v['relative'],r['relative']);eq(v['excessCM'],r['cm_delta']);eq(float(v['dd'])-float(v['refDD']),r['dd_delta'])
 assert (r['status']=='通过')==(float(v['relative'])>=0 and float(v['dd'])<=float(v['refDD'])and float(v['excessCM'])>=0)
assert len(rows(d/'07-metrics/hype.csv'))==20
assert all(int(q['records'])==1461 for q in rows(d/'09b-family/pbo.csv'))
assert len(rows(d/'06-pressure/scenarios.csv'))==1280
assert sha(d/'02-return/failed_run.json')==reg['failure']
assert sha(d/'08-checks/failed_run.json')==reg['interruption']
assert all(int(g['trials'])==1466 for g in rows(d/'10-audit/dsr.csv'))
for k in active:
 pressure=next(q for q in rows(d/'10-audit/gates.csv')if q['key']==k and q['gate']=='pressure')
 assert (pressure['status']=='通过')==all(float(q['peak'])<=2. for q in rows(d/'06-pressure/union.csv')if q['phase']=='actual' and q['key']==k)
print('Verified',len(binding['seals']),'stages;',len(nav),'paths;',len(stats),'metrics; BTC parity, merged requests, net PnL, 20 HYPE cells, stresses and withdrawals')
