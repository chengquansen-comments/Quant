"""Replay-free, read-only consistency check using the Python standard library."""
import json,hashlib,csv,math,statistics,datetime,struct,zipfile
from pathlib import Path
from collections import defaultdict
if not __debug__:raise ValueError('须启用断言')
base=Path(__file__).resolve().parent
r0=r=base/'data/local/soxs_template'
d=r/'research/z8-ms249-252-transfer_20270101';cat=r/'backtest_catalog'/d.name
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
binding=read(cat/'MS252.binding.json')
src=base/'tools/soxs_template'
for k,path in [('report',d/'report.md'),('state',d/'state.json'),('html',cat/'MS252.html'),('code',src/binding['file']),('display',src/'z8_muk_view.py')]:assert sha(path)==binding[k],k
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
active=["249R","250W","251J","251B","252L"]
controls=['185EM','234A','246S'];allKeys=controls+active
stages=['01-transfer','02-liquidity','03-recovery','04-lean']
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
  p=d/stages[int(k[:3])-249]/(c+'-'+k+'-normal.npz')
  for mode in ('raw','risk'):
   f=d/'05-match'/(c+'-'+k+'-normal.npz')
   file=f if mode=='risk'and f.exists()else p
   level=1.075 if mode=='raw'else float(next(q['scale']for q in rows(d/'05-match/fit.csv')if q['key']==k and q['cost']==c))
   v=arr(file,'mixture');btc=arr(file,'nativeBTC');goal=arr(file,'goal');rights=arr(file,'rights');daily=arr(file,'rows')
   flow=arr(file,'softflow');log=arr(file,'capitalTest');sg=arr(d/'00-input'/(c+'.npz'),'signals')
   roll=arr(file,'overlay');orders=arr(file,'submission');prior_state=0.;values=arr(d/'00-input'/(c+'.npz'),'vote');averages=arr(d/'00-input'/(c+'.npz'),'mean')
   weights=[sum(data[4*i+1:4*i+4])for i in range(109,1409)]
   for r in range(0,len(orders),9):
    day,requested,allowed,final,lo,hi,revised,buy,owed=orders[r:r+9]
    assert 0<=final<=allowed+1.e-9 and allowed<=requested+1.e-9
    eq(allowed,requested)
   old=arr(file,'prior');target=arr(file,'third');cash=arr(file,'book');prev=0.
   u=arr(file,'stockTest');tape=arr(file,'inventoryTest');prior_grants=arr(file,'preProtect')
   eff=arr(d/'00-input'/(c+'.npz'),'eff');sigma=arr(d/'00-input'/(c+'.npz'),'sigma')
   assert len(u)==1300*3*26 and len(tape)==1300*56
   gate=arr(file,'permits');source=arr(file,'safety')
   assert len(gate)==1300*39 and len(source)==1300*6
   def paced(demand,old):
    old=[min(z,max(0.,x))for z,x in zip(demand,old)]
    step=.025 if any(z-x>1.e-10 and x<=1.e-10 for z,x in zip(demand,old))else .05
    mult=min(1.,step/max(1.e-12,sum(z-x for z,x in zip(demand,old))))
    return [x+(z-x)*mult for x,z in zip(old,demand)]
   last=[0.,0.,0.]
   credits=arr(file,'releaseRisk');priorities=arr(file,'priority');requests=arr(file,'transfer')
   assert len(credits)==5200 and len(priorities)==14300 and len(requests)==16900
   prevReq=prevStop=0.



   for i in range(1300):
    a=v[48*i:48*i+48]
    actual,net,prior,used,ok=flow[5*i:5*i+5]
    eq(used,prior);eq(ok,1)
    rb,original,vote,mean,diff,state,pressure,space,premium,corrected,approved,factor=roll[12*i:12*i+12]
    eq(mean,averages[i]);eq(vote,values[i]);start=max(0,i-63)
    eq(mean,sum(values[j]*weights[j]for j in range(start,i))/max(1.e-12,sum(weights[start:i])))
    eq(rb,sum(a[0::16]));eq(original,sum(a[4::16]))
    eq(approved,original*factor)
    if original>1.e-10:
     eq(diff,min(1.,max(-1.,vote-mean)))
     predicted=0.
     if original>1.e-10:
      aim=diff*.1;step=.05 if prior_state*aim>0. else .025
      predicted=prior_state+min(step,max(-step,aim-prior_state))
      if predicted*aim<0:predicted=0.
     eq(state,predicted)
     eq(corrected,original*(1+state));eq(premium,max(0,corrected-rb))
     desired=1.

     eq(space,desired);eq(approved,corrected-premium*(1-space))
     assert factor>0.
    prior_state=state
    eq(prior_grants[7*i],goal[7*i])
    def row(ix,col):return u[ix*78+col*26:ix*78+col*26+26]
    def obs(ix,k0,col):return tape[ix*56+k0*7+1+col]
    extra_up=extra_down=0.
    buys=[];exits=[];obsBuy=[];obsExit=[]
    for col in range(3):
     need,sold,fneed,covered,held0,pl0,hi0,ref,g0,back,slow,buffer,share,fade,signal,repair,lock,flr,owned,prem,prior0,reference,wish,debit,post,plus=row(i,col)
     eq(g0,prior_grants[i*7+col+1]);eq(post,goal[i*7+col+1])
     eq(held0,obs(i,0,col)*obs(i,1,col)/75000)
     eq(pl0,obs(i,0,col)*(obs(i,1,col)-obs(i,2,col))/75000)
     eq(hi0,obs(i,5,col)/75000)
     assert hi0>=max(0.,pl0)-1.e-10
     if i:
      eq(need,max(0.,row(i-1,col)[4]-row(i-1,col)[24]))
      eq(sold,min(need,max(0.,obs(i-1,0,col)-obs(i,0,col))*obs(i-1,1,col)/75000))
     samples=[row(j0,col)for j0 in range(max(0,i-4),i+1)]
     eq(fneed,sum(s0[0]for s0 in samples));eq(covered,sum(s0[1]for s0 in samples))
     eq(slow,max(0.,fneed-covered)/fneed if fneed>1.e-10 else 0.)
     eq(back,max(0.,hi0-max(0.,pl0)))
     eq(buffer,held0*max(0.,sigma[i*9+4*col])**.5)
     eq(share,min(1.,back/max(hi0+buffer,1.e-12)))
     fast,mid,long0=eff[9*i+3*col:9*i+3*col+3]
     m0=(max(0.,mid)+max(0.,long0))/2
     eq(fade,min(1.,2*min(m0,max(0.,m0-fast))))
     sig=share

     sig*=fade
     eq(signal,sig if hi0>1.e-10 and held0>1.e-10 else 0.)
     eq(ref,data[(109+i)*4+1+col]*level)
     eq(flr,min(g0,ref));eq(owned,max(0.,min(g0,held0)-flr));eq(prem,g0-flr)
     eq(post,g0-debit);eq(plus,max(0.,min(held0,g0)-post))
     assert flr-1.e-9<=post<=g0+1.e-9 and 0<=plus<=debit+1.e-9
     d0,floor0=source[6*i+2*col:6*i+2*col+2];eq(floor0,g0-d0)
     pos0=39*i+13*col
     fl,pa,denied,more,v5,v20,lagfast,up,permitBuy,permitSell,bought,off,allowed=gate[pos0:pos0+13]
     eq(fl,floor0);eq(pa,max(fl,min(held0,g0)));eq(denied,max(0,g0-pa));eq(more,max(0,pa-fl))
     eq(fast,v5);eq(mid,v20);eq(lagfast,eff[9*(i-1)+3*col]if i else 0.)
     eq(up,int(i>0 and obs(i,1,col)>obs(i-1,1,col) and obs(i,0,col)>1.e-10))
     u0=0.
     u1=.5*(fast<0)*((mid<0)+(lagfast<0))
     eq(u0,permitBuy);eq(u1,permitSell)
     buys.append(denied*u0);exits.append(more*u1*(g0<=held0));obsBuy.append(bought);obsExit.append(off)
     eq(allowed,pa+bought-off);eq(allowed,post);eq(plus,off)
     assert not (g0>held0 and post<held0-1.e-9)
     if d0>1.e-10 and prior0<=1.e-10:assert signal>1.e-10 and owned>1.e-10
     if d0+1.e-9<prior0:assert repair>0.
     extra_up+=max(0.,d0-prior0);extra_down+=max(0.,prior0-d0)
    assert extra_up<=.05+1.e-9 and extra_down<=.025+1.e-9
    for pair in zip(paced(buys,last),obsBuy):eq(*pair)
    for pair in zip(paced(exits,[-v0 for v0 in last]),obsExit):eq(*pair)
    last=[b0-s0 for b0,s0 in zip(obsBuy,obsExit)]






















    assert cash[25*i+4]/75000>=max(old[i],target[i])-1.e-9
    profit,confirmed,missing,free,left,sweep,b1,b2,u1,u2,q1,q2,room,fast1,fast2,called=log[16*i:16*i+16]
    eq(missing,net);eq(free-left,sweep)
    eq(sweep,min(max(free-.025,0.),net,.025 if prev<=1.e-10 else .05))
    prev=sweep
    if called:
     x1,x2,z1,z2=sg[6*i:6*i+4]
     eq(x1,fast1);eq(x2,fast2)
     def reduce0(v,x,z):return v-min(.05,max(0,v-1)*max(0,min(1,-max(x,z))))
     eq(q1,reduce0(u1,x1,z1))
     w2=reduce0(u2,x2,z2)
     if confirmed and b2>1 and u2>1:
      assert profit>0
      w2+=min(.025,max(0,min(x2,z2,1))*max(0,min(1.25+.20*room,b2)-w2))
     sold0,added0,receipt,spent=credits[4*i:4*i+4]
     old3,needC,needS,planned,changed,cap0,trigger,halt,returned,symbol,new3=priorities[11*i:11*i+11]
     gross,originalQ,newQ,growth,press0,press1,bank,enc,free0,request,cost0,room0,cap1=requests[13*i:13*i+13]
     eq(q2,newQ);eq(originalQ,w2);eq(room,room0)
     eq(growth,float(min(x2,z2)>0.));eq(cap1,1.25+.20*room0)
     eq(request,(newQ-originalQ)*gross)
     if i>0:
      def scaled(t0,j):return tape[56*t0+7+j]/75000
      retired=sum(min(max(0.,(tape[56*(i-1)+j0]-tape[56*i+j0])*scaled(i-1,j0)),max(0,tape[56*(i-1)+j0]*scaled(i-1,j0)-goal[7*(i-1)+j0]))for j0 in range(4))
      bought0=sum(max(0.,(tape[56*i+j0]-tape[56*(i-1)+j0])*scaled(i-1,j0))for j0 in range(4))
      eq(retired,sold0);eq(bought0,added0)
     amount=0.
     for ii in range(max(0,i-(0 if k=='252L'else 4)),i+1):amount=max(0.,amount+credits[4*ii+2]-credits[4*ii+3])
     eq(amount,bank);eq(free0,max(0.,bank-enc))
     assert cost0<=free0+1.e-9 and request>=-1.e-10
     if request>1.e-10:
      assert k!='250W'and growth and press1<=.85+1.e-9 and newQ<=cap1+1.e-9 and free0>0
      assert request<=prevReq+(.025 if k=='252L' or prevReq<=1.e-10 else .05)+1.e-9
     prevReq=request
     eq(planned-changed,halt+returned)
     assert min(halt,returned,changed)>=-1.e-9
     if halt+returned>1.e-10:
      assert trigger and k!='249R' and min(needC,needS)>1.e-10
      assert halt+returned<=(.025 if prevStop<=1.e-10 or k=='252L'else .05)+1.e-9
     if returned>1.e-10:assert k=='251B'and prevStop>1.e-10
     prevStop=halt+returned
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
 eq(float(v['joint'])-float(v['transfer'])-float(v['liquidity']),v['interaction'])
 eq(float(v['retire'])-float(v['joint']),v['recall'])
for v in rows(d/'13-merged/peaks.csv'):
 item=next(q for q in stats if q['key']==v['key']and q['ref']=='185EM'and q['cost']==v['cost']and q['mode']==v['mode']and q['phase']==v['phase'])
 eq(float(v['commonDD'])*float(item['calmar']),item['cagr']);eq(v['calendarDD'],item['dd'])


for v in rows(d/'17-bridge/attribution.csv'):
 i,j=dates.index(v['start']),dates.index(v['end'])
 x=nav[v['key'],v['cost'],v['mode']];y=nav[v['ref'],v['cost'],v['refmode']]
 eq(x[j]/x[i]*y[i]/y[j]-1.,v['relative'])
 eq(sum(float(v[k])for k in ('crypto','semi','third')),math.log1p(float(v['relative'])))
 eq(sum(float(v[k])for k in ('cU','sU','tU')),v['netU'])
for v in rows(d/'16-episode/legs.csv'):
 eq(sum(float(v[t])for t in ('btc','eth','sol','hype','semi','third')),math.log1p(float(v['relative'])))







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
assert all(int(q['records'])==1540 for q in rows(d/'09-family/pbo.csv'))
for v in rows(d/'14-withdraw/checks.csv'):
 f=d/'14-withdraw'/(v['cost']+'-'+v['source']+'-normal.npz')
 x=arr(f,'nav');y=nav[v['ref'],v['cost'],'raw']
 l,h,_=read(d/'00-plan/protocol.json')['windows'][v['phase']]
 i,j=dates.index(l),dates.index(h)
 eq(x[j]/x[i]*y[i]/y[j]-1.,v['relative'])
for v in rows(d/'15-scale/decomposition.csv'):
 eq(v['net'],(1+float(v['rescale']))*(1+float(v['control']))-1)
 eq(v['netCM'],float(v['rescaleCM'])+float(v['controlCM']))
for v in rows(d/'13-merged/contribution.csv'):
 eq(v['omitted'],float(v['net'])-float(v['maxCoin']))
assert len(rows(d/'06-pressure/scenarios.csv'))==1280
for q in rows(d/'13-merged/exits.csv'):
 eq(q['total'],float(q['cryptoGap'])+float(q['sectorGap']))
 ref=next(v for v in rows(d/'13-merged/exits.csv')if v['key']=='246S'and (v['cost'],v['phase'],v['mode'])==(q['cost'],q['phase'],q['mode']))
 eq(q['delta'],float(q['total'])-float(ref['total']))
for v in rows(d/'19-isolate/compare.csv'):
 x=nav[v['key'],v['cost'],'raw']if v['key']=='251B'else arr(d/'19-isolate'/(v['cost']+'-'+v['key']+'-normal.npz'),'nav')
 y=nav[v['ref'],v['cost'],'raw']
 l,h,_=read(d/'00-plan/protocol.json')['windows'][v['phase']]
 i,j=dates.index(l),dates.index(h)
 eq(x[j]/x[i]*y[i]/y[j]-1.,v['relative'])
assert all(int(q['records'])==1542 for q in rows(d/'20-expanded/pbo.csv'))
assert all(int(g['trials'])==1546 for g in rows(d/'10-audit/dsr.csv'))
for k in active:
 pressure=next(q for q in rows(d/'10-audit/gates.csv')if q['key']==k and q['gate']=='pressure')
 assert (pressure['status']=='通过')==all(float(q['peak'])<=2. for q in rows(d/'06-pressure/union.csv')if q['phase']=='actual' and q['key']==k)
for v in rows(d/'18-inventory/inventory.csv'):
 eq(v['preStress'],float(v['stress'])-float(v['addStress']))
 eq(v['actualAtPeak'],float(v['openingAtPeak'])+float(v['buysAtPeak'])-float(v['salesAtPeak']))
 f=d/'06-pressure'/(v['cost']+'-'+v['key']+'-single-raw.npz')
 eq(v['stress'],max(arr(f,'parts')[2::4]))
for key in allKeys:
 for cost in ('main','stress'):
  for mode in (['raw'] if key=='185EM'else ['raw','risk']):
   f=d/'06-pressure'/(cost+'-'+key+'-funds-'+mode+'.npz')
   for cash,held,debt,owed in zip(*[arr(f,q)for q in ('cash','held','target','owed')],strict=True):
    assert cash+1.e-8>=held and owed+1.e-8>=max(held,debt)
print('Verified',len(binding['seals']),'stages;',len(nav),'paths;',len(stats),'metrics; BTC parity, merged requests, net PnL, 20 HYPE cells, stresses and withdrawals')
