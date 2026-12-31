"""Apply the same inherited nominal-cap validation to the no-sale arm."""
from .z8_bzw20_check_r1 import *
priorPa=pa;pa=root17/'05a-add-only-r2'
class Pause19(Confirm):
 # 19A never releases passive reserve. Only use the inherited guard for that case.
 def protect(self,st,mode,held,goal):
  return min(goal,held)if mode==2 else goal
def run_check():
 if ready17(pa):return
 valid17(p5)
 for d in [priorPa]:
  f=d/'failed_run.json'
  if not f.exists():write_frozen(f,dict(cause='19A inherited an unconditional 1x check from split-lot helper even during delayed scenario. This arm never releases any cash. Use parent (no release) with the same pause behavior; enforce the actual 1.5x scenario cap and obligations after settlement. Validate against original 19A normal path.'))
 seal17(pa,'20-action-r2',{'20A':'精简只暂停新增','19A':'原版只暂停新增'},[p4,p3,check,p5],__file__,plan=read_json(priorPa/'protocol.json')['parameters'],revision='Use inherited no-release guard for 19A. Single may use 1.5x actual occupied principal only within original obligations. Original upstream checks unchanged.')
 fn=replay_checked()
 for c in costs9:
  for f in priorPa.glob(c+'-20A*'):
   if not (pa/f.name).exists():atomic_write(pa/f.name,f.read_bytes())
  for case in ('normal','single'):
   fn(pa,c,'20A',PauseLean('20G'),scene=case)
   fn(pa,c,'19A',Pause19('E5','18S'),scene=case)
  old=loadp(p3,c,'19A');new=loadp(pa,c,'19A')
  for col in ('nav','cal','rows','book','goal','core','third','prior'):np.testing.assert_array_equal(old[col],new[col])
 finish17(pa,diagnostic=True)
if __name__=='__main__':run_check()

