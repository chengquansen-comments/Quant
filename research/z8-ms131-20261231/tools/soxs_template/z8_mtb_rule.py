"""MS115-118 daily portfolio permissions. No order state is released by this rule."""
from .z8_mta_policy import RuleA, np, dataclass, replace, cap, permit as base

@dataclass(frozen=True)
class RuleB(RuleA):
    ceiling:float=.975
    buffer:bool=True
    tier:str='both'
    guard_mode:str='off'
    intensity:float=1.

def due(held,goal):
    return np.maximum(0.,abs(held)-cap.same(held,goal))

def revise(held,goal,quantities,previous):
    """Match only net quantity progress, clipping at the prior reduction and today's exposure."""
    qty=quantities
    mark=np.divide(abs(held),abs(qty),out=np.zeros_like(held),where=abs(qty)>1.e-14)
    if isinstance(previous[0],np.ndarray):
        last,remaining=previous
        reduction=abs(last)-cap.same(last,qty)
        carried=np.minimum(cap.same(last,qty),np.maximum(0.,remaining-reduction))*mark
    else:carried=np.zeros_like(held)
    requested=np.divide(due(held,goal),mark,out=np.zeros_like(held),where=mark>0)
    assert np.all(requested<=abs(qty)+1.e-6)
    return carried,[qty.copy(),requested]

def authorize(cfg,held,pending,carry,goal,owed,boost,memory,stress,net,qty=None):
    # First 109 proxy periods do not have confirmed instrument-level receipts.
    price=cfg.ceiling
    today=due(held,goal)
    if qty is not None:
        old,next_state=revise(held,goal,qty,memory)
        memory[:]=next_state
    else:old=np.zeros_like(held)
    mode=cfg.guard_mode
    if mode=='off':
        return base(cfg,held,pending,carry,goal,owed,boost,memory,stress,net)
    if mode=='last':cover=old
    elif mode=='today':cover=today
    elif mode=='both':cover=np.maximum(old,today)
    elif mode=='simple':cover=np.maximum(today,due(carry,goal))
    else:raise ValueError(mode)
    # Use the original signed-instrument stress function, without another third-sleeve charge.
    # Model uncertainty about quits only changes the new-approval ceiling.
    loss=stress(cover,0.) if max(cover)>1.e-12 else 0.
    price=max(.95,price-cfg.intensity*loss)
    cfg0=replace(cfg,ceiling=price)
    out,ratio,record=base(cfg0,held,pending,carry,goal,owed,boost,memory,stress,net)
    record[8:11]=[sum(old),sum(today),loss]
    assert max(abs(out)-abs(goal))<1.e-8 and price<=cfg.ceiling
    return out,ratio,record
