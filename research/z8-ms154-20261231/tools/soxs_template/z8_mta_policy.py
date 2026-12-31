"""MS103-114. Pure daily decisions. No release of an actual pending sale."""
from .z8_msy_policy import Config,cap,replace,dataclass,np,approve as prior
@dataclass(frozen=True)
class RuleA(Config):
    crypto:str='no03B'
    brake:str='plainStep'
    policy:str='one'
    retire:bool=False
    buffer:bool=False
    compact:bool=False
    tier:str='same'
    cycle:str='vote'

def permit(cfg,held,pending,carry,goal,owed,boost,memory,stress,net):
    if not cfg.buffer and cfg.tier=='same':
        return prior(cfg,held,pending,carry,goal,owed,boost,memory,stress,net)
    previous=np.maximum(abs(held),abs(carry));previous[:4]+=pending[:4]
    inc=abs(goal)-cap.same(held,goal)
    inc[:4]=np.maximum(0.,inc[:4]-pending[:4])
    fixed=abs(goal)-inc
    flip=np.maximum(np.where(held[4:]*goal[4:]<0,abs(held[4:]),0.),np.where(carry[4:]*goal[4:]<0,abs(carry[4:]),0.))
    reserve=abs(goal[4:]) if cfg.compact else abs(net)
    assert min(abs(net)-abs(goal[4:]))>=-1.e-9
    floor=fixed.copy();floor[4:]=np.maximum(fixed[4:]+flip,reserve-inc[4:])
    line=cfg.ceiling
    def charge(added):
        if cfg.buffer:w=np.maximum(previous,floor+added)/line
        else:w=np.maximum(previous/line,floor+added)
        return stress(w,owed)
    start=stress(previous,owed)
    base=charge(0.);total=charge(inc)
    allowed=inc.copy()
    if total>line+1.e-10 and max(inc)>1.e-10:
        allowed[:]=0.
        if base<line-1.e-10:
            b=np.maximum(1.,np.repeat(np.asarray(boost),[4,3]))
            organic=np.clip(abs(goal)/b-fixed,0.,inc)
            restore=np.where(held*goal>0.,inc,0.)
            if cfg.tier=='same':first=inc
            elif cfg.tier=='base':first=organic
            elif cfg.tier=='held':first=restore
            elif cfg.tier=='both':first=np.minimum(restore,organic)
            elif cfg.tier=='weight':first=inc/b
            else:raise ValueError(cfg.tier)
            for extra in (first,inc-first):
                if not np.any(extra>0.):continue
                if charge(allowed+extra)<=line:
                    allowed+=extra;continue
                lo,hi=0.,1.
                for _ in range(20):
                    mid=(lo+hi)/2
                    if charge(allowed+extra*mid)<=line:lo=mid
                    else:hi=mid
                allowed+=lo*extra
                break
    rejected=inc-allowed
    out=goal.copy()
    if max(rejected)>0:
        out-=np.sign(goal)*rejected;out[abs(out)<1.e-13]=0.
    ratio=np.divide(out[4:],goal[4:],out=np.ones(3),where=abs(goal[4:])>1.e-13)
    used=charge(allowed)
    assert used<=max(line,base)+1.e-8 and min(abs(out)-fixed)>-1.e-9
    assert max(abs(out)-abs(goal))<1.e-9 and min(out*goal)>=-1.e-10
    log=np.r_[start,charge(np.r_[np.zeros(4),inc[4:]]),used,line,float(max(rejected)>1.e-9),sum(np.maximum(0.,previous-abs(goal))),
              sum(rejected[:4]),sum(rejected[4:]),0.,0.,0.,boost,owed]
    return out,np.clip(ratio,0.,1.),log
