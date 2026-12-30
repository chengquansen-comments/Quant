"""Post-hoc isolation of only the re-entry-with-residual price category."""
from .z8_core_rights_replay_r2 import *
from . import z8_core_rights_replay_r2 as priorCE
c5=rootCE/'01b-reentry-only'
class Reentry(Trace):
 def category(self,i,j,buy,category,qty,kind):
  label=super().category(i,j,buy,category,qty,kind)
  return 'first' if label=='first' else category
def isolate():
 if checkedce(c5):return
 assert checkedce(c1)
 with patch.dict(priorCE.ceModels,{'CE05':('none',True)}),patch.object(priorCE,'Trace',Reentry):
  protoce(c5,'CE05',__file__,[c0,c1],dict(posthoc='Apply only re-entry-with-residual to first. Preserve all other V18/345 drift versus raise and execution logic. Candidate column is full counterfactual labelling; CE05 executes only changes to first.',parent=digest(Path(priorCE.__file__))))
  for c in cost26:
   for s in casesCE:
    taskce(c5,c,'CE05',s)
    x=loadp(c5,c,'CE05-'+s);y=pathce(c,'CE00',s)
    if s=='normal':np.testing.assert_array_equal(x['nav'],y['nav'])
  donece(c5)
if __name__=='__main__':isolate()

