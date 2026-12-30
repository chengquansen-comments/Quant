"""MS63. Pure MS61 and MS62b permissions. Equity fractions; one call per common close."""
from typing import NamedTuple
import numpy as np

class Claims(NamedTuple):
    previous: np.ndarray
    latest: np.ndarray
    older: np.ndarray

def same(a,b):
    return np.where(a*b>0,np.minimum(abs(a),abs(b)),0.)

def advance(state,plan,held,pending):
    """Keep two unweighted claims and the last plan. A retired claim cannot revive."""
    if state is None:
        zero=np.zeros_like(plan)
        return Claims(plan.copy(),zero,zero),zero
    prior,latest,older=state
    room=abs(plan)-same(plan,held)
    sign=np.sign(plan)
    new=np.maximum(0.,np.minimum(abs(plan)-same(plan,prior),room)-pending)
    remaining=sign*np.maximum(0.,room-pending)
    yesterday=same(remaining,latest)
    peak=np.maximum(new,np.maximum(yesterday*(1.-1/3),same(remaining,older)*(1.-2/3)))
    return Claims(plan.copy(),sign*new,sign*yesterday),peak

def release(need,goal,held):
    """Withhold the unfunded addition only. The caller releases uncommitted cash."""
    cash=float(sum(need[:4])+sum(need[4:]))
    if cash<=1.e-10:return goal.copy(),0.,0.
    extra=np.maximum(0.,goal-held)
    possible=sum(extra)
    rate=min(1.,cash/max(possible,1.e-12))
    return np.maximum(0.,goal-rate*extra),cash,rate*possible

def approve(joint,ceiling,held,pending,prior,goal,third,stress,*,audit=None):
    """Cap one monotone batch. V7-only uses the existing crypto order guard separately."""
    committed=np.maximum(abs(held),abs(prior))
    committed[:4]+=pending[:4]
    add=abs(goal)-same(goal,held)
    add[:4]=np.maximum(0.,add[:4]-pending[:4])
    fixed=abs(goal)-add
    if not joint:add[:4]=0.
    def pressure(inc):
        want=fixed+inc
        def cover(old):
            a=abs(old[4:]);b=want[4:]
            return np.maximum(a,b)+np.where(old[4:]*goal[4:]<0.,np.minimum(a,b),0.)
        mass=np.r_[np.maximum(committed[:4],want[:4]),np.maximum(cover(held),cover(prior))]
        return stress(mass,third)
    existing=stress(committed,third)
    cap=max(existing,ceiling)
    if audit is not None:audit(existing,pressure,committed,add)
    proposal=pressure(add)
    if not np.any(add>1.e-10) or proposal<=cap+1.e-10:
        assert proposal<=cap+1.e-8, (proposal,existing,ceiling)
        return goal.copy(),np.ones(3)
    lo,hi=0.,1.
    for _ in range(20):
        mid=(lo+hi)*.5
        if pressure(add*mid)<=ceiling:lo=mid
        else:hi=mid
    allowed=add*lo
    if audit is not None:audit(existing,pressure,committed,add,allowed)
    out=goal-np.sign(goal)*(add-allowed)
    out[abs(out)<1.e-13]=0.
    ratio=np.divide(out[4:],goal[4:],out=np.ones(3),where=abs(goal[4:])>1.e-13)
    used=pressure(allowed)
    assert used<=cap+1.e-8,(used,existing,ceiling)
    return out,np.clip(ratio,0.,1.)
