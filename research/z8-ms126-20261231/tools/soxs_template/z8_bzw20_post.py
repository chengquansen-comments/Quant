"""BZW20 paired sanity check. Does removing sales retain the third sleeve's own contribution?"""
from .z8_bzw20_lean import *
pa=root17/'05a-add-only'
class PauseLean(Lean):
 def protect(self,st,mode,held,goal):
  return min(held,goal) if mode==2 else goal
def paired():
 if ready17(pa):return
 valid17(p4)
 pick=read17(p4)['probe']
 seal17(pa,'20-action',{'20A':'精简触发下只暂停新增','19A-lag':'分腿轮只停新增的延迟检验'},[p4,p3,check],__file__,purpose='Post-hoc ablation in the fourth round. Compare the stripped warning with and without active sales. Does not change prior selection, no retries on failure.',probe=pick)
 for c in costs9:
  play17(pa,c,'20A',PauseLean(pick))
  play17(pa,c,'20A',PauseLean(pick),scene='single')
  play17(pa,c,'19A',Split('E5','18S','19A'),scene='single')
 finish17(pa,trigger=pick,diagnostic=True)
if __name__=='__main__':paired()

