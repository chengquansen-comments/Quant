"""Post-selection MS90. One additional obligation, no fitted level."""
import numpy as np
from .z8_msx_policy import approve as prior,cap,replace

def approve(cfg,held,pending,carry,goal,owed,boost,unused,stress,net):
    if cfg.policy!='together':return prior(cfg,held,pending,carry,goal,owed,boost,unused,stress,net)
    args=held,pending,carry,goal,owed,boost,unused,stress
    normal=cap.permit(cfg,*args)
    if normal[2][7]<=1.e-10:return normal
    # The age withholding is already known. It will carry to the next
    # approval in addition to the actual accepted target, even if orders fail.
    old=np.maximum(abs(held),abs(carry))
    old[:4]+=pending[:4]
    add=abs(goal)-cap.same(held,goal)
    add[:4]=np.maximum(0.,add[:4]-pending[:4])
    assert min(net*goal[4:])>=-1.e-9 and min(abs(net)-abs(goal[4:]))>=-1.e-9
    reverse=np.maximum(np.where(held[4:]*goal[4:]<0.,abs(held[4:]),0.),np.where(carry[4:]*goal[4:]<0.,abs(carry[4:]),0.))
    def price(f):
        want=goal-np.sign(goal)*(add-add*f)
        nextv=net-(goal[4:]-want[4:])
        v=np.maximum(old[4:],np.maximum(abs(want[4:])+reverse,abs(nextv)))
        return stress(np.r_[np.maximum(old[:4],abs(want[:4])),v],owed)
    lo,hi=0.,1.
    if price(0.)<cfg.ceiling:
        for _ in range(20):
            f=(lo+hi)*.5
            if price(f)<=cfg.ceiling:lo=f
            else:hi=f
    rejected=add-add*lo
    out=goal-np.sign(goal)*rejected
    out[abs(out)<1.e-13]=0.
    beta=np.divide(out[4:],goal[4:],out=np.ones(3),where=abs(goal[4:])>1.e-13)
    assert min(beta)>=-1.e-9 and max(beta-normal[1])<1.e-8
    assert price(lo)<=max(price(0.),cfg.ceiling)+1.e-8
    mark=normal[2].copy();mark[2]=price(lo);mark[6:8]=sum(rejected[:4]),sum(rejected[4:])
    return out,np.clip(beta,0.,1.),mark
