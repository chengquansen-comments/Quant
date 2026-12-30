"""BZW21–24. Frozen historical third-sleeve alternatives on the original MS109b book."""
from .z8_bzw20_verify import *
import contextlib,io,datetime,hashlib,zipfile
from dataclasses import dataclass,asdict,replace
root21=R/'z8-bzw21-25_20261230'
pr=root21/'00-plan';d21=root21/'01-monitor';d22=root21/'02-entry';d23=root21/'03-rotation';d24=root21/'04-simplify';d25=root21/'05-falsify';final25=root21/'06-audit'
split21=a.dates.index('2024-12-31')
@dataclass(frozen=True)
class Spec:
 guard:str='pause'
 entry:str='original'
 cycle:str='month'
 rule:str='rank'
 h:int=105
 horizon:int=5
models21={'21A':Spec(),'21G':Spec('reduce'),'21R':Spec('repair')}
models22={'22F':Spec(entry='fresh'),'22T':Spec(entry='confirm'),'22H':Spec(entry='fresh',cycle='held')}
models23={k:Spec(entry='fresh',cycle=cycle,rule='both')for k,cycle in [('23M','month'),('23W','week'),('23D','day')]}
parents21={'F':trial,'20A':pa,'20G':p4,'11':books,'JLR96':trial,'E':trial}
def cat21(d):return root21.parent.parent/'backtest_catalog'/root21.name/d.name/'backtest_record.json'
def freeze21(d,name,plans,parents,src,notes):
 d.mkdir(parents=True,exist_ok=True)
 freeze(d,dict(strategy_id='Z8.BZW'+name,strategy_version='0.1.0',variants={'Z8.BZW'+k+'@0.1.0':asdict(q)for k,q in plans.items()},baseline='Z8.BZR03-F@0.1.0',controls=['Z8.BZW20A@0.1.0','Z8.BZW20G@0.1.0',CTRL,'Z8.JLR96@0.1.0'],capital=S,windows={'common':['2021-05-03','2026-12-10',1409],'design':[a.dates[0],a.dates[split21],split21],'holdout':[a.dates[split21],a.dates[-1],1409-split21],'proxy':109,'original':1300,'postHYPE':318,'BZ':175},costs=dict(main=.001,stress=.003),execution='MS109b common completed close. No intraday signals. Original next NY session, funding and old obligations. Reuse BZR03 F minute fill adapter for BZ after listing. Core demand and reserved capital unchanged. First 109 periods inherited.',parameters=notes,scoring='Freeze candidates before reading 2025–26 outcomes. Priority: lower dual Calmar in design years, then simplify. Material objective 20 pp CAGR or 5 pp DD under both costs. Separate historical out-of-time window, not fresh forward.',data_visibility={'parents':{str(q.relative_to(R)):verify(q)for q in parents},'code':{Path(q).name:digest(Path(q))for q in [__file__,src,engine9.__file__,Path(__file__).with_name('z8_bzw17_peak.py'),Path(__file__).with_name('z8_bzw20_check_r1.py')]}}))
def done21(d,tab=None,**details):
 if tab:
  for k,t in tab.items():
   if t:write(d,k,t)
 finish(d,dict(orders=False,production=False,forward=0,**details))
 q=cat21(d);q.parent.mkdir(exist_ok=True,parents=True)
 write_frozen(q,dict(strategy_id=read_json(d/'protocol.json')['strategy_id'],artifacts_sha256={'protocol.json':digest(d/'protocol.json'),'results.json':verify(d)}))
def check21(d):
 h=verify(d);assert read_json(cat21(d))['artifacts_sha256']==dict(zip(['protocol.json','results.json'],[digest(d/'protocol.json'),h]))
 for f,v in read_json(d/'protocol.json')['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==v
 return h
def ready21(d):
 if not (d/'results.json').exists():return False
 check21(d);return True
def meta21(d):return read_json(d/'results.json')['results']
def verify_parents():
 for p in (p0,p1,p2,p3,p4,p5,pa,p6):valid17(p)
 verify13(lots13);check16(run16)
def plan21():
 if ready21(pr):return
 verify_parents()
 notes=dict(hypothesis='20A/G start listening only after entry. A broken trend can persist while capital is unavailable. Treat a fresh allocation as a decision to underwrite current leadership. Hold the winner across calendar changes until both long and short relative evidence supports a challenger. Falsifiers: outside oil, new asset basket, costs, lag, turnover and old inventory.',
 count='Main F 31 first, 30 re-entries, 10/14 previous-week alerts. 530/185/336/358 historical held-winner days by signal asset. No isolated price cutoffs.',
 signal='Daily independent per-asset E5 alert from frozen signals: decline and 5d volatility above 20d and 5d signed efficiency below 20d. Confirm only if next close lower and below five prior closes before warning. Pause adds for up to five decisions or reclaim. During active protection new starters from zero get half the permitted first step. 21G reduces actual by at most 25% and 2.5pp; 21R replaces time expiration by reclaim of support or 20d average.',
 entry='22F on top of 21A rechecks current positive 105 leader when physically flat with positive demand, maintains it until next monthly rebalance. 22T requires positive and superior 20-session strength before challenging. 22H waits for actual flat before new selection unless held 105 score nonpositive. No additional financing. Same score tie order as reference.',
 rotation='23M/W/D use 22F entry. With stock, first common day of month/week or each daily close tests 105 leader. Replace a positive incumbent only on positive and superior 20-session return. At nonpositive incumbent use the current positive leader or cash. No forced new asset on empty basket. Unfilled sells never authorize extra capital.',
 simplification='Remove continuous risk overlay, then the extra zero-position decision, then 20-day challenger confirmation from the leading round-3 route. Reuse historically identical paths. Lock cheapest mechanism with lower Calmar within 0.5% relative to round 3 design winner, both CAGR no worse by >0.5 pp and DD no worse by >0.1 pp, else retain round 3 leader. If no win over F still stress the selected research arm against F. Complexity order calendar-only, then confirmation, then separate re-selection, then risk monitor.',
 audit='2025–26 sealed by policy, previously seen markets. One additional execution day, third half and stuck in original 1300. 84/126 alternatives to 105. Matched gross by leg, true constant reservation shadow, 63-return event deletion including best cross-cost and top3, pre/post HYPE, remove both focus spells by decision day, actual ex-oil basket replay vs reconstructed ex-oil F, local and prior-family PBO (6/8), DSR and 126/252 both ends, rolling and expanding fit504 skip1 test126, year and asset groups. Cash shadow and attribution not tradable. Reject if risks fail. No automatic promotion.')
 freeze21(pr,'21-25',models21|models22|models23,[trial,pa,p4,p6,p0,check,rob16,review9],__file__,notes)
 done21(pr,selectionEnd=a.dates[split21],holdoutFirst=a.dates[split21+1])
def risk_series(z,mode,life):
 state=np.zeros((len(z['price']),4),int)
 if mode=='none':return state
 for j in range(4):
  mark=z['price'][:,j];level=0.;age=-1
  for i in range(1,len(mark)):
   if age>=0:
    age+=1
    release=(mark[i]>=np.mean(mark[max(0,i-19):i+1]) if mode=='repair' else age>=life)
    if mark[i]>=level or release:age=-1
    else:state[i,j]=2;continue
   if state[i-1,j]==1 and mark[i]<mark[i-1]and mark[i]<level:
    age=0;state[i,j]=2;continue
   if z['E5'][i,j]:state[i,j]=1;level=z['floor5'][i,j]
 return state
@lru_cache(None)
def states21(mode,life):return risk_series(frozen17(),mode,life)
class Transition(Gate17):
 def __init__(self,spec,omit=-1):
  super().__init__('E5');self.cfg=spec;self.omit=omit;self.signals=states21(spec.guard,spec.horizon)
 def start(self,b):
  super().start(b);self.owner=-1
 def record(self,*args):pass
 def decide(self,i,raw,old,recipe,cap):
  cfg=self.cfg;j=recipe.slot;prev=self.owner;day=self.b.dates[i];z=self.z
  ix=i+109;px=self.b.px;h=self.b.off+i;lt=px[h,:4]/px[h-cfg.h,:4]-1
  if self.omit>=0:lt[self.omit]=-np.inf
  med=z['r20'][ix];lead=int(np.argmax(lt))if max(lt)>0 else -1
  flat=max(old)<1.e-8;live=prev>=0 and old[prev]>1.e-8
  need=recipe.info['refund'];has=cap>need+1.e-10
  dt=datetime.date.fromisoformat
  boundary=i==0 or (i in self.b.slot if cfg.cycle=='month'else dt(day).isocalendar()[:2]!=dt(self.b.dates[i-1]).isocalendar()[:2] if cfg.cycle=='week'else cfg.cycle=='day')
  def better(ref):
   return lead>=0 and (ref<0 or lt[ref]<=0 or (med[lead]>0 and med[lead]>med[ref]))
  if cfg.entry=='original'and cfg.rule=='rank'and cfg.cycle=='month'and cfg.h==105 and self.omit<0:
   self.owner=j
  elif boundary:
   self.owner=prev if cfg.rule=='both' and live and not better(prev)else lead
  elif cfg.cycle=='held'and live and lt[prev]<=0:self.owner=lead
  if flat and has and cfg.entry!='original':
   if cfg.entry=='fresh' or better(self.owner):self.owner=lead
  k=self.owner
  if k!=j:raw,_=a.cap.request(k,cap,old,need)
  recipe.info['winner']=assets[k] if k>=0 else 'CASH'
  amt=old[k] if k>=0 else 0.;before=raw[k]if k>=0 else 0.;flag=int(self.signals[ix,k])if k>=0 else 0
  if flag==2:
   if amt<=1.e-8:raw[k]=.5*min(.025,before)
   elif cfg.guard=='reduce':raw[k]=min(before,max(.75*amt,amt-.025))
   else:raw[k]=min(before,amt)
  after=raw[k]if k>=0 else 0.
  assert -1.e-9<=after<=before+1.e-9 and sum(abs(raw)>1.e-10)<=1
  if self.omit>=0:assert k!=self.omit
  self.log.append(dict(i=i,date=day,base=assets[j]if j>=0 else 'CASH',asset=recipe.info['winner'],lead=assets[lead]if lead>=0 else 'CASH',old=assets[prev]if prev>=0 else 'CASH',flat=int(flat),positive=int(has),boundary=int(boundary),held=amt,mode=flag,before=before,after=after,blocked=before-after,released=0.))
  return raw
def path21(d,c,k,spec,case='normal',omit=-1,minute=False):
 stem=k if case=='normal'else k+'-'+case;key=c+'-'+stem
 if (d/(key+'.npz')).exists():return
 start=time.time()
 with contextlib.redirect_stdout(io.StringIO()):
  replay_checked()(d,c,k,Transition(spec,omit),case,minute)
 print('stored',key,round(time.time()-start,1),flush=True)
def design_stats(d,k):
 v={}
 for c in costs9:
  x=loadp(d,c,k);base=loadp(trial,c,'F')
  row=a.z.metric(x,0,split21)
  v[c]=dict(**row,thirdUSD=float((x['rows'][:split21,2]-base['rows'][:split21,2]).sum()*S))
 return v
def select21(d,cfg):
 score={k:design_stats(d,k)for k in cfg}
 best=max(cfg,key=lambda k:min(score[k][c]['calmar']for c in costs9))
 print(d.name,best,min(score[best][c]['calmar']for c in costs9),flush=True)
 done21(d,screen=score,winner=best)
def run21():
 plan21()
 for d,key,plans,prev,notes in [(d21,'21',models21,pr,'Independent break memory even when the third sleeve cannot open'),(d22,'22',models22,d21,'Use the non-sale 21A for clean comparison of entry timing'),(d23,'23',models23,d22,'Common fresh positive 105 entry. Change only the confirmation schedule while holding')]:
  if ready21(d):continue
  check21(prev)
  freeze21(d,key,plans,[prev,pr,trial,pa,p4],__file__,dict(design=notes,selection='Only through 2024-12-31; frozen parallel paths for later rolling selection.'))
  for k,cfg in plans.items():
   for c in costs9:path21(d,c,k,cfg)
  select21(d,plans)
if __name__=='__main__':run21()

