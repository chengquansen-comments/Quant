"""Only newly requested exposure can be constrained. Amounts are relative to a single account."""
from dataclasses import dataclass,replace
import numpy as np
from .z8_msz_design import Design
from . import z8_msz_capital as cap

@dataclass(frozen=True)
class Test(Design):
    policy:str='L'
    drift:float=.10

def approve(cfg,held,pending,carry,goal,owed,boost,unused,stress,net):
    args=(held,pending,carry,goal,owed,boost,unused,stress)
    base=cap.permit(cfg,*args)
    if cfg.policy=='L':return base
    out,beta,record=base
    # A day with no requested increase on a V7 instrument cannot benefit from this overlay.
    add=abs(goal[4:])-cap.same(held[4:],goal[4:])
    if not np.any(add>1.e-10):return base
    if cfg.policy in ('both','vOnly'):
        # Reallocate only where the original cap has actually bound.
        if record[7]<=1.e-10:return base
        y,r,v=cap.permit(replace(cfg,joint=True),*args)
        if cfg.policy=='both':return y,r,v
        v[6]=0.
        y[:4]=out[:4]
        return y,r,v
    if cfg.policy=='edge' and record[7]<=1.e-10:return base
    # Age withholdings that WILL carry into the next approval are known at this close.
    # Never infer them from tomorrow's positions. Pending buys are counted only once.
    zero=np.maximum(abs(held),abs(carry))
    zero[:4]+=pending[:4]
    if cfg.policy in ('drift','dual','edge'):
        zero[:4]*=1.+cfg.drift
    fixed=goal[4:]-np.sign(goal[4:])*add
    old=zero[4:]
    def risk(f):
        v=fixed+f*add*np.sign(goal[4:])
        reserved=old
        for source in (held[4:],carry[4:]):
            reserved=np.maximum(reserved,np.maximum(abs(source),abs(v))+np.where(source*v<0,np.minimum(abs(source),abs(v)),0.))
        if cfg.policy in ('net','dual','edge'):
            reserved=np.maximum(reserved,abs(net-(goal[4:]-v)))
        return stress(np.r_[zero[:4],reserved],owed)
    if risk(1.)<=cfg.ceiling+1.e-10:return base
    # Excess that is already committed is never credited as a sale.
    lo=0.;hi=1.
    if risk(0.)<cfg.ceiling:
        for _ in range(20):
            f=(lo+hi)*.5
            if risk(f)<=cfg.ceiling:lo=f
            else:hi=f
    allowed=np.minimum(abs(out[4:]),abs(fixed)+lo*add)
    assert np.all(allowed+1.e-9>=abs(fixed))
    if np.all(allowed>=abs(out[4:])-1.e-13):return base
    new=out.copy();new[4:]=np.sign(goal[4:])*allowed
    new[abs(new)<1.e-13]=0.
    ratio=np.divide(new[4:],goal[4:],out=np.ones(3),where=abs(goal[4:])>1.e-13)
    assert np.all(ratio<=beta+1.e-9) and min(ratio)>=0
    tr=record.copy()
    tr[2]=risk(lo);tr[4]=1.;tr[7]=sum(abs(goal[4:]-new[4:]))
    return new,np.clip(ratio,0.,1.),tr
