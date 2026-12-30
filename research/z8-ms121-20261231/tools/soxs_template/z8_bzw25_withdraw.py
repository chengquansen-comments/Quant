"""BZW25. Post-selection event withdrawal, not another optimization."""
from .z8_bzw25_audit import *
leave25=root21/'05c-withdrawal'
class Leave(Transition):
 def decide(self,i,raw,old,recipe,cap):
  if self.b.dates[i]=='2024-09-03':
   assert recipe.slot==0 and self.owner==2 and old[2]>0 and not old[0]
   self.owner=recipe.slot
  return super().decide(i,raw,old,recipe,cap)
def withdrawal25():
 if ready21(leave25):return
 check21(d24)
 freeze21(leave25,'25-withdraw',{'25X':models22['22H']},[d22,d24,trial],__file__,dict(test='Post hoc removal of the largest design-year SLV hold. At 2024-09-03 use original monthly LLY winner once and re-run the rest of the entire portfolio with the same 22H settings. No parameter changes or selection.'))
 rec=[]
 for c in costs9:
  if not (leave25/(c+'-25X.npz')).exists():replay_checked()(leave25,c,'25X',Leave(models22['22H']))
  old=loadp(d22,c,'22H');ref=loadp(trial,c,'F');new=loadp(leave25,c,'25X')
  d=a.dates.index('2024-09-03');np.testing.assert_array_equal(old['nav'][:d+1],new['nav'][:d+1])
  for tag,x in [('22H',old),('25X',new),('F',ref)]:
   for ph,(l,h) in dict(full=(0,1409),design=(0,split21),late=(split21,1409)).items():
    rec.append(dict(cost=c,key=tag,scope=ph,**point(x,l,h,ref),thirdDelta=S*(x['rows'][l:h,2]-ref['rows'][l:h,2]).sum()))
 done21(leave25,dict(event=rec),posthoc=True)
if __name__=='__main__':withdrawal25()

