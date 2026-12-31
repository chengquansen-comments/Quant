"""BZW36–40 Lab. Income on unused third-sleeve capacity, BZW31 selection unchanged."""
from .z8_bzw35_audit_r1 import *
from .z8_bzw35_qa import qaDir
import hashlib, zipfile
r36=R/'z8-bzw36-40_20261231'
plan36=r36/'00-plan';o36=r36/'01-room';o37=r36/'02-budget';o38=r36/'03-recovery';o39=r36/'04-lean';o40=r36/'05-robust';drill40=r36/'06-stress';audit40=r36/'07-evidence'
@dataclass(frozen=True)
class Rule36:
    sizing:str
    persistence:str='now'
    sweep:bool=False
    ceiling:float=.75
    span:int=5
v36={'36C':Rule36('cash'),'36H':Rule36('half'),'36F':Rule36('full')}
v37={'37V':Rule36('vote'),'37D':Rule36('down'),'37B':Rule36('both')}
v38={'38W':Rule36('both','week'),'38M':Rule36('both','memory'),'38R':Rule36('both','memory',True)}
v39={'39T':Rule36('trend','now',True),'39V':Rule36('vote','now',True),'39S':Rule36('full','now',True)}
v40={'40E':Rule36('ensemble','memory',True),'40R':Rule36('tail','memory',True),'40P':Rule36('stagger','memory',True)}
all36={**v36,**v37,**v38,**v39,**v40}
paths36={k:d for group,d in [(v36,o36),(v37,o37),(v38,o38),(v39,o39),(v40,o40)]for k in group}
def cat36(d):return r36.parent.parent/'backtest_catalog'/r36.name/d.name/'backtest_record.json'
def freeze36(d,tag,models,pins,src,notes):
 d.mkdir(parents=True,exist_ok=True)
 freeze(d,dict(strategy_id='Z8.BZW'+tag,strategy_version='0.1.0',variants={'Z8.BZW'+k+'@0.1.0':asdict(r)for k,r in models.items()},baseline='Z8.BZW31@0.1.0',controls=[CTRL,'Z8.BZR03-F@0.1.0','Z8.JLR96@0.1.0'],capital=S,windows=dict(common=['2021-05-03','2026-12-10',1409],proxy=109,original=1300,designEnd=a.dates[split21],late=[a.dates[split21+1],a.dates[-1],487],preHype=1091,postHype=318,contract=175),costs=dict(main=.001,stress=.003),data_visibility=dict(inputs={str(p.relative_to(R)):verify(p)for p in pins},code={Path(f).name:digest(Path(f))for f in (__file__,src,engine9.__file__,Path(__file__).with_name('z8_bzw31_ticket.py'),Path(__file__).with_name('z8_bzw17_peak.py'),Path(__file__).with_name('z8_jx43_guard.py'))}),parameters=notes,execution='Closed daily shared signal only, next NY open. Fixed account size and compounding. Original BZW31 core, return, custody, price and exchange clocks. BNO signal; actual BZ modeled trades and funding after listing, no new intraday decisions. No credit for unfilled exits; existing risk screens remain. Original prefix unchanged.',scoring='Dual common min Calmar vs 31, including no added DD and non-decreasing return screens. Goal +20pp CAGR or -5pp calendar DD. Distinguish third, core and cash. Fifth round constructs independent defenses, objective fixed before comparison. No live changes.'))
def finish36(d,tab=None,**z):
 if tab:
  for name,rows in tab.items():
   if rows:write(d,name,rows)
 finish(d,dict(orders=False,live=False,forward=0,**z))
 q=cat36(d);q.parent.mkdir(parents=True,exist_ok=True)
 write_frozen(q,dict(strategy_id=read_json(d/'protocol.json')['strategy_id'],artifacts_sha256={'protocol.json':digest(d/'protocol.json'),'results.json':verify(d)}))
def ok36(d):
 if not (d/'results.json').exists():return False
 assert read_json(cat36(d))['artifacts_sha256']=={'protocol.json':digest(d/'protocol.json'),'results.json':verify(d)}
 for f,h in read_json(d/'protocol.json')['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==h
 return True
def plan():
 if ok36(plan36):return
 for d in (manifest,e31,evidence,qaDir):assert sealed35(d)
 freeze36(plan36,'36-40',all36,[manifest,e31,evidence,trial,check,p0,rank],__file__,dict(
 support='31 main has 150 sessions at 50% budget; 105 decisions in 13 months with room above .50 and target at least .49. Observation of previously seen history only. Focus 2021-09 DD falls in shared proxy interval. Show original 1300 separately.',
 thesis='An eligible sleeve may borrow unoccupied residual capacity in persistent low core demand. Preserve cash priority, give back on current core demand, no loosening of pressure or margin. Additions concentrated in a single trend or consuming capital before a reversal invalidate the gain.',
 r36='36F raises research ceiling from .50 to up to .75 only within the previously available unlevered headroom, keeping previous .025/.05 ramp. 36C runs that larger reserve with actual third request capped at .50. 36H unlocks half of the excess only. No new leverage or changes to core signals.',
 r37='Use previous eligible ticket and current ballot sign quorum. V = fraction of 84,105,126 for which it leads; D = inverse expansion of its own 20d downside RMS relative to 252d, capped at one. B = minimum. No decisions based on realized fills.',
 r38='W requires minimum full room over current and 4 preceding decisions. M admits at most trailing median including today. R also returns unused passive extension before core approval, never deducting old stock, orders or next grant.',
 r39='Remove lookback and individual tests. T = positive 20d trend only, V = vote only, S = no feature. All sweep unused extra reservation. Baseline 31 remains simplest. Simplify by lower dual Calmar if within 0.5% relative of best 36-38, CAGR at most .5 points lower and DD at most .1pp worse under each design cost. Simplicity S,T,V, with baseline first.',
 r40='Precommitted shrinkage. E: median of vote, downside coverage and positive trend. R: also require worst relative tail-loss and negative opening-gap coverage. P: stagger extra budget using trailing five independent evidence readings, take minimum of current risk and their average. Each retains room persistence and only reserves what is needed beyond .50. Robust selector considers both costs, half, lag, deletion of best block and top three, adverse drawdown, heldout years excluded. Choose best new probe or zero-gain 31. Test locked probe on adverse scenarios, neighboring cap, ex oil, actual pulse removal, stability gates. No promotion in absence of independent evidence.',
 audit='All design scores end Dec 31 2024. Compare 2025–26 as previously seen historical late window, not prospective. 126/252 head tail, 63-day contributions, event and year removal, opening asset ablation, matched gross, fixed-reserve cash, PBO 6 and 8, DSR, walk-forward 504+1+126, 1.3 stress, buyer first and pending. Lower-tier changes cannot relax existing obligations.'))
 finish36(plan36,through=a.dates[-1])
def ref36(c,k,sc='normal'):
 if k in ('31','E','F','30V','JLR96'):return archive35(c,k,sc)
 return loadp(paths36[k],c,stem(k,sc))
class Flexible(Entitle):
 def __init__(self,rule,omit=False,off=None):
  super().__init__(v31['31']);self.rule=rule;self.omit=omit;self.off=off;self.risk=self_risk(20)
 def start(self,b):
  super().start(b);self.room=[];self.support=[];self.track=[]
 def room_limit(self,i,room,original):
  assert abs(original-.5)<1.e-9 and i==len(self.room)
  z=self.rule;px=self.b.px;t=self.b.off+i;baseline=px[t,:4]
  vals=np.log(baseline/px[t-np.array([84,105,126]),:4])
  if self.omit:vals[:,3]=-np.inf
  votes=[leader26(x)for x in vals];wins=np.array([votes.count(j)for j in range(4)])
  lead=leader26(wins+np.where(wins>0,1.e-5*(np.arange(4)==votes[1]),0.))
  if votes.count(-1)>=2:lead=-1
  valid=(vals>0).sum(0)>=2
  j=self.owner if self.owner>=0 and valid[self.owner]else lead
  self.choice=(lead,valid);e=0.;vote=down=trend=tail=0.
  if j>=0:
   v=np.minimum(0.,np.diff(np.log(px[t-252:t+1,j])))
   vote=wins[j]/3.;down=min(1.,np.sqrt(np.mean(v*v)/max(1.e-12,np.mean(v[-20:]**2))))
   trend=float(baseline[j]>px[t-20,j]);tail=min(self.risk[i,j,7:])
   e=min(float(np.median([vote,down,trend])),tail)
  self.room.append(room);self.support.append(e)
  x=self.room[-z.span:];stable=room
  if z.persistence!='now':
   stable=min(x)if z.persistence=='week'else min(room,float(np.median(x)))
   if len(x)<z.span:stable=0.
  factor={'cash':1.,'full':1.,'half':.5,'vote':vote,'down':down,'both':min(vote,down),'trend':trend,
         'ensemble':float(np.median([vote,down,trend])),'tail':e,'stagger':min(e,float(np.mean(self.support[-z.span:])))}[z.sizing]
  if self.off and self.off[0]<=i<self.off[1]:factor=0.
  maxextra=max(0.,min(z.ceiling,stable)-original)
  cap=original+factor*maxextra
  assert cap<=z.ceiling+1.e-9 and (room<.5 or cap<=room+1.e-9)
  self.track.append(dict(date=self.b.dates[i],room=room,stable=stable,factor=factor,eligible=j,vote=vote,trend=trend,down=down,tail=tail,limit=cap))
  return cap
 def decide(self,i,raw,old,recipe,cap):
  # Same 31 ticket. Extra headroom alone can never revive an expired authorization.
  lead,valid=self.choice;due=recipe.info['refund'];t=self.b.off+i;p=self.b.px
  seat=min(.5,cap)
  if self.past is None:self.past=ballot(p,t-1,105)[0]
  owner=fresh_ticket(self.owner,lead,valid,seat,due,'ticket')
  voteCap=seat if owner<0 or self.rule.sizing=='cash'else cap
  out=self.intent(i,raw,old,recipe,voteCap,due,lead,valid,p[t,:4]/p[t-1,:4])
  assert owner==self.owner
  self.track[-1].update(actualCap=cap,order=sum(out),asset=asset26(owner))
  return out
 def adjust(self,i,prior,deploy,eq,cap,reserve,passive):
  # reserve includes existing stock and the approved deployment. Never borrow sale proceeds.
  returned=min(passive,max(0.,reserve+passive-.5)) if self.rule.sweep else 0.
  after=reserve+passive-returned
  assert after>=prior-1.e-9 and after>=min(cap,deploy/eq)-1.e-9
  self.track[-1].update(reserve=after,passive=passive,returned=returned,prior=prior,deployed=deploy/eq)
  return passive-returned
def play36(d,c,k,s,sc='normal',omit=False,off=None,minute=False):
 key=c+'-'+stem(k,sc)
 if (d/(key+'.npz')).exists():return
 # Original live_room is never increased. Only the 50% policy clamp changes.
 prior=engine9.hooked;pol=Flexible(s,omit,off)
 def hook(fn,orig,b):
  src=prior(fn,orig,b)
  if '        raw=bz.order(i,raw,old,recipe,cap)'in src:
   needle='        cap=min(B*ceiling[i],ceiling_room)'
   assert src.count(needle)==1
   src=src.replace(needle,'        B=bz.policy.room_limit(i,ceiling_room,B*ceiling[i])\n        cap=min(B,ceiling_room)')
  return src
 with patch.object(engine9,'hooked',hook),contextlib.redirect_stdout(io.StringIO()):
  replay_checked()(d,c,k,pol,sc,minute)
  assert len(pol.track)==1300
 write(d,key+'-capacity',pol.track)
 print('stored',key,flush=True)
def design36(d,plans):
 tab={}
 for k in plans:
  tab[k]={}
  for c in cost26:
   x=loadp(d,c,k);b=archive35(c,'31')
   row=a.z.metric(x,0,split21)
   tab[k][c]=dict(**row,thirdChange=S*float(sum(x['rows'][:split21,2]-b['rows'][:split21,2])))
 top=max(plans,key=lambda k:min(tab[k][c]['calmar']for c in cost26))
 print(d.name,top,tab[top],flush=True)
 return top,tab
def optimize():
 plan()
 for d,k,plans,previous in [(o36,'36',v36,plan36),(o37,'37',v37,o36),(o38,'38',v38,o37)]:
  if ok36(d):continue
  assert ok36(previous)
  freeze36(d,k,plans,[previous,plan36,e31],__file__,dict(frozen='predeclared in 00-plan. Same joint daily MS109b; modified research clamp on residual capacity only.',scope='Declared comparisons, not an optimization grid.'))
  for tag,spec in plans.items():
   for c in cost26:play36(d,c,tag,spec)
  best,t=design36(d,plans);finish36(d,winner=best,screen=t)
if __name__=='__main__':optimize()

