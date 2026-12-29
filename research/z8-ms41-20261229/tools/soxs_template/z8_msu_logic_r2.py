"""MS42–47. One pool for obligations and additions. Pure, daily, account fractions."""
from dataclasses import dataclass
import numpy as np
@dataclass(frozen=True)
class Policy:
    mode:str='off'
    ceiling:float=.90
    water:bool=False
    step:float=.025
def overlap(held,target):
    return np.where(held*target>0,np.minimum(abs(held),abs(target)),0.)
def bound(a,b):
    return np.maximum(abs(a),abs(b))+np.where(a*b<0,np.minimum(abs(a),abs(b)),0.)
def solve(rule,held,pending,prior,goal,third,multiplier,history,stress):
    # V7 is one subscription; it cannot be valued on a fictitious per-leg scale.
    v=goal[4:];a=held[4:];b=prior[4:]
    old=np.maximum(abs(held[:4]),abs(prior[:4]))+pending[:4]
    v0=np.maximum(abs(a),abs(b))
    v1=np.maximum(bound(a,v),bound(b,v))
    p0=stress(np.r_[old,v0],third);p1=stress(np.r_[old,v1],third)
    extra=abs(goal[:4])-overlap(held[:4],goal[:4])
    inc=np.maximum(0.,extra-pending[:4])
    joint=rule.mode=='both'
    floor=max(np.divide(overlap(a,v),abs(v),out=np.zeros(3),where=abs(v)>1.e-12))
    limit=rule.ceiling
    if rule.mode=='restore' and history:
        limit=min(limit,p0+rule.step*(1 if history==1 else 2))
    upper=stress(np.r_[old+inc,v1],third)if joint else p1
    beta=1.
    active=rule.mode!='off' and upper>limit+1.e-10 and upper>p0+1.e-10
    if active:
        def risk(x):
            vr=np.maximum(bound(a,v*x),bound(b,v*x))
            return stress(np.r_[old+x*inc if joint else old,vr],third)
        lo=0.;hi=1.
        if p0<limit:
            for _ in range(18):
                mid=(lo+hi)*.5
                if risk(mid)<=limit:lo=mid
                else:hi=mid
        beta=lo
        if p1<=p0+1.e-10:beta=1.
        if rule.mode=='new':beta=max(beta,floor)
        if rule.mode=='bonus':beta=max(beta,floor,1./max(1.,multiplier))
    alpha=lo if joint and active else 1.
    revised=goal.copy()
    if beta<1.:revised[4:]*=beta
    if alpha<1.:revised[:4]-=np.sign(goal[:4])*(1.-alpha)*inc
    post=stress(np.r_[old,np.maximum(bound(a,revised[4:]),bound(b,revised[4:]))],third)
    collateral=sum(np.maximum(0.,overlap(a,v)-abs(revised[4:])))
    if rule.mode in ('hard','restore','both'):assert post<=max(p0,limit)+1.e-8
    if rule.mode in ('new','bonus'):assert collateral<1.e-9
    assert np.all(abs(revised)<=abs(goal)+1.e-10) and min(revised*goal)>=-1.e-9
    # Next recovery is limited in stress units, not in nominal multiplier units.
    if beta<1.-1.e-9:
        history=2 if history and post>p0+1.e-9 else 1
    elif p1>p0+1.e-9 or not np.any(abs(v)>1.e-9):history=0
    return revised,beta,history,[p0,p1,post,upper,limit,alpha,beta,floor,collateral,history,sum(old),sum(pending),third,sum(inc)]
