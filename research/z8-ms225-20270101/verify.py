"""Replay-free, read-only consistency check using the Python standard library."""
import json,hashlib,csv,math,statistics,datetime,struct,zipfile
from pathlib import Path
from collections import defaultdict
if not __debug__:raise ValueError('须启用断言')
base=Path(__file__).resolve().parent
r0=r=base/'data/local/soxs_template'
d=r/'research/z8-ms225-228-fusion_20270101';cat=r/'backtest_catalog'/d.name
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
binding=read(cat/'MS228.binding.json')
src=base/'tools/soxs_template'
for k,path in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS228.html'),('code',src/binding['file']),('display',src/'z8_mue_view.py')]:assert sha(path)==binding[k],k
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
assert len(nav)==len(cal)==60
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
active=["225TG","225GT","226N","226W","227P","227F","228L","228S"]
controls=['185EM','D06','195WF','R010','210L','222T','223G'];allKeys=controls+active
stages=['01-join','02-refund','03-phase','04-lean']
assert len(rows(d/'05-match/fit.csv'))==30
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
  p=d/stages[int(k[:3])-225]/(c+'-'+k+'-normal.npz')
  for mode in ('raw','risk'):
   f=d/'05-match'/(c+'-'+k+'-normal.npz')
   file=f if mode=='risk'and f.exists()else p
   level=1.075 if mode=='raw'else float(next(q['scale']for q in rows(d/'05-match/fit.csv')if q['key']==k and q['cost']==c))
   v=arr(file,'mixture');btc=arr(file,'nativeBTC');goal=arr(file,'goal');rights=arr(file,'rights');daily=arr(file,'rows')
   flow=arr(file,'softflow')
   for i in range(1300):
    a=v[48*i:48*i+48]
    actual,net,prior,used,ok=flow[5*i:5*i+5]
    eq(used,net if k=='226N'else prior if k=='226W'else actual);eq(ok,1)
    eq(btc[2*i],btc[2*i+1]);eq(btc[2*i],data[(109+i)*4]*level)
    for n in range(3):
     b,t,w,wish,g,adj,h,pl,pending,old,cap,ideal,mid,pull,fade,extra=a[16*n:16*n+16]
     eq(b,data[(109+i)*4+1+n]*level);eq(t,d06[(109+i)*4+1+n]*level)
     assert (g>1.e-10)==(b>1.e-10)
     assert abs(adj)<=.25+1.e-10
     eq(cap,min(w,max(t,h)) if t<b else w)
     if k in ('225TG','225GT'):
      eq(mid,w+adj*b);eq(g,mid+extra*b)
      assert abs(extra)<=.25+1.e-10
     else:eq(g,w+adj*b);eq(extra,0)
     if k in ('226N','226W'):eq(wish,cap);assert min(h,w)-1.e-10<=g<=w+1.e-10
     if k=='227P':eq(wish,cap+pull*(w-cap))
     if k=='227F':eq(wish,max(.75*b,cap-(0 if t<b else fade*max(0,w-h))))
     if k=='228L':eq(wish,min(ideal,max(t,h))if t<b else ideal)
     if k=='228S':
      eq(w,b)
      assert g<=b+min(.25*min(h,b),max(0.,pl)/.52)*old+1.e-10
     if i<982 and n==2:assert b==g==0.
     assert goal[7*i+n+1]<=rights[29*i+8+n]+1.e-8
    if k=='225GT':eq(sum(a[4::16]),sum(a[12::16]))
    if k=='225TG':eq(sum(a[12::16]),sum(a[2::16]))
    if mode=='raw':eq(sum(coin[i*24+j*6]for j in range(4)),daily[8*(i+109)]*75000)
 for q in rows(d/'12-attribution/cash.csv'):
  if q['cost']!=c:continue
  l,h,_=read(d/'00-plan/protocol.json')['windows'][q['phase']]
  a,b=(dates.index(l)-109)*24,(dates.index(h)-109)*24
  for ix,label in enumerate(['btc','eth','sol','hype']):
   delta=sum(v-w for v,w in zip(pnl[q['key']][a+ix*6:b:24],pnl[q['ref']][a+ix*6:b:24]))
   eq(delta,q[label])
  eq(sum(float(q[n])for n in ('btc','eth','sol','hype','semi','third')),q['net'])
for q in rows(d/'14-growth/growth.csv'):
 eq(float(q['simple'])+float(q['drag']),q['log']);eq(math.expm1(float(q['log'])),q['relative'])
for v in rows(d/'17-bridge/attribution.csv'):
 i,j=dates.index(v['start']),dates.index(v['end'])
 x=nav[v['key'],v['cost'],v['mode']];y=nav[v['ref'],v['cost'],v['refmode']]
 eq(x[j]/x[i]*y[i]/y[j]-1.,v['relative'])
 eq(sum(float(v[k])for k in ('crypto','semi','third')),math.log1p(float(v['relative'])))
 eq(sum(float(v[k])for k in ('cU','sU','tU')),v['netU'])
scenes=read(d/'00-plan/protocol.json')['parameters']['scenarios']
for k in allKeys:
 for c in ['main','stress']:
  for mode in ('raw','risk'):
   env=scenes
   def location(sc):
    if sc in scenes[:2] or k in controls+reg['leaders']:return '06-pressure'
    return '11-extension' if k in reg['diagnostics']else '15-complete'
   for field in ('pressure','heavy'):
    v=[arr(d/location(sc)/(c+'-'+k+'-'+sc+'-'+mode+'.npz'),field)for sc in env]
    t=[max(q)for q in zip(*v,strict=True)]
    q=next(q for q in rows(d/'16-all/union.csv')if (q['cost'],q['key'],q['mode'],q['type'],q['phase'])==(c,k,mode,field,'actual'))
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
assert all(int(q['records'])==1446 for q in rows(d/'09-family/pbo.csv'))
assert len(rows(d/'16-all/scenarios.csv'))==2400
for k in active:
 pressure=next(q for q in rows(d/'16-all/gates.csv')if q['key']==k and q['gate']=='pressure')
 assert (pressure['status']=='通过')==all(float(q['peak'])<=2. for q in rows(d/'16-all/union.csv')if q['phase']=='actual' and q['key']==k)
print('Verified',len(binding['seals']),'stages;',len(nav),'paths;',len(stats),'metrics; BTC parity, merged requests, net PnL, 32 HYPE cells, stresses and withdrawals')
