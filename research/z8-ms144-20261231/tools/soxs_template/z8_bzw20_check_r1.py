"""Correct only the post-run QA check for inherited MS109b delayed nominal vs capital."""
from .z8_bzw20_post import *
import sys
bad=[p5,pa];p5=root17/'05-check-r1';pa=root17/'05a-add-only-r1'
def capital(x,scene):
 cash=x['book'][:,4]/S
 goal=x['third'];old=x['prior'];owed=x['decision'][:,22]
 mult=1.5 if scene=='single'else 1.
 assert np.all(cash+1.e-9>=old)
 assert np.all(cash*mult+1.e-9>=goal)
 assert np.all(owed+1.e-9>=np.maximum(goal,old))
def replay_checked():
 old=" assert min(x['book'][:,4]/S-x['third'])>-1.e-8";s=inspect.getsource(play17)
 assert s.count(old)==1
 g=dict(globals());exec(compile(s.replace(old," capital(x,scene)"),'<corrected post-run check>','exec'),g)
 return g['play17']
def verified_stress():
 valid17(p4);pick=read17(p4)['winner'];assert pick=='20G'
 for directory in bad:
  record=directory/'failed_run.json'
  if not record.exists():write_frozen(record,dict(reason='Post-run QA misapplied 1x capital to original single lag 1.5x. No changes to strategy thresholds, guard, or fills. Recomputed separately.',failed='single',source=digest(directory/'protocol.json')))
 fn=replay_checked()
 if not ready17(p5):
  seal17(p5,'20-check-r1',{'20G':'精简入选路径','18S':'时序对照','20G3':'3日有效期','20G7':'7日有效期'},[trial,check,p4],__file__,plan=read_json(bad[0]/'protocol.json')['parameters'],designFile=digest(Path(__file__).with_name('z8_bzw20_lean.py')),revision='Only post-run QA corrected. Verify coverage of prior, cap * inherited nominal multiplier and the full obligation, plus original approval guard. Reconcile minute data to reference.')
  for c in costs9:
   for scene in ['single','half3','stuck']:capital(loadp(check,c,'F-'+scene),scene)
   for k in ['18S',pick]:fn(p5,c,k,get17(k),'single')
   for sc in ('half3','stuck'):fn(p5,c,pick,get17(pick),sc)
   for n in [3,7]:fn(p5,c,pick+str(n),get17(pick,n))
   fn(p5,c,pick,get17(pick),minute=True)
   x=loadp(p5,c,pick);b=loadp(p4,c,pick)
   for name in ('nav','cal','rows','book','turn','core','third','prior','goal'):np.testing.assert_array_equal(x[name],b[name])
  finish17(p5,lead=pick,delayed=['18S',pick])
 if not ready17(pa):
  seal17(pa,'20-action-r1',{'20A':'只暂停新增','19A-lag':'原只停新增延迟测试'},[p4,p3,check],__file__,plan=read_json(bad[1]/'protocol.json')['parameters'],designFile=digest(Path(__file__).with_name('z8_bzw20_post.py')),posthoc=True)
  for c in costs9:
   if c=='main':
    for v in bad[1].glob('main-20A*'):atomic_write(pa/v.name,v.read_bytes())
   fn(pa,c,'20A',PauseLean(pick))
   fn(pa,c,'20A',PauseLean(pick),scene='single')
   fn(pa,c,'19A',Split('E5','18S','19A'),scene='single')
  finish17(pa,trigger=pick,diagnostic=True)
if __name__=='__main__':verified_stress()

