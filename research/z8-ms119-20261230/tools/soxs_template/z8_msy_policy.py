"""New research permissions. Never count expected proceeds as settled cash."""
from .z8_msx_policy import Test,cap,replace,dataclass,np
from .z8_msx_carry import approve as archived
@dataclass(frozen=True)
class Config(Test):
    joint:bool=True
    ceiling:float=.95
    policy:str='L'
    cushion:float=.05

def approve(cfg,held,pending,carry,goal,owed,boost,memory,stress,net):
    if cfg.policy in ('L','both','together'):
        return archived(cfg,held,pending,carry,goal,owed,boost,memory,stress,net)
    # Exposure planned for release is still encumbered. Do not add pending twice.
    previous=np.maximum(abs(held),abs(carry))
    previous[:4]+=pending[:4]
    inc=abs(goal)-cap.same(held,goal)
    inc[:4]=np.maximum(0.,inc[:4]-pending[:4])
    fixed=abs(goal)-inc
    opposite=np.maximum(np.where(held[4:]*goal[4:]<0,abs(held[4:]),0.),
                        np.where(carry[4:]*goal[4:]<0,abs(carry[4:]),0.))
    v0=abs(net)-inc[4:]
    assert min(abs(net)-abs(goal[4:]))>=-1.e-9 and min(net*goal[4:])>=-1.e-9
    line=cfg.ceiling
    booked=previous
    if cfg.policy=='exit':
        release=np.maximum(abs(held)-cap.same(held,goal),abs(carry)-cap.same(carry,goal))
        line-=min(cfg.cushion,stress(release,0.))
    elif cfg.policy=='float':
        booked=previous.copy()
        booked[:4]*=1.+cfg.cushion*2
    elif cfg.policy=='one':
        # Only one risk level, charged identically to all outstanding inventory.
        booked=previous/line
    else:assert cfg.policy=='net'
    floor=fixed.copy()
    floor[4:]=np.maximum(fixed[4:]+opposite,v0)
    def charge(delta):return stress(np.maximum(booked,floor+delta),owed)
    q=stress(previous,owed)
    base=charge(0.)
    total=charge(inc)
    v=charge(np.r_[np.zeros(4),inc[4:]])
    fraction=1.
    if total>line+1.e-10 and max(inc)>1.e-10:
        lo,hi=0.,1.
        if base<line-1.e-10:
            for _ in range(20):
                mid=(lo+hi)*.5
                if charge(inc*mid)<=line:lo=mid
                else:hi=mid
        fraction=lo
    rejected=inc*(1.-fraction)
    out=goal.copy()
    if fraction<1:
        out-=np.sign(goal)*rejected
        out[abs(out)<1.e-13]=0.
    ratio=np.divide(out[4:],goal[4:],out=np.ones(3),where=abs(goal[4:])>1.e-13)
    used=charge(inc*fraction)
    assert used<=max(line,base)+1.e-8 and min(abs(out)-fixed)>-1.e-9
    assert max(abs(out)-abs(goal))<=1.e-10 and min(out*goal)>=-1.e-10
    log=np.r_[q,v,used,line,float(max(rejected)>1.e-9),sum(np.maximum(0.,previous-abs(goal))),
              sum(rejected[:4]),sum(rejected[4:]),0.,0.,0.,boost,owed]
    return out,np.clip(ratio,0.,1.),log
