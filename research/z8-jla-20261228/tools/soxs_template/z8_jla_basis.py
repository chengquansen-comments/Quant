"""JLC61: independent review of the three previously observed JLC60 policies."""
from .z8_jlv_validation import *
from . import z8_jlv_validation as prev, z8_jlv_review as checks8
import itertools
from math import factorial
trio=['JLC60-R','JLC60-L252','JLC60-V252']
def path9(tag):return R/('z8-jla-'+tag+'_20261228')
def newtest(k):return path9('test-'+k.lower())
def remove9(k,ref=parent):return path9('withdraw-'+k.lower()+'-'+ref.lower())
def tcase(k):return newtest(k) if k==trio[1] else prev.tcase(k)
def rcase(k,ref=parent):return remove9(k,ref) if k==trio[1] else prev.rcase(k,ref)
def read9(c,k,s='normal'):
    if k==trio[1]and s!='normal':return dict(np.load(tcase(k)/f'{s}-{c}-{k}.npz'))
    return prev.readall(c,k,s)
def lock9(f,tag,m,detail,links):
    registry.identity()
    f.mkdir(exist_ok=True)
    p=read_json(prev.auditdir/'protocol.json')
    for loc in [engine.L,engine.X,SV/'inside',JM/'02-targets']:
        assert verify(loc)==p['data_visibility']['sources'][str(loc.relative_to(R))]
    p.update(strategy_id='Z8.JLA-'+tag,strategy_version='0.1.0',variants={k:version(k)for k in [*refs,*m]},baseline=registry.ID,controls={k:version(k)for k in refs},parameters=dict(models=m,events=old.blocks,windows=spans,details=detail,rules=rules8|dict(scope='正式JLR96对照，JLC38研究母版，JYP06和JPL37保留。JLC61只做反证归因。供给模式score为原195分数强度乘1.5倍，face为获批本金。')),scoring=rules8['score'])
    p['data_visibility'].update(official96=digest(registry.RECORD),links9={a.name:verified(a)for a in sorted(set(links))},scripts9={a.name:digest(a)for a in Path(__file__).parent.glob('z8_jla*.py')})
    freeze(f,p);print(f.name,flush=True)
def extend(f,tag,m,details,links):
    lock9(f,tag,m,details|dict(post='冻结原L252版本，追加实际匹配与相对JLR96和JLC38的事件撤回。不做调参。'),links+[prev.auditdir,prev.reportdir])
def check_l():
    k=trio[1]
    def adapt(fn):
        return d.locally(fn,arms8=all8,origin=source8,view8=read9,solve8=recheck8,tcase=tcase,rcase=rcase,lock8=extend)
    adapt(checks8.check)(k)
    adapt(checks8.withdraw)(k,parent)
    adapt(checks8.withdraw)(k,mother)
if __name__=='__main__':check_l()

