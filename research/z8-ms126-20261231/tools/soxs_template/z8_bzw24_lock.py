"""BZW24 and locked BZW25 challenge replay. No late-window model reselection."""
from .z8_bzw21_opt import *
def simple24():
 pick=meta21(d23)['winner']
 v=models23[pick]
 stripped=replace(v,guard='none')
 # Three nested removals, plus the strongest round two without the risk monitor.
 arms={'24B':stripped,'24T':replace(stripped,entry='original'),'24U':replace(stripped,entry='original',rule='rank'),'24F':replace(models22[meta21(d22)['winner']],guard='none')}
 return pick,arms
def paths24():
 _,arms=simple24()
 return {**parents21,**dict.fromkeys(models21,d21),**dict.fromkeys(models22,d22),**dict.fromkeys(models23,d23),**dict.fromkeys(arms,d24)}
def fourth():
 for d in [pr,d21,d22,d23]:check21(d)
 if ready21(d24):return
 pick,plans=simple24();refs=paths24()
 freeze21(d24,'24',plans,[pr,d21,d22,d23,trial],__file__,dict(anchor=pick,relative='Ablate monitor, capital arrival clock, short relative confirmation, plus no-monitor control on best round two. Identical monthly rank-only path reuses F. Eligible set for final lock comprises 24U/24T/24F/24B and round-3 leader. Cheapest qualifying in that order; if F is equivalent or selected, test original reference and designated probe. Fifth round runs all gates irrespective of design result.'))
 aliases={}
 for k,rule in plans.items():
  if rule==Spec(guard='none'):
   aliases[k]='F'
   for c in costs9:
    for f in [(trial/(c+'-F.npz')),(trial/(c+'-F-intent.csv'))]:
     dest=d24/f.name.replace('-F','-'+k)
     if not dest.exists():atomic_write(dest,f.read_bytes())
   continue
  for c in costs9:path21(d24,c,k,rule)
 order=['24U','24T','24F','24B',pick]
 screen={k:design_stats(refs[k],k)for k in order}
 def lower(k):return min(screen[k][c]['calmar']for c in costs9)
 def ok(k):return lower(k)>=.995*lower(pick)and all(screen[k][c]['cagr']>=screen[pick][c]['cagr']-.005 and screen[k][c]['dd']<=screen[pick][c]['dd']+.001 for c in costs9)
 keep=next(k for k in order if ok(k))
 probe=pick if keep in aliases else keep
 models={**plans,**models23}
 done21(d24,screen=screen,aliases=aliases,selection=keep,winner=probe,anchor=pick,locked=asdict(models[probe]),qualified={k:bool(ok(k))for k in order},lockAt=a.dates[split21])
 print('locked',keep,probe,flush=True)
class Basket(Transition):
 def decide(self,i,raw,old,recipe,cap):
  # At 105 in the complete four-asset basket the positive set never empties.
  # Short-window and leave-one-out controls may have empty sets.
  h=self.b.off+i;v=self.b.px[h,:4]/self.b.px[h-self.cfg.h,:4]-1.
  if self.omit>=0:v[self.omit]=-np.inf
  week=datetime.date.fromisoformat
  due=(i==0 or (i in self.b.slot if self.cfg.cycle=='month'else week(self.b.dates[i]).isocalendar()[:2]!=week(self.b.dates[i-1]).isocalendar()[:2] if self.cfg.cycle=='week'else self.cfg.cycle=='day'))
  entry=max(old)<1.e-8 and cap>recipe.info['refund']+1.e-10 and self.cfg.entry!='original'
  if v.max()<=0 and (due or entry):
   self.owner=-1
  return super().decide(i,raw,old,recipe,cap)
def alternative(c,k,cfg,scene='normal',omit=-1,minute=False):
 stem=k if scene=='normal'else k+'-'+scene
 if (d25/(c+'-'+stem+'.npz')).exists():return
 with contextlib.redirect_stdout(io.StringIO()):
  replay_checked()(d25,c,k,Basket(cfg,omit),scene,minute)
 print('verified path',c,stem,flush=True)
def stress25():
 check21(d24)
 if ready21(d25):return
 locked=meta21(d24);lead=locked['winner'];cfg=Spec(**locked['locked']);ref=Spec(guard='none')
 plans={lead:cfg,'25low':replace(cfg,h=84),'25high':replace(cfg,h=126)}
 freeze21(d25,'25-check',plans,[d24,trial,check,p5,pa],__file__,dict(candidate=lead,locked=digest(d24/'results.json'),alternative='Normal path replay only to verify nominal and compute intraday stress. Match single/half3/stuck 1300 to F. 84 and 126 relative periods. Exclude one asset at a time for both base and candidate, originally F-noOil is reused. Recover early proxy inventory unchanged in all late tests. No holdings if all eligible returns are nonpositive on date of review.',basketIds={'Z8.BZW25-'+a+'@0.1.0':'omit '+a for a in assets}))
 for c in costs9:
  alternative(c,lead,cfg,minute=True)
  x=loadp(d25,c,lead);b=loadp(paths24()[lead],c,lead)
  for key in ('nav','rows','turn','cal','book','third','goal','core','prior'):np.testing.assert_array_equal(x[key],b[key])
  for k in ['25low','25high']:alternative(c,k,plans[k])
  for case in ('single','half3','stuck'):alternative(c,lead,cfg,scene=case)
  for j,sym in enumerate(assets):
   if j!=3:alternative(c,'base-no'+sym,ref,omit=j)
   alternative(c,lead+'-no'+sym,cfg,omit=j)
 done21(d25,lead=lead)
if __name__=='__main__':fourth();stress25()

