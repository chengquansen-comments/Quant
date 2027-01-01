"""Replay-free, read-only consistency check using the Python standard library."""
import json,hashlib,csv,math,statistics,datetime,struct,zipfile
from pathlib import Path
from collections import defaultdict
if not __debug__:raise ValueError('须启用断言')
base=Path(__file__).resolve().parent
r0=r=base/'data/local/soxs_template'
d=r/'research/z8-ms216-220-btc_20270101';cat=r/'backtest_catalog'/d.name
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
binding=read(cat/'MS220.binding.json')
src=base/'tools/soxs_template'
for k,path in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS220.html'),('code',src/binding['file']),('display',src/'z8_muc_view_r1.py')]:assert sha(path)==binding[k],k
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
assert len(nav)==len(cal)==52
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
active=[str(i)+s for i in range(216,220)for s in ('D','W')]
controls=['185EM','D06','195WF','R010','210L'];allKeys=controls+active
stages=['01c-independent','02b-replace','03b-competition','04b-lean']
assert len(rows(d/'05b-match/fit.csv'))==26
for r in rows(d/'05b-match/fit.csv'):
 k,c=r['key'],r['cost']
 goal=vol(nav['185EM',c,'raw'][109:923]);eq(goal,r['goal']);eq(goal,reg['targets'][c])
 eq(vol(nav[k,c,'risk'][109:923])/goal-1.,r['gap'])
 assert (abs(float(r['gap']))<=.005)==bool(int(float(r['match'])))
 for mode in ('raw','risk'):
  x=nav[k,c,mode][109:923]
  eq(vol(x),r[mode+'_vol'])
  eq((x[-1]/x[0])**(365.25/(day(dates[922])-day(dates[109])))-1.,r[mode+'_cagr'])
for q in rows(d/'00b-parity/parity.csv'):
 eq(q['maxNav'],0);eq(q['order'],0)
for c in ('main','stress'):
 f=d/'00-coverage'/(c+'.npz');data=arr(f,'panel');gates=[];state=0.
 for i in range(1301):
  price,r20,r63,d63,d252,shock,stop,_,unit,native=data[i*10:i*10+10]
  aim=1. if r20>0 and r63>0 else min(state,.5) if r63>0 else 0.
  state=0. if stop or not unit or shock>=3 else min(state+.125,max(state-.25,aim),max(0.,(3.-shock)/1.75))
  gates.append(state*unit*min(1.,d252/max(d63,1.e-12))/3)
 for k in allKeys:
  coin=arr(d/'12-attribution'/(c+'-'+k+'.npz'),'data')
  assert len(coin)==1300*4*6
  for i in range(5200):
   pnl,buy,sell,fee,funding,gross=coin[6*i:6*i+6]
   eq(pnl,gross-fee-funding)
  for r in rows(d/'12-attribution/cash.csv'):
   if (r['cost'],r['key'],r['ref'])!=(c,k,'185EM'):continue
   l,h,_=read(d/'00-plan/protocol.json')['windows'][r['phase']]
   lo,hi=(dates.index(l)-109)*24,(dates.index(h)-109)*24
   for ix,label in enumerate(('btcPnl','btcBuy','btcSell','btcFees','btcFunding','btcGross')):eq(sum(coin[lo+ix:hi:24]),r[label])
   eq(sum(float(r[field])for field in ('btc','alt','semi','third')),r['net'])
  if k not in active:continue
  p=d/stages[int(k[:3])-216]/(c+'-'+k+'-normal.npz')
  for mode in ('raw','risk'):
   f=d/'05b-match'/(c+'-'+k+'-normal.npz')
   file=f if mode=='risk'and f.exists()else p
   level=1.075 if mode=='raw' else float(next(q['scale']for q in rows(d/'05b-match/fit.csv')if q['key']==k and q['cost']==c))
   v=arr(file,'btcUnit');goal=arr(file,'goal');rights=arr(file,'rights')
   pos=arr(file,'altUnit');daily=arr(file,'rows')
   for i in range(1300):
    a=v[23*i:23*i+23];b=pos[12*i:12*i+12]
    eq(a[7],gates[i]*level)
    eq(a[12],a[6]if k[:3]in('216','218')else 0.)
    eq(a[13],max(a[7],a[12]))
    eq(a[14],max(0.,a[5]-a[10]))
    eq(a[15],min(.25*a[10],max(0.,a[13]-max(a[14],a[12])))if k[:3]in('218','219')else 0.)
    eq(a[11],a[10]-a[15])
    eq(a[16],sum(max(b[j+1],abs(b[j+2])+abs(b[j+3]))for j in [0,4,8]))
    eq(a[17],max(0.,a[5]-a[16]))
    eq(a[19],min(a[13],max(a[12],min(a[14]+a[15],max(a[17],a[18])))))
    assert goal[7*i]<=rights[29*i+7]+1.e-8
    if k[:3]in('217','219')or a[7]>a[6]+1.e-12:assert goal[7*i]<=a[19]+1.e-9
    if i<982:assert not any(b[8:10])
    if mode=='raw':eq(sum(coin[i*24+j*6]for j in range(4)),daily[8*(i+109)]*75000)
scenes=read(d/'00-plan/protocol.json')['parameters']['scenarios']
for k in allKeys:
 for c in ['main','stress']:
  for mode in ('raw','risk'):
   env=scenes if k in controls+reg['leaders']else scenes[:2]
   for field in ('pressure','heavy'):
    v=[arr(d/'06-pressure'/(c+'-'+k+'-'+sc+'-'+mode+'.npz'),field)for sc in env]
    t=[max(q)for q in zip(*v,strict=True)]
    q=next(q for q in rows(d/'06-pressure/union.csv')if (q['cost'],q['key'],q['mode'],q['type'],q['phase'])==(c,k,mode,field,'actual'))
    eq(len(env),q['n']);eq(max(t),q['peak']);eq(sum(i>=1. for i in t),q['alerts']);eq(sum(i>2. for i in t),q['over'])
for q in rows(d/'08-checks/checks.csv'):
 x=arr(d/'08-checks'/(q['cost']+'-'+q['source']+'-normal.npz'),'nav');b=nav['185EM',q['cost'],'raw']
 l,h,_=read(d/'00-plan/protocol.json')['windows'][q['phase']]
 i,j=dates.index(l),dates.index(h)
 eq(x[j]/x[i]*b[i]/b[j]-1.,q['relative'])
for r in rows(d/'07-metrics/hype.csv'):
 v=next(q for q in stats if q['mode']==r['mode'] and q['cost']==r['cost'] and q['key']==r['key'] and q['ref']=='185EM'and q['phase']=='post')
 eq(v['relative'],r['relative']);eq(v['excessCM'],r['cm_delta']);eq(float(v['dd'])-float(v['refDD']),r['dd_delta'])
 assert (r['status']=='通过')==(float(v['relative'])>=0 and float(v['dd'])<=float(v['refDD'])and float(v['excessCM'])>=0)
assert len(rows(d/'07-metrics/hype.csv'))==32
assert all(int(q['records'])==1398 for q in rows(d/'09-family/pbo.csv'))
print('Verified',len(binding['seals']),'stages;',len(nav),'paths;',len(stats),'metrics; BTC budgets, PnL, 32 HYPE cells, stresses and withdrawals')
