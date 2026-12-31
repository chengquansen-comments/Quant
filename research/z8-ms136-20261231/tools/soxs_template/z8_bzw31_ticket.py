"""BZW31–35. Campaign entitlement is separate from actual inventory and overdue sales."""
from .z8_bzw30_report import *
import contextlib,io,datetime,hashlib,json,zipfile
from dataclasses import dataclass,asdict,replace
project=R/'z8-bzw31-35_20261231'
manifest=project/'00-protocol';e31=project/'01-ticket';e32=project/'02-shadow';e33=project/'03-takeover';e34=project/'04-lean';e35=project/'05-robust';hold35=project/'06-locked';evidence=project/'07-audit'
baseE=R/'z8-ms103-114_20261230'/'20-neighbor'
scenarios=('normal','half3','single')
@dataclass(frozen=True)
class Design:
 method:str
 center:int=105
v31={'31':Design('ticket')}
v32={'32':Design('virtual')}
v33={'33A':Design('preclose'),'33B':Design('confirm')}
v34={'34':Design('simple')}
v35={'35C':Design('committee'),'35R':Design('shrink'),'35S':Design('stable')}
variants35=v31|v32|v33|v34|v35
route35={**dict.fromkeys(v31,e31),**dict.fromkeys(v32,e32),**dict.fromkeys(v33,e33),**dict.fromkeys(v34,e34),**dict.fromkeys(v35,e35)}
def stem(k,case):return k if case=='normal'else k+'-'+case
def archive35(c,k,case='normal'):
 if k=='F':return loadp(trial,c,k)if case=='normal'else loadp(check,c,stem(k,case))
 if k=='E':
  if case=='normal':return loadp(trial,c,k)
  x=a.eng.load(baseE/(case+'-'+c+'.npz'))
  return {**x,**engine9.splice(x,c)}
 if k=='JLR96':return loadp(trial,c,k)
 return loadp(d30 if k=='30V'else route35[k],c,stem(k,case))
def daily35(c,k,case='normal'):
 return readtab(d30 if k=='30V'else route35[k],c+'-'+stem(k,case)+'-gate')
def link35(d):return project.parent.parent/'backtest_catalog'/project.name/d.name/'backtest_record.json'
def lock35(d,name,configs,pins,script,memo):
 d.mkdir(parents=True,exist_ok=True)
 freeze(d,dict(strategy_id='Z8.BZW'+name,strategy_version='0.1.0',variants={'Z8.BZW'+k+'@0.1.0':asdict(v)for k,v in configs.items()},baseline='Z8.BZW30V@0.1.0',controls=[CTRL,'Z8.BZR03-F@0.1.0','Z8.JLR96@0.1.0'],capital=S,costs=dict(main=.001,stress=.003),windows=dict(full=['2021-05-03','2026-12-10',1409],proxy=109,original=1300,trainEnd='2024-12-31',late=['2025-01-02','2026-12-10',487],preHype=1091,withHype=318,contract=175),data_visibility=dict(inputs={str(q.relative_to(R)):verify(q) for q in pins},code={Path(q).name:digest(Path(q))for q in [__file__,script,engine9.__file__,Path(__file__).with_name('z8_bzw17_peak.py'),Path(__file__).with_name('z8_bzw20_check_r1.py')]}),parameters=memo,execution='Fixed 75000 U, daily common close only, original NY next-session execution, actual inventory and pending obligations, old 109 proxy unchanged, 1300 normal/half3/single. BNO signal and actual historical BZ minute/funding from launch per F, no hourly trading. E is the unmodified MS109b reference including original oil proxy. No orders.',scoring='Lower dual common Calmar, return, calendar drawdown and gap to 30V by scenario, forward and survival gates. 20pp CAGR or 5pp drawdown and full robustness required. Freeze fifth-round lower-tail design, do not choose on later results.'))
def close35(d,rows=None,**kw):
 if rows:
  for k,t in rows.items():
   if t:write(d,k,t)
 finish(d,dict(orders=False,forward=0,production=False,**kw))
 b=link35(d);b.parent.mkdir(parents=True,exist_ok=True)
 write_frozen(b,dict(strategy_id=read_json(d/'protocol.json')['strategy_id'],artifacts_sha256={'protocol.json':digest(d/'protocol.json'),'results.json':verify(d)}))
def sealed35(d):
 if not (d/'results.json').exists():return False
 assert read_json(link35(d))['artifacts_sha256']=={'protocol.json':digest(d/'protocol.json'),'results.json':verify(d)}
 for f,h in read_json(d/'protocol.json')['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==h
 return True
def protocol35():
 if sealed35(manifest):return
 assert good26(d30) and good26(audit30)
 a.valid(baseE)
 lock35(manifest,'31-35',variants35,[d30,audit30,trial,check,baseE,rank,ledger13],__file__,dict(
 premise='A forced exit cancels continuation rights at signal time. Any unsettled stock is an obligation only. Upstream cap and refund can legitimately vary by execution. Do not feed a normal execution tape to other scenarios.',
 clock='All variants keep the 30V 84/105/126 positive winner vote with original ties and sign quorum, and 20A brake. Use time t and earlier. Start new right only with capacity. Existing right dies if two windows lose positive sign or no cap. Preserve pre-grant 109 and original controls.',
 v31='Ticket only; when eligible, recover original actual sizing. No instrument is inferred from old shares. Open with net room, renew until gross approved budget withdrawn. Physical gate applies after selection.',
 v32='Virtual portfolio decision includes target, slot, marked signal exposure and step memory; uses prior virtual target rolled by known signal closes, simulated intent only, no fabricated capital. Independent from actual fills for identical inputs. Realizable target capped separately by cap, actual core claim, unpaid old obligation and the original intake step.',
 v33='33A pre-nominates from previous completed ballot if still eligible. 33B requires two consecutive gross and net availability observations before acquiring a fresh right, renew per 32. Never infer winner from old shares.',
 v34='34 removes virtual amounts and net-availability memory from identity. Gross capacity alone starts the ticket, but opening an order still requires real approval.',
 v35='Construct three causal electorate policies. 35C majority over virtual 32,33A,33B including cash. 35R same plus shrink only new increments to fraction of agreeing clocks. 35S keep valid virtual incumbent; while vacant require the two most recent ballots to agree before issuing, no retroactive grants. Original asset-vote windows unchanged.',
 objective='Step five optimizes adverse design path relative annualized log growth vs F, including main/stress, normal/half3/single, removing best 63-return contribution, and removal of Sep 2024. Subtract worst negative scenario gap of this version vs own normal after removing corresponding baseline gap (one-sided downside only). Include zero fallback F; stress highest fifth arm even if fallback. Benchmark 30V,31,32,33,34 separately. No hindsight high-score substitution.',
 checks='Original sample after bridge scored separately; supplemental fixed-prefix calendar 1409. Compare active identity disagreements with either positive demand and both positive, same-input inventory permutation test, original 30V vs E and F. Neighbors 63/84/105 and 105/126/147 for primary. 126/252 ends, remove largest and top3, both costs, lag, stuck, exOil, average match, time folds and local cumulative PBO/DSR. No independent forward.'))
 tests=[]
 for c in cost26:
  q=archive35(c,'E');orig=engine9.splice(a.eng.load(baseE/('normal-'+c+'.npz')),c)
  for j in ['nav','cal','rows','turn']:np.testing.assert_allclose(q[j],orig[j],rtol=1.e-11,atol=1.e-10)
  for case in scenarios:
   for k in ['E','F','30V']:
    x=archive35(c,k,case);np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
    tests.append(dict(cost=c,key=k,case=case,n=len(x['nav'])-1,inputs='frozen'))
 close35(manifest,dict(reuse=tests))
def ballot(p,t,h):
 rates=np.log(p[t,:4]/p[t-np.array([h-21,h,h+21]),:4])
 products=np.array([leader26(v)for v in rates]);votes=np.array([np.mean(products==j)for j in range(4)])
 winner=leader26(votes+np.where(votes>0,1.e-5*(np.arange(4)==products[1]),0.))
 if sum(products<0)>=2:winner=-1
 return winner,(rates>0).sum(0)>=2
def fresh_ticket(old,choice,valid,cap,due,method):
 if cap<=1.e-10:return -1
 if old>=0 and valid[old]:return old
 return choice if method=='simple'or cap>due+1.e-10 else -1
class Paper:
 def __init__(self,method):self.method=method;self.j=-1;self.size=0.;self.available=False
 def transition(self,leader,viable,past,priceRatio,cap,due,warning):
  prev=self.j;live=prev>=0 and viable[prev] and self.size>1.e-10
  free=cap>due+1.e-10
  j=-1
  if cap>1.e-10:
   if live:j=prev
   elif free:
    if self.method=='preclose':j=past if past>=0 and viable[past]else leader
    elif self.method=='confirm':j=leader if self.available else -1
    elif self.method=='stable':j=leader if past==leader else -1
    else:j=leader
  self.available=free
  value=0.
  if j>=0:
   prior=self.size*priceRatio[j] if j==prev else 0.
   goal=min(cap,max(prior,cap-due))
   if warning[j]:goal=min(goal,prior if prior>1.e-10 else .0125)
   value=min(goal,prior+(.05 if self.size>1.e-10 else .025))
  self.j=j if value>1.e-10 else -1;self.size=value
  return self.j,value
class Entitle(Gate17):
 def __init__(self,design,omit=-1):
  super().__init__('E5');self.spec=design;self.guard=states21('pause',5);self.omit=omit
 def start(self,b):
  super().start(b);self.owner=-1;self.past=None;self.hands=[Paper(x)for x in ('virtual','preclose','confirm','stable')]
 def record(self,*args):pass
 def decide(self,i,raw,old,recipe,cap):
  p=self.b.px;idx=self.b.off+i;due=recipe.info['refund'];method=self.spec.method
  choice,valid=ballot(p,idx,self.spec.center)
  if self.past is None:self.past=ballot(p,idx-1,self.spec.center)[0]
  return self.intent(i,raw,old,recipe,cap,due,choice,valid,p[idx,:4]/p[idx-1,:4])
 def intent(self,i,raw,old,recipe,cap,due,choice,valid,ratio):
  method=self.spec.method;prev=self.owner
  pause=self.guard[i+109]==2;last=self.past
  panel=[z.transition(choice,valid,last,ratio,cap,due,pause)for z in self.hands]
  virtual=0.;support=1.
  if method in ('ticket','simple'):
   j=fresh_ticket(prev,choice,valid,cap,due,method)
  elif method in ('committee','shrink'):
   group=[v[0] for v in panel[:3]];j=max(group,key=group.count);support=group.count(j)/3
   virtual=np.mean([q for k,q in panel[:3]if k==j])
  else:j,virtual=panel[{'virtual':0,'preclose':1,'confirm':2,'stable':3}[method]]
  self.past=choice;self.owner=j
  # Inventory enters only below. Each scenario supplies its own current upstream cap and refund.
  held=old[j] if j>=0 else 0.;debt=max(0.,sum(old)-held);target=np.zeros(len(old))
  eligible=self.owner>=0 and prev==j
  desired=0.;allowed=0.
  if j>=0:
   allowed=a.cap.request(j,cap,old,due)[0][j]
   desired=allowed if method in ('ticket','simple') else min(allowed,virtual)
   if pause[j]:desired=min(desired,held if held>1.e-8 else .0125)
   if method=='shrink':desired=min(desired,held+support*max(0.,desired-held))
   target[j]=min(desired,held+max(0.,cap-sum(old))) if debt>1.e-10 else desired
   if held<=1.e-10 and sum(np.array(old)>1.e-10)>=3:target[j]=0.
  value=sum(target)
  assert value<=cap+1.e-9 and value<=allowed+1.e-9 and min(target)>=0
  if debt>1.e-10:assert max(0.,value-held)<=max(0.,cap-sum(old))+1.e-9
  recipe.info['winner']=asset26(j)
  self.log.append(dict(i=i,date=self.b.dates[i],asset=asset26(j),previous=asset26(prev),lead=asset26(choice),retained=int(eligible),prior=sum(old),actual=asset26(int(np.argmax(old))if sum(old)>1.e-8 else -1),held=held,debt=debt,cap=cap,refund=due,shadow=virtual,allowed=allowed,after=value,limited=desired-value,warning=int(j>=0 and pause[j]),current=asset26(panel[0][0]),previousClock=asset26(panel[1][0]),confirmClock=asset26(panel[2][0]),support=support,released=0.))
  return target
def execute35(d,c,k,spec,case,minute=False):
 name=c+'-'+stem(k,case)
 if (d/(name+'.npz')).exists():return
 with contextlib.redirect_stdout(io.StringIO()):replay_checked()(d,c,k,Entitle(spec),case,minute)
 print(name,flush=True)
def first_four():
 protocol35()
 for d,key,models,prev in [(e31,'31',v31,manifest),(e32,'32',v32,e31),(e33,'33',v33,e32),(e34,'34',v34,e33)]:
  if sealed35(d):continue
  assert sealed35(prev)
  lock35(d,key,models,[manifest,prev,trial,check,d30],__file__,dict(rule=read_json(manifest/'protocol.json')['parameters']['v'+key],path='Locked design. No selection on post-2024.'))
  for k,v in models.items():
   for c in cost26:
    for case in scenarios:execute35(d,c,k,v,case)
  close35(d,arm=list(models))
if __name__=='__main__':first_four()

