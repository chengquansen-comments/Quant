"""BZR05. Counterfactuals of the winning BZR04 mechanism. Fixed prior to validation."""
from .z8_bzr04_loop import *
def leader():return read_json(opt/'results.json')['results']['focus']
class Test(Policy):
 def __init__(self,k,w=21,drop=None):super().__init__(k,w,drop)
 def start(self,b):
  super().start(b);self.wins=0
 def decide(self,i,raw,old,recipe,cap):
  b=self.b;px=b.px[:b.off+i+1,:4];k=self.k;w=self.w;d=b.dates[i]
  if self.drop is not None and i in b.slot:
   p=px[-1]/px[-106]-1;p[self.drop]=-np.inf
   self.winner=int(p.argmax()) if p.max()>0 else -1
  if self.drop is not None:
   recipe.slot=self.winner
   if k in ('X','K','B'):
    z=px[-1]/px[-22]-1;y=np.log(px[-1]/px[-106]);y[self.drop]=-np.inf
    scores=y.copy()
    if k=='B':scores=y/np.sqrt(105)+np.log1p(z)/np.sqrt(21)
    if k in ('X','B'):scores[(z<=0)|(y<=0)]=-np.inf
    if k=='K':scores/=np.sqrt(np.mean(np.minimum(0,np.diff(np.log(px[-106:]),axis=0))**2,axis=0)).clip(1.e-6)
    if i in b.slot:self.winner=int(scores.argmax()) if scores.max()>0 else -1
    recipe.slot=self.winner
   recipe.info['winner']=assets[recipe.slot]if recipe.slot>=0 else 'CASH'
   raw,_=a.cap.request(recipe.slot,cap,old,recipe.info['refund'])
   if k in ('F','B','X','K'):return raw
  j=recipe.slot
  if k=='L' and w!=21:
   if j>=0 and old[j]<1.e-8 and (datetime.date.fromisoformat(d)+datetime.timedelta(days=w)).isoformat()[:7]!=d[:7]:raw[j]=0.
   return raw
  if k=='K'and w!=21:
   if i in b.slot:
    v=np.diff(np.log(px[-w-1:]),axis=0);s=v.sum(0)/np.mean(np.minimum(0,v)**2,axis=0).clip(1.e-12)**.5
    self.winner=int(s.argmax()) if max(s)>0 else -1
   j=self.winner;recipe.info['winner']=assets[j]if j>=0 else 'CASH'
   return a.cap.request(j,cap,old,recipe.info['refund'])[0]
  if k=='Q'and w!=21 and j>=0:
   r=px[-1]/px[-1-w];lost=r[j]<max(r)
   if not lost or i in b.slot:self.lock=None
   if lost and old[j]<1.e-8 and raw[j]>0:self.lock=j
   if self.lock==j:raw[j]=min(raw[j],max(old[j],.0125))
   return raw
  return super().decide(i,raw,old,recipe,cap)
def intrarun(c,k,pol):
 traces=[];orig=a.tape.flowdetail
 def collect(y):
  v=orig(y);traces.append(a.intra.capture(y));return v
 with patch.object(a.tape,'flowdetail',collect):o=run(c,k,'BNO','fund',pol)
 combo,x,t,layer=o
 old=loadp(trial if k=='F'else opt,c,k)
 np.testing.assert_allclose(combo['nav'],old['nav'],rtol=1.e-12)
 assert len(traces)==1
 mm=a.intra.finish(c,x,traces[0])
 np.testing.assert_allclose(a.guard.pressures(x['core'],x['decision'][:,22],1.3,.45,.15),mm['end_stress'],atol=1.e-8)
 assert max(mm['submit_error'])<1.e-5 and max(mm['close_error'])<1.e-5
 store(check/(c+'-minute-'+k+'.npz'),**mm)
def stage2():
 v=verify(opt);k=leader()
 pair=(5,9)if k=='L'else(84,126)if k in ('Q','K')else(15,30)
 tests=dict(low=str(pair[0]),high=str(pair[1]),single='original one decision lag',half3='half third',stuck='original stuck',noOil='exclude oil before rotation',minutes='minute 1.3 pressure and buys first',same='match each sleeve gross ex post using net returns, residual in cash',total='BZ daily total signal')
 freeze_run(check,'BZR05',tests,dict(parent=v,candidate=k,variants='F & chosen on common scenarios, original 1300 returns for disruptions; normal prefix held fixed, not scored in stressed scenes. EX removes BNO from monthly ranking.',order='independent validity gates. Do not trade or select new parameters.'),[__file__,Path(__file__).with_name('z8_bzr04_loop.py')])
 print('focus',k,flush=True)
 for tag,w in zip(('low','high'),pair):
  for c in COST:runner(check,c,tag,Test(k,w))
 for sc in ('single','half3','stuck','noOil','total'):
  for c in COST:
   for v in ['F',k]:
    if sc=='total'and v=='F':continue
    pol=None if v=='F'and sc!='noOil'else Test(v,drop=3 if sc=='noOil'else None)
    runner(check,c,v+'-'+sc,pol,scene=sc if sc in ('single','stuck','half3')else 'normal',signal='BZtotal'if sc=='total'else 'BNO')
 for c in COST:
  for v in ['F',k]:
   if not (check/(c+'-minute-'+v+'.npz')).exists():intrarun(c,v,None if v=='F'else Test(v))
 seal(check,focus=k)
if __name__=='__main__':stage2()

