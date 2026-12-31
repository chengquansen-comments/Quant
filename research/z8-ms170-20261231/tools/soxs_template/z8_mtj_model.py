"""MS144. Daily permission for uncommitted increases only. No market or storage I/O."""
from .z8_mti_model import Budget,np,dataclass,replace
from .z8_mte_model import base
@dataclass(frozen=True)
class RuleJ(Budget):
    mode:str='band'
    select_new:str='all'
    start:float=.8
    fixed_cut:float=-1.
    stale:bool=False
def step(rule,pressure,level,wasrising):
    strength=np.clip((pressure-rule.start)/(.95-rule.start),0.,1.)
    target=.075*strength*rule.amplitude
    recovering=target<level-1.e-10
    pace=.025 if not recovering or wasrising else .0125
    clipped=level+np.clip(target-level,-pace,pace)
    return float(clipped),recovering
def classify(held,pending,approved,goal,boost):
    keep=base.cap.same(held,approved)
    keep[:4]=np.minimum(abs(approved[:4]),keep[:4]+pending[:4])
    addition=np.maximum(0.,abs(approved)-keep)
    boosted=np.maximum(1.,np.repeat(np.asarray(boost),[4,3]))
    optional=np.minimum(addition,np.maximum(0.,abs(approved)-abs(goal)/boosted))
    return keep,addition,optional
def adjust(rule,level,h_prev,h,held,pending,approved,goal,boost,prior,continuation):
    keep,add,optional=classify(held,pending,approved,goal,boost)
    factor=level/1.075
    if rule.fixed_cut>=0:factor=rule.fixed_cut
    base_part=add-optional
    protection=np.zeros(7)
    if rule.select_new=='all':subject=add
    elif rule.select_new=='extra':subject=optional
    elif rule.select_new=='recover':
        # Waive a second discount only on the still-permitted basic gap.
        if h<h_prev-1.e-10:
            protection=np.where(continuation,np.minimum(base_part,prior),0.)
        subject=add-protection
    else:raise ValueError(rule.select_new)
    withheld=np.minimum(abs(approved)*factor,subject)
    out=approved-np.sign(approved)*withheld
    assert np.max(abs(out)-abs(approved))<=1.e-10
    assert np.min(abs(out)-keep)>=-1.e-10 and min(out*approved)>=-1.e-12
    return out,withheld,add,optional,protection
