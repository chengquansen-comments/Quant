"""BZW26–30. Separate signal, turnover and confirmed capital. History only."""
from .z8_bzw25_verify import *
from . import z8_bzw25_audit as prior25
from collections import defaultdict,Counter
from dataclasses import dataclass,replace,asdict
import contextlib,io,datetime,hashlib,zipfile,time
home26=R/'z8-bzw26-30_20261230'
protocol26=home26/'00-plan'
d26=home26/'01-friction';d27=home26/'02-hurdle';d28=home26/'03-credit';d29=home26/'04-simple'
d30=home26/'05-robust';gate30=home26/'06-locked';summary30=home26/'07-audit'
@dataclass(frozen=True)
class Model:
 action:str='original'
 transfer:str='legacy'
 h:int=105
 mix:str='one'
 fresh:bool=False
 guard:bool=False
 share:float=.5
r26={'26H':Model('hold'),'26D':Model(transfer='sell'),'26S':Model(transfer='cross')}
r27={'27C':Model('cost'),'27E':Model('cost',fresh=True),'27F':Model('fees')}
r28={'28H':Model(transfer='half'),'28P':Model(transfer='pace'),'28C':Model('cost','half')}
r29={'29P':Model('persist'),'29F':Model('hold',fresh=True),'29T':Model('short')}
# 30S = shrink a whole-position switch. 30V = aggregate rankings across horizons.
# 30R = split approvals by support at three horizons with no same-order sale credit.
r30={'30S':Model('hold','reserve',fresh=True,guard=True),'30V':Model('hold',fresh=True,guard=True,mix='votes'),'30R':Model('hold','reserve',mix='blend',fresh=True,guard=True)}
paths26={'F':trial,'E':trial,'JLR96':trial,'20A':pa,'20G':p4,'22H':d22,'24F':d24,'24T':d24,**dict.fromkeys(r26,d26),**dict.fromkeys(r27,d27),**dict.fromkeys(r28,d28),**dict.fromkeys(r29,d29),**dict.fromkeys(r30,d30)}
cfg26=r26|r27|r28|r29|r30
cost26=('main','stress')
def catalog26(d):return home26.parent.parent/'backtest_catalog'/home26.name/d.name/'backtest_record.json'
def freeze26(d,k,models,parents,src,notes):
 d.mkdir(parents=True,exist_ok=True)
 freeze(d,dict(strategy_id='Z8.BZW'+k,strategy_version='0.1.0',variants={'Z8.BZW'+q+'@0.1.0':asdict(v)for q,v in models.items()},baseline='Z8.BZR03-F@0.1.0',controls=[CTRL,'Z8.JLR96@0.1.0','Z8.BZW22H@0.1.0','Z8.BZW24F@0.1.0','Z8.BZW24T@0.1.0'],capital=S,costs=dict(main=.001,stress=.003),windows=dict(common=['2021-05-03','2026-12-10',1409],proxy=109,original=1300,pre=1091,post=318,BZ=175,trainEnd=a.dates[split21],test=[a.dates[split21+1],a.dates[-1],1409-split21]),execution='Original completed daily decision and next session. Fixed scale, continuous portfolio ledger. Prior and pending claims survive until confirmed. No orders; previous 109 proxy returns frozen. Original BNO signals, modeled BZ 1m GTX and recorded funding after launch. Costs of transfer and actual turnover in the same ledger.',data_visibility={'parents':{str(q.relative_to(R)):verify(q)for q in parents},'code':{Path(v).name:digest(Path(v))for v in (__file__,src,engine9.__file__,Path(__file__).with_name('z8_bzw17_peak.py'),Path(__file__).with_name('z8_bzw20_check_r1.py'))}},parameters=notes,scoring='Freeze all mechanisms and the robustness adaptation before outcomes. First four rounds scored on pre-2025 lower dual common Calmar. Fifth is actual new construction + minimax over train shocks, then fixed historical holdout. 20 pp CAGR / 5pp calendar DD hurdle and full workgroup standard. No promotion.'))
def seal26(d,tab=None,**kw):
 if tab:
  for k,t in tab.items():
   if t:write(d,k,t)
 finish(d,dict(production=False,orders=False,forward=0,**kw))
 q=catalog26(d);q.parent.mkdir(exist_ok=True,parents=True)
 write_frozen(q,dict(strategy_id=read_json(d/'protocol.json')['strategy_id'],artifacts_sha256={'protocol.json':digest(d/'protocol.json'),'results.json':verify(d)}))
def good26(d):
 if not (d/'results.json').exists():return False
 h=verify(d);assert read_json(catalog26(d))['artifacts_sha256']==dict(zip(['protocol.json','results.json'],[digest(d/'protocol.json'),h]))
 for f,sha in read_json(d/'protocol.json')['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==sha
 return True
def plan26():
 if good26(protocol26):return
 for d in (d21,d22,d23,d24,d25,pair25,leave25,final25):check21(d)
 freeze26(protocol26,'26-30',cfg26,[trial,final25,leave25,d22,d24,check,ledger13,rank],__file__,dict(
 premise='Only five transitions with inherited stock, four with a new positive target under F. Do not estimate a hard threshold on this population. Separate matched-notional, execution and price effects. Compare active continuance with new selection, staged transfer and simplification. Existing 22H and previously identified cases are known history.',
 first='26H retain positive stock through month boundary; revert to current original monthly choice after confirmed flat. 26D exit first and wait for a later decision; 26S keep decreasing old by 5 pp maximum voluntary per decision, fund new from independently available cash. Strict core priority.',
 second='27C keeps a viable old asset unless 21 times the difference in trailing daily log returns exceeds roundtrip execution plus triangular cash drag as a 5-point ramp grows. 27E repeats with fresh selection when empty. 27F fees only. Not a forecast guarantee.',
 third='28H inherit half of the remaining authorized ticket after old is fully closed. 28P limit extra step to 10pp. 28C combine 27C with half catch-up. Existing confirmed nominal is a ceiling, not new cash. Revoke immediately as budget contracts, on different nominee or inactive orders.',
 fourth='29P only switch on same challenger twice at consecutive monthly decisions while incumbent positive. 29F held incumbent receives month boundary preference, fresh reselection when empty. 29T compare signed 20-period return without estimating fills. Remove novel condition entirely if not robust.',
 fifth='Construct three new policies. 30S shrink 22H divergence toward original monthly winner by reserving up to half for the viable incumbent. 30V horizon voting 84/105/126 with 105 tie priority, start on cash demand and extend a positive incumbent. 30R use the challenger supported by those votes and combine a capped legacy holding with fractional confidence. Continuous 20A guard on all. Old plus new cannot exceed independently approved capital on transition. Fit robustness through 2024 only via maximization of worst dual annualized incremental log growth including single decision lag, half fill, removal of best 63-day block, removal of all of September 2024, and normal. Rank 30S,V,R only with zero-improvement F fallback. Report best even on failure; do not rerank on holdout.',
 evidence='All variants cross-cost on identical windows. Check opening obligations under partial execution, known September event restored to F nomination once, normal/lag and partial comparisons, 84/126 neighboring central clocks and removal of oil, order of 63-day block contributions, 126/252 both ends, match sleeve gross, local and reused family PBO/DSR, rolling and expanding. Holdout is seen historical data; report evidence gaps.'))
 seal26(protocol26,designEnd=split21)
def leader26(score):
 j=int(np.argmax(score));return j if score[j]>0 else -1
def asset26(j):return assets[j]if j>=0 else 'CASH'
class Plan26(Gate17):
 def __init__(self,model,c,omit=-1,withdraw=False):
  super().__init__('E5');self.cfg=model;self.cost=c;self.omit=omit;self.withdraw=withdraw
  self.guard=states21('pause',5)
 def start(self,b):
  super().start(b);self.owner=-1;self.lastpick=-1;self.monthly=-1;self.credit=0.;self.pace=0.;self.target=-1;self.seed=0.;self.remain=-1;self.locked=0.;self.pending=False
 def record(self,i,q,units,pl,closes):pass
 def adjust(self,i,prior,deploy,eq,cap,reserve,passive):
  # No fill or future mark from this session used to approve cash now.
  self.log[-1]['principal']=reserve+passive
  return passive
 def decide(self,i,raw,old,recipe,cap):
  z=self.cfg;day=self.b.dates[i];p=self.b.px;t=i+self.b.off;pos=np.array(old[:4]);prior=pos.sum();flat=prior<1.e-8
  fee=.001 if self.cost=='main'else .003;due=recipe.info['refund'];free=cap>due+1.e-10;roll=i in self.b.slot
  windows=[z.h-21,z.h,z.h+21]
  scores=np.log(p[t,:4]/p[t-np.array(windows),:4])
  if self.omit>=0:scores[:,self.omit]=-np.inf
  votes=np.array([leader26(y)for y in scores]);vec=np.array([np.mean(votes==j)for j in range(4)])
  middle=int(votes[1]);candidate=middle
  if z.mix!='one':
   candidate=leader26(vec+np.where(vec>0,1.e-5*(np.arange(4)==middle),0.))
   if (votes<0).sum()>=2:candidate=-1
  if roll:self.monthly=candidate
  prev=self.owner
  ref=self.monthly
  incumbent=prev if prev>=0 and pos[prev]>1.e-8 else int(np.argmax(pos)) if not flat else -1
  viable=incumbent>=0 and (scores[1,incumbent]>0 if z.mix=='one'else np.sum(scores[:,incumbent]>0)>=2)
  edge=drag=0.
  # A grant belongs to the incumbent only while the actual position exists.
  if flat:
   self.owner=(candidate if z.fresh and free else ref)
  elif roll or (z.guard and not viable):
   alt=ref if roll else candidate
   if not viable or alt<0 or incumbent==alt:self.owner=alt
   elif z.action=='hold':self.owner=incumbent
   elif z.action=='persist':self.owner=alt if alt==self.lastpick else incumbent
   elif z.action=='short':
    short=p[t,:4]/p[t-20,:4]-1
    self.owner=alt if short[alt]>short[incumbent] else incumbent
   elif z.action in ('cost','fees'):
    r0=scores[1,incumbent]/z.h;r1=scores[1,alt]/z.h
    edge=21*(r1-r0);size=max(1.e-9,min(cap,pos[incumbent]))
    missing=sum(max(0.,1-.05*j/size)for j in range(1,22))
    drag=2*fee+(max(0.,r1)*missing if z.action=='cost'else 0.)
    self.owner=alt if edge>drag else incumbent
   else:self.owner=alt
  if roll:self.lastpick=ref
  if self.withdraw and day=='2024-09-03':self.owner=recipe.slot;self.remain=-1;self.locked=0.
  j=self.owner;inc=incumbent;ratio=0.;switch=(inc>=0 and inc!=j)
  oldOnly=prior-(pos[j]if j>=0 else 0.)
  previous=self.baseStep
  self.pace=previous;released=0.
  if z.transfer=='reserve':
   # Split only when the incumbent is actually held. Never rebuy the retained leg.
   if flat or self.remain<0 or pos[self.remain]<=1.e-8:self.remain=-1
   if roll and inc>=0 and viable and ref>=0 and inc!=ref and not self.forceToday(day):
    self.remain=inc;self.owner=j=ref;self.locked=pos[inc]
    ratio=z.share if z.mix=='one' else min(z.share,(1.-vec[ref]))
    self.share=ratio
   if self.remain==j or (self.remain>=0 and (scores[:,self.remain]>0).sum()<2):self.remain=-1
   if self.remain>=0:ratio=self.share
   oldOnly=prior-(pos[j]if j>=0 else 0.)
  if self.target!=j or cap<=1.e-9:self.credit=0.;self.pending=False
  self.target=j
  if z.transfer in ('half','pace') and j>=0 and oldOnly>1.e-8:
   self.credit=max(self.credit,min(prior,cap));self.pending=True
  self.credit=min(self.credit,cap)
  goal=np.zeros(len(old));seed=pos[j] if j>=0 else 0.
  if j>=0:
   baseq,_=a.cap.request(j,cap,old,due);available=baseq[j]
   if z.transfer in ('sell','half','pace')and oldOnly>1.e-8:
    available=0.
   elif z.transfer in ('half','pace')and self.pending and oldOnly<=1.e-8:
    released=max(0.,min(self.credit,available)-seed)
    self.pace=max(previous,min(.10,released*.5 if z.transfer=='half'else released))
    if released<=previous+1.e-10 or available<=seed+1.e-10:self.pending=False;self.credit=0.
   elif z.transfer in ('cross','reserve')and oldOnly>1.e-8:
    other=int(np.argmax(np.where(np.arange(4)!=j,pos,0.)))
    if z.transfer=='cross':retain=max(0.,pos[other]-.05)
    elif self.remain>=0 and self.remain!=j:
     other=self.remain;retain=min(pos[other],self.locked,self.share*cap)
    else:retain=0.
    # Old holdings can be retained within cap. Only the uncommitted amount may buy new.
    retain=min(retain,max(0.,cap-min(seed,cap)));goal[other]=retain
    available=min(available,max(0.,cap-retain),seed+max(0.,cap-prior))
    if pos[j]<=1.e-10 and sum(pos>1.e-10)>=3:available=0.
   if z.guard and self.guard[i+109,j]==2:
    available=min(available,seed)if seed>1.e-8 else .5*min(.025,available)
   goal[j]=available
  if self.omit>=0:assert goal[self.omit]==0.
  assert min(goal)>=0. and sum(goal)<=cap+1.e-9
  extra=np.maximum(goal[:4]-pos,0).sum()
  if oldOnly>1.e-8 and z.transfer in ('reserve','cross','sell','half','pace'):assert extra<=max(0.,cap-prior)+1.e-8
  if self.pace>previous+1.e-8:assert oldOnly<1.e-8 and j>=0 and self.pace<=.10 and released>previous
  recipe.info['winner']=asset26(j)
  self.log.append(dict(i=i,date=day,asset=asset26(j),base=asset26(recipe.slot),incumbent=asset26(incumbent),lead=asset26(candidate),roll=int(roll),flat=int(flat),prior=prior,other=oldOnly,cap=cap,refund=due,originalStep=previous,step=self.pace,confirmed=released,carry=self.credit,before=sum(raw),after=sum(goal),retained=sum(goal)-(goal[j]if j>=0 else 0.),newDemand=extra,edge=edge,drag=drag,votes=vec[j]if j>=0 else 0.,share=ratio,principal=0.))
  return goal
 def forceToday(self,day):return self.withdraw and day=='2024-09-03'
def play26(d,c,k,model,scene='normal',omit=-1,withdraw=False,minute=False):
 name=k+('-'+scene if scene!='normal'else '');key=c+'-'+name
 if (d/(key+'.npz')).exists():return
 hook0=engine9.hooked;pol=Plan26(model,c,omit,withdraw)
 def hook(fn,orig,b):
  s=hook0(fn,orig,b);tag='        raw=bz.order(i,raw,old,recipe,cap)'
  if tag in s:
   assert s.count(tag)==1 and s.count('        pace=.025 if last<=1.e-10 else .05')==1
   s=s.replace(tag,'        bz.policy.baseStep=.025 if last<=1.e-10 else .05\n'+tag)
   s=s.replace('        pace=.025 if last<=1.e-10 else .05','        pace=bz.policy.pace')
  return s
 with patch.object(engine9,'hooked',hook),contextlib.redirect_stdout(io.StringIO()):
  replay_checked()(d,c,k,pol,scene,minute)
 print('stored',key,flush=True)
def screen26(d,plans):
 dry={}
 for k in plans:
  val=design_stats(d,k);dry[k]=val
  print('screen',k,round(min(val[c]['calmar']for c in cost26),4),flush=True)
 seal26(d,screen=dry)
def run26():
 plan26()
 for d,k,plans,prev0 in [(d26,'26',r26,protocol26),(d27,'27',r27,d26),(d28,'28',r28,d27),(d29,'29',r29,d28)]:
  if good26(d):continue
  assert good26(prev0)
  freeze26(d,k,plans,[protocol26,prev0,trial],__file__,dict(design='All variants predeclared in plan. Grade with data through Dec 2024. Do not optimize on the post-design period.'))
  for key,cfg in plans.items():
   for c in cost26:play26(d,c,key,cfg)
  screen26(d,plans)
if __name__=='__main__':run26()

