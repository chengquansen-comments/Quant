"""BZW19: actual seed cohort versus later inventory and the cash left behind."""
from .z8_bzw18_confirm import *
arms19={'19P':'按比例跟踪未售首批，只减后续库存','19H':'保留首批和后续仓一半的触发前库存','19A':'风险期间仅暂停新增','19R':'19P 加下一决策归还被动现金'}
class Split(Confirm):
 def __init__(self,rule,route,kind,life=5,gate=True):
  super().__init__(rule,route,life,gate);self.kind=kind
 def start(self,b):super().start(b);self.refund=0.
 def protect(self,st,mode,held,goal):
  if mode!=2:
   st.protected=None;return goal
  if self.kind=='19A':return min(goal,held)
  # The pilot lot is only what remains after real partial sales. Never add it to the existing book.
  seed=min(held,st.head)
  if getattr(st,'protected',None)is None:st.protected=(held-seed)/2 if self.kind=='19H'else 0.
  extra=max(0.,held-seed-st.protected)
  return min(goal,held-min(extra*.25,.025))
 def adjust(self,i,prior,deploy,eq,cap,reserve,passive):
  # Only unclaimed passive reserve that was already known at the previous close.
  # Do not credit a pending sale. Absolute floor and current requests remain locked.
  release=0.
  if self.kind=='19R':
   release=min(self.refund,max(0.,passive-.025))
   self.refund=min(self.rel,max(0.,passive-release-.025))
  self.log[-1]['released']=release
  assert reserve+passive-release+1.e-9>=max(prior,deploy/eq)
  return passive-release
def third19():
 if ready17(p3):return
 valid17(p2);tag=read17(p2);route=tag['winner'];rule=tag['rule']
 seal17(p3,'19',arms19,[p2,trial,lots13],__file__,timing=route,trigger=rule,notes='Same authorization clock. P: at most 25% of currently held later inventory and 2.5 points; H additionally protects half of pretrigger later holdings. A isolates withholding a new request. R changes only passive capital vs P. Leave at least .025 passive where available. Never release booked exposure, previous inventory or a receivable. Compare changes in core and third PnL, not just total CAGR. Mechanism eliminated if annual and Calmar fail.')
 for k in arms19:
  for c in costs9:play17(p3,c,k,Split(rule,route,k))
 scores={k:dual17(p3,k) for k in arms19}
 finish17(p3,winner=max(scores,key=scores.get),route=route,rule=rule,lower=scores,reference=dual17(trial,'F'))
if __name__=='__main__':third19()

