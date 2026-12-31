"""Daily MS69 capital rules. No external I/O. Inputs are closed-day nominal fractions."""
from typing import NamedTuple
import numpy as np
from .z8_msw_core_r1 import same

class Window(NamedTuple):
    plan: np.ndarray
    last: np.ndarray
    older: np.ndarray | None

def demand(state,plan,held,pending,days=3):
    """Return the still-unmet portion of the strongest current same-sign request."""
    assert days in (2,3)
    sign=np.sign(plan)
    gap=abs(plan)-same(plan,held)
    if state is None:
        z=np.zeros_like(plan)
        return Window(plan.copy(),z,z if days==3 else None),0.
    new=np.maximum(0.,np.minimum(abs(plan)-same(plan,state.plan),gap)-pending)
    room=sign*np.maximum(0.,gap-pending)
    last=same(room,state.last)
    need=np.maximum(new,last*(1.-1/days))
    if days==3:
        need=np.maximum(need,same(room,state.older)*(1.-2/3))
    return Window(plan.copy(),sign*new,sign*last if days==3 else None),float(sum(need[:4])+sum(need[4:]))

def winner(first,last,exclude_oil=False):
    """Input order LLY, GLD, SLV and BNO. A nonpositive winner is cash."""
    q=last[:4]/first[:4]-1.
    if exclude_oil:q[3]=0.
    chosen=int(q.argmax())
    return chosen if q[chosen]>0. else -1

def request(slot,cap,held,need):
    """At most one active application. Other inventory continues to occupy capital."""
    target=np.zeros(len(held))
    refund=need if need>1.e-10 else 0.
    if slot>=0:
        increase=max(0.,cap-held[slot])
        target[slot]=max(0.,cap-min(1.,refund/max(increase,1.e-12))*increase)
    return target,refund

def paced(gross,granted,prior,desired):
    """Only the last granted increment and its notional are carried forward."""
    step=np.maximum(0.,granted+np.clip((desired-1.)-granted,-.10,.05))
    step[gross<1.e-10]=0.
    new=gross*step
    plus=np.maximum(new-prior,0.)
    if sum(plus)<=.05:return 1.+step,step
    new=np.minimum(new,prior)+plus*(.05/sum(plus))
    return 1.+np.divide(new,gross,out=np.zeros(2),where=gross>1.e-10),step

def permit(cfg,held,pending,carry,goal,owed,boost,unused,stress):
    # An old leg with the same sign shares the larger notional. On a flip its
    # entire remaining notional is additive, including the prior net obligation.
    old=np.maximum(abs(held),abs(carry));old[:4]+=pending[:4]
    inc=abs(goal)-same(held,goal)
    inc[:4]=np.maximum(0.,inc[:4]-pending[:4])
    fixed=abs(goal)-inc
    reverse=np.maximum(np.where(held[4:]*goal[4:]<0.,abs(held[4:]),0.),
                       np.where(carry[4:]*goal[4:]<0.,abs(carry[4:]),0.))
    crypto=np.maximum(old[:4],fixed[:4])
    def charge(order):
        v=np.maximum(old[4:],fixed[4:]+order[4:]+reverse)
        c=np.maximum(old[:4],fixed[:4]+order[:4]) if cfg.joint else crypto
        return stress(np.r_[c,v],owed)
    if not cfg.joint:inc[:4]=0.
    q=stress(old,owed);line=cfg.ceiling
    total=charge(inc)
    vOnly=charge(np.r_[np.zeros(4),inc[4:]]) if cfg.joint else total
    allowed=inc
    if np.any(inc>1.e-10) and total>max(q,line)+1.e-10:
        lo,hi=0.,1.
        for _ in range(20):
            mid=(lo+hi)*.5
            if charge(inc*mid)<=line:lo=mid
            else:hi=mid
        allowed=inc*lo
    rejected=inc-allowed
    used=charge(allowed)if allowed is not inc else total
    assert used<=max(q,line)+1.e-8,(used,q,line)
    out=goal.copy()
    if np.any(rejected):
        out-=np.sign(goal)*rejected
        out[abs(out)<1.e-13]=0.
    ratios=np.divide(out[4:],goal[4:],out=np.ones(3),where=abs(goal[4:])>1.e-13)
    log=np.r_[q,vOnly,used,line,float(max(rejected)>1.e-9),sum(np.maximum(0.,old-abs(goal))),
              sum(rejected[:4]),sum(rejected[4:]),0.,0.,0.,boost,owed]
    return out,np.clip(ratios,0.,1.),log
