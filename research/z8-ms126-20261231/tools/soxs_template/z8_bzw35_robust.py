"""BZW35. Risk adaptation by structural clocks and minimax of execution regret."""
from .z8_bzw31_ticket import *
def worst_design(c,k):
 def diff(case):
  v=archive35(c,k,case)['nav'];u=archive35(c,'F',case)['nav'];return np.diff(np.log(v[:split21+1]/u[:split21+1]))
 period=a.eng.days[split21]/365.25;normal=diff('normal')
 v0=sum(normal)/period;v1=sum(diff('single'))/period;v2=sum(diff('half3'))/period
 best=max([0.]+[sum(normal[i:i+63]) for i in range(0,len(normal),63)])
 v3=v0-best/period
 v4=sum(dx for i,dx in enumerate(normal)if a.dates[i][:7]!='2024-09')/period
 return dict(normal=v0,delay=v1,half=v2,noBest=v3,noSep=v4,worst=min(v0,v1,v2,v3,v4),penalty=max(0.,v0-min(v1,v2)))
def robust35():
 if sealed35(e35):return
 assert sealed35(e34)
 lock35(e35,'35',v35,[manifest,e31,e32,e33,e34,d30,trial,check],__file__,dict(aim='Causal clocks share market inputs but never inspect real position to nominate a winner. 35C plurality of 32/33A/33B including cash, tie to 32. 35R scales positive additions by fraction agreeing, retains core recalls. 35S requires last two 30V ballots agree for fresh qualification. Each separately trades and pays both costs.',objective='Minimum annualized relative log growth across both costs and 5 pre-2025 conditions, less the larger shortfall of delay or half versus normal across costs. No refitting on observed holdout. Zero fallback F. Stress best new policy even if it loses.'))
 for k,cfg in v35.items():
  for c in cost26:
   for case in scenarios:execute35(e35,c,k,cfg,case)
 t=[];scores={}
 for k in ['30V',*variants35]:
  r=[dict(key=k,cost=c,**worst_design(c,k))for c in cost26];t.extend(r)
  scores[k]=min(row['worst']for row in r)-max(row['penalty']for row in r)
 top=max(v35,key=lambda k:scores[k])
 close35(e35,{'training':t},scores=scores,probe=top,selection=top if scores[top]>0 else 'F')
 print('Locked robustness',scores,top,flush=True)
class NoOil(Entitle):
 def decide(self,i,raw,old,recipe,cap):
  t=i+self.b.off;p=self.b.px
  def elect(u):
   s=p[u,:4]/p[u-np.array([84,105,126]),:4]-1.;s[:,3]=-np.inf
   ranks=np.array([leader26(x)for x in s])
   score=np.array([sum(ranks==j)for j in range(4)],float);m=int(ranks[1])
   if m>=0:score[m]+=.0001
   chosen=leader26(score)if sum(ranks<0)<2 else -1
   return chosen,(s>0).sum(0)>=2
  if self.past is None:self.past=elect(t-1)[0]
  k,v=elect(t)
  result=self.intent(i,raw,old,recipe,cap,recipe.info['refund'],k,v,p[t,:4]/p[t-1,:4])
  assert result[3]==0
  return result
def more35():
 if sealed35(hold35):return
 assert sealed35(e35)
 k=read_json(e35/'results.json')['results']['probe']
 focus=['31','32',k]
 arms={u+str(h):replace(variants35[u],center=h)for u in focus for h in [84,126]}
 lock35(hold35,'35-pressure',arms,[e35,check,trial,baseE],__file__,dict(tests=focus,detail='Same priced and cleared mandate, neighboring center alternatives 84,126. Minute pressure and old-position stress. No-oil removes from all three votes. Original external capital and reserve checks retained. No new ranking.'))
 for c in cost26:
  for u in focus:
   for h in [84,126]:execute35(hold35,c,u+str(h),arms[u+str(h)],'normal')
   key=c+'-'+u+'-noOil'
   if not (hold35/(key+'.npz')).exists():
    with contextlib.redirect_stdout(io.StringIO()):replay_checked()(hold35,c,u+'-noOil',NoOil(variants35[u]))
    print('stored',key,flush=True)
   execute35(hold35,c,u,variants35[u],'stuck')
   execute35(hold35,c,u,variants35[u],'normal',minute=True)
   x=loadp(hold35,c,u);orig=archive35(c,u)
   for col in ('nav','cal','rows','turn','book','prior','core','goal','third'):
    np.testing.assert_array_equal(x[col],orig[col])
 close35(hold35,tests=focus)
if __name__=='__main__':robust35();more35()

