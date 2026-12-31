"""MS140–143. The common multiplier is applied before both cores' final approvals."""
from .z8_mtf_model import Rule,dataclass,np,replace,receipt
@dataclass(frozen=True)
class Budget(Rule):
    mode:str='fixed'
    amplitude:float=1.
    net_only:bool=False

def peak(held,pending,carry,target,owed,stress):
    # On reversal stack opposite sides. A working buy cannot release funds.
    fixed=np.maximum(abs(held),abs(carry)).copy()
    fixed[:4]+=pending[:4]
    envelope=np.maximum(fixed,abs(target))
    for q in (held,carry):
        block=np.where(q*target<0,abs(q)+abs(target),0.)
        envelope=np.maximum(envelope,block)
    return stress(fixed,owed),stress(envelope,owed)
def schedule(rule,held,pending,carry,request,owed,stress,prior,stable):
    base,stress0=peak(held,pending,carry,request,owed,stress)
    if rule.mode=='fixed':return 1.,False,base,stress0,1.
    p=max(0.,stress0)
    high=.95
    if rule.mode=='band':load=np.clip((p-.80)/.15,0.,1.)
    elif rule.mode=='curve':load=min(1.,(p/high)**2)
    elif rule.mode=='stock':load=min(1.,base/high)*min(1.,p/high)
    else:raise ValueError(rule)
    wish=1.-rule.amplitude*.075*load/1.075
    # Full nominal premium 7.5 points, two-sided pace in units of the unscaled book.
    jump=wish-prior
    rise=jump>1.e-10
    step=(.025 if stable else .0125)if rise else .025
    actual=prior+np.clip(jump,-step/1.075,step/1.075)
    assert 0.<actual<=1.+1.e-12
    return float(actual),rise,base,stress0,float(wish)

def confirmation(rule,i,prior_mass,old,snap,proof,held,pending,carry,goal,owed,stress):
    mass,proposed=peak(held,pending,carry,goal,owed,stress)
    if not rule.net_only or i==0:return rule,mass,proposed,0.
    # Compare actual occupied inventory, pending orders and net unpaid obligations.
    # The drop is additional evidence only, never an additive loan.
    available=max(0.,prior_mass-mass)
    if not available:return replace(rule,source='none'),mass,proposed,0.
    q=receipt(old,snap,proof);q[4:]=0.
    amount=stress(q,0.) if q.any() else 0.
    if amount<1.e-10:return replace(rule,source='none'),mass,proposed,0.
    w=min(rule.fraction,available/.025)
    return replace(rule,fraction=w),mass,proposed,available
