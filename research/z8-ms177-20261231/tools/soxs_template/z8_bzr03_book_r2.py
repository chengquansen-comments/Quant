"""BZR03. In-process research adapter for MS109b; no edits to ancestor modules."""
from .z8_bzr02_rank import *
from . import z8_mta_proof as a,z8_mta_neighbor as n
from unittest.mock import patch
import inspect,time,math
from functools import lru_cache
from types import SimpleNamespace as NS
from contextlib import ExitStack
trial=rt/'trial-r2'; S=75000.
COST=('main','stress')
CTRL='Z8.MS109b@0.1.0'
arms={'E':('BNO','ETF'),'G':('BNO','gross'),'F':('BNO','fund'),'P':('BZraw','fund'),'T':('BZtotal','fund'),'M':('BNO','market'),'C':('BNO','cash')}
def freeze_run(d,tag,tests,details,extra=()):
 d.mkdir(parents=True,exist_ok=True)
 a.valid(a.T);a.valid(n.W1)
 freeze(d,dict(strategy_id='Z8.'+tag,strategy_version='0.1.0',baseline=CTRL,controls=['Z8.JLR96@0.1.0',CTRL,'Z8.BZR03-F@0.1.0'],capital=S,variants={'Z8.'+tag+'-'+k+'@0.1.0':v for k,v in tests.items()},costs=dict(main=.001,stress=.003),windows=dict(primary=['2021-05-03','2026-12-10',1409],proxy=109,original=1300,HYPE=318,BZ=175,unmixed=70),data_visibility=dict(inputs=[verify(feed),verify(rank),digest(a.T/'results.json'),digest(n.W1/'results.json')],code={Path(k).name:digest(Path(k))for k in [__file__,*extra]}),execution='Daily NY joint cutoff unchanged. First common close Apr 1 anchors performance, from next open only BNO fill leg maps to BZ; hold actual-marked lots, funding in (close,fill] on prior, (fill,close] on post, signed payments, unchanged capital rescaling. GTX proxy open trade minus or plus one tick, strict through, 1%/0.5% aggressive opposite volume until NY close. M uses opening exactly for diagnostic. Unfilled residual held, replan next close. BZ funding replaces its synthetic financing. No actual orders.',scoring='min dual common Calmar with calendar DD, CAGR, terminal and turnover, fixed 75k sizing, monthly switch attribution, no forward promotion',parameters=details))
@lru_cache(None)
def inputs():
 verify(feed);verify(rank)
 z=dict(np.load(rank/'signal.npz'));f=np.load(feed/'ticks.npz')['fund'];b=np.load(feed/'minutes.npz')['bars']
 return NS(**z,b=b,ft=np.rint(f[:,0]/1000)*1000,fc=np.r_[0.,np.cumsum(-f[:,1]*f[:,2])])
class Layer:
 def __init__(self,c,key,signal,method,policy=None):
  self.c=c;self.key=key;self.z=z=inputs();self.start=int(z.start);self.method=method;self.policy=policy
  self.slot=a.engine0.roster(False).copy();self.dates=list(a.rt.ds)
  assert self.dates==z.dates[:1301].tolist()
  px,self.off=a.rt.panel();self.px=px.copy()
  np.testing.assert_allclose(self.px[self.off:,:4],z.prices[:1301,:4],rtol=1.e-10)
  self.px[self.off:,3]=z.series[['BNO','BZraw','BZtotal'].index(signal),:1301]
  for i in self.slot:
   if i>=self.start:
    self.slot[i]=a.cap.winner(self.px[self.off+i-105],self.px[self.off+i])
  self.records=[];self.journal=[]
 def panel(self,d):
  assert list(d.ds)==self.dates
  self.journal=[];self.records=[]
  if self.policy:self.policy.start(self)
  if self.method=='ETF':return d
  z=self.z;px=np.array(d.cl['BNO'],float);op=np.array(d.op['BNO'],float)
  px[self.start:]=z.mark[:len(px)-self.start]
  for j in range(self.start+1,len(px)):
   t=stamp(self.dates[j],True);idx=np.searchsorted(z.b[:,0],t)
   assert z.b[idx,0]==t
   op[j]=z.b[idx,1]
  return NS(ds=d.ds,room=d.room,fee=d.fee,cl=dict(d.cl,BNO=px),op=dict(d.op,BNO=op))
 def order(self,i,raw,old,recipe,cap):
  if self.method=='cash' and i>=self.start:raw[3]=0.
  if self.policy:raw=self.policy.decide(i,raw,old,recipe,cap)
  return raw
 def execute(self,i,eq,d,q,units,cl,op,sold,buys):
  self.funding=self.vendor=0.
  if self.method=='ETF' or i<self.start:return
  z=self.z;h='BNO';day=self.dates[i+1];prev=self.dates[i]
  old=q.get(h,0.);req=units[h]-old
  if i==self.start:assert abs(old)<1.e-9
  if max(old,abs(req))<1.e-10:return
  t0=stamp(prev);t1=stamp(day);t=stamp(day,True)
  j,k=np.searchsorted(z.b[:,0],[t,t1])
  lots=abs(req) if self.method=='market' else math.floor(abs(req)*100+1.e-8)/100
  if abs(units[h])<1.e-10 and req<0:lots=old
  side=np.sign(req);ref=op[h];limit=ref-(0. if self.method=='market'else side*.01)
  left=lots;cash=0.;first=last=0;done=0.
  if side>0 and lots*limit<5 and self.method!='market':left=0.
  if left>1.e-10 and side!=0:
   for r in z.b[j:k]:
    time0,opening,hi,lo,close,vol,usd,buyer=r
    if self.method!='market':
     if (side>0 and lo>=limit-1.e-8)or(side<0 and hi<=limit+1.e-8):continue
     qty=(usd-buyer if side>0 else buyer)/limit
     fill=min(left,math.floor(qty*(1 if self.c=='main'else .5))/100)
    else:fill=left
    if fill<=1.e-10:continue
    if not first:first=time0
    last=time0;left-=fill;done+=fill
    cash+=side*fill*(z.fc[np.searchsorted(z.ft,t1,'right')]-z.fc[np.searchsorted(z.ft,time0,'right')])
    if left<=1.e-9:break
  cash+=old*(z.fc[np.searchsorted(z.ft,t1,'right')]-z.fc[np.searchsorted(z.ft,t0,'right')])
  self.funding=0. if self.method=='gross' else cash
  units[h]=max(0.,old+side*done);op[h]=limit
  if req<0 and abs(req)-done>1.e-9:
   for s in units:
    if s!=h:units[s]=min(units[s],q.get(s,0.))
  self.records.append(dict(date=prev,end=day,old=old,order=req,executable=lots,filled=side*done,leaves=abs(req)-done,limit=limit,open=ref,first=first,last=last,qty=units[h],notional=done*limit,mark0=cl[h],mark1=d.cl[h][i+1],funding=self.funding,fee=done*limit*d.fee,eq=eq,missing=int(t0<1782273600000<=t1)))
 def cost(self,i,amount,rate,eq,duration,cl,op,q,units,pl,extra,d):
  if self.method=='ETF' or i<self.start:return amount
  h='BNO'
  if self.records and self.records[-1]['date']==self.dates[i]:
   r=self.records[-1]
   base=rate/365.25*((duration-.25)*q.get(h,0.)*cl[h]+.25*units[h]*op[h])
   amount-=base
   pl[h]+=self.funding
   r.update(removed=base,pnl=pl[h],rate=rate)
   realized=sum((q.get(s,0.)-units[s])*op[s]-abs(q.get(s,0.)-units[s])*op[s]*d.fee for s in units)
   extra['confirmed']=min(extra['confirmed'],max(0.,realized))
  return amount
 def row(self,i,recipe,old,row,target,units,cl,op,d):
  w=recipe.info['winner'];j=assets.index(w) if w in assets else -1
  self.journal.append(dict(i=i,date=self.dates[i],winner=w,held=old[j]if j>=0 else 0.,prior=sum(old),raw=row['pre'],goal=row['goal'],budget=row['budget'],reserve=row['reserve'],net=row['third'],oil=units['BNO']*d.cl['BNO'][i+1]/row['equity'],fee=row['fee'],fin=row['carry_cost'],turn=row['turn']))
def hooked(fn,original,layer):
 t=original(fn)
 if fn.__name__=='bind' and 'prevlegs=np.zeros(7);locked=np.zeros(2)' in t and 'desired=par' in t:
  def change(src,repl):
   nonlocal t
   assert t.count(src)==1,src
   t=t.replace(src,repl)
  change('    basis={};bank=0.',"    from tools.soxs_template.z8_bzr03_book_r2 import active as bz\n    d=bz.panel(d)\n    basis={};bank=0.")
  change('        goal=np.asarray(raw,float)','        raw=bz.order(i,raw,old,recipe,cap)\n        goal=np.asarray(raw,float)')
  change('        amount=sum(abs(units[s]-q.get(s,0.))*op[s]for s in universe)','        assert venue is None\n        bz.execute(i,eq,d,q,units,cl,op,sold,buys)\n        amount=sum(abs(units[s]-q.get(s,0.))*op[s]for s in universe)')
  change('        net=sum(pl.values())-eq*resize*d.fee-carry_cost','        carry_cost=bz.cost(i,carry_cost,rate,eq,duration,cl,op,q,units,pl,extra,d)\n        net=sum(pl.values())-eq*resize*d.fee-carry_cost')
  change('        bank-=amount*d.fee+carry_cost+eq*resize*d.fee','        bank+=bz.funding\n        bank-=amount*d.fee+carry_cost+eq*resize*d.fee')
  change('        step.last=row;rows.append(row)','        bz.row(i,recipe,old,row,target,units,cl,op,d)\n        step.last=row;rows.append(row)')
 return t
active=None
@lru_cache(None)
def engine():return a.entry(a.settings())
def run(c,key,sig,method,policy=None,scene='normal',scale=None):
 global active
 tick=time.time();active=layer=Layer(c,key,sig,method,policy)
 orig=inspect.getsource
 with patch.object(inspect,'getsource',lambda fn:hooked(fn,orig,layer)),patch.object(a.engine0,'roster',lambda ex:layer.slot):
  full,late=a.entry(a.settings())
  if scene=='normal' and method=='ETF':combo,x,t=full(c,'109b',scale=scale)
  else:
   x,t=late(c,'109b',scene,scale=scale)
   combo=splice(x,c)
 assert len(layer.journal)==1300,len(layer.journal)
 if not policy:
  for i,j in layer.slot.items():
   if i<1300:assert layer.journal[i]['winner']==(assets[j] if j>=0 else 'CASH'),(key,i,j,layer.journal[i])
 if method=='ETF' and policy is None:
  a.same(combo,a.eng.load(a.T/f'{c}-109b.npz'),'control')
  a.same({**x,**{k:v for k,v in t.items()if k!='early'}},a.eng.load(n.W1/f'{scene}-{c}.npz'),'frozen')
 if not policy and scene=='normal':
  np.testing.assert_allclose(combo['nav'][:110+layer.start],a.eng.load(a.T/f'{c}-109b.npz')['nav'][:110+layer.start],rtol=2.e-15,atol=1.e-14)
 print(c,key,scene,round(time.time()-tick,2),a.z.metric(combo,0,1409),len(layer.records),flush=True)
 return combo,x,t,layer
def splice(x,c):
 u=a.eng.load(a.T/f'{c}-109b.npz');b=x['book'];i=a.eng.days[109]
 return dict(nav=np.r_[u['nav'][:109],u['nav'][109]*x['nav']/S],cal=np.r_[u['cal'][:i],u['cal'][i]*x['cal']/S],turn=np.r_[u['turn'][:109],b[:,10]],rows=np.r_[u['rows'][:109],np.c_[a.m.money(x),b[:,[8,6,7,5,4]]]/S],bridge=u['bridge'])
def persist(d,c,key,out):
 combo,x,t,layer=out
 stem=c+'-'+key
 write(d,stem+'-intent',layer.journal)
 if layer.records:write(d,stem+'-fills',layer.records)
 store(d/(stem+'.npz'),**combo,book=x['book'],limits=x['limits'],approval=t['approval'],decision=x['decision'],prior=x['prior'],third=x['third'],core=x['core'],goal=x['goal'])
def runmain(d=trial):
 freeze_run(d,'BZR03',arms,'E archive check, G leave out funding, F primary, P raw price rank, T total return rank, M friction diagnostic NY opening, C oil pays cash.')
 for c in COST:
  for k,(sig,method)in arms.items():
   if (d/(c+'-'+k+'.npz')).exists():continue
   if k in ('E','F','G','M') and c=='main':
    for f in (rt/'trial-r1').glob('main-'+k+'*'):atomic_write(d/f.name,f.read_bytes())
    if k!='E':continue
    a.same({k:v for k,v in a.eng.load(d/'main-E.npz').items() if k in ['nav','cal','turn','rows','bridge']},a.eng.load(a.T/'main-109b.npz'),'reuse')
    continue
   out=run(c,k,sig,method)
   persist(d,c,k,out)
  store(d/(c+'-JLR96.npz'),**a.origin.view(c,'JLR96'))
 seal(d,verified='E matches all original daily series')

