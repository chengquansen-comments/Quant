"""Pure common-day cycle response. Neither prices nor positions decide sleeve priority here."""
from dataclasses import dataclass
import numpy as np
import math
from .z8_mte_model import budget as vote

@dataclass(frozen=True)
class RuleO:
    mode:str='base'
    release:str='off'
    cap:float=.15
    scale:float=1.075
    intensity:float=1.

def strength(mode,r):
    a,b=2*float(r[0])-1.,2*float(r[2])-1.
    assert abs(a)<=1. and abs(b)<=1.
    if mode=='base' or a*b<=0.:return 0.
    if mode=='confirm':return 1.
    if mode=='weak':return min(abs(a),abs(b))
    if mode=='linear':return .5*(abs(a)+abs(b))
    assert mode in ('geo','shared')
    return math.sqrt(abs(a*b))

def response(s,r,gross):
    z=strength(s.mode,r)
    if s.mode=='shared':
        w=(float(r[0])+float(r[2]))/2.
        weights=np.array([w,1.-w])
    else:weights=vote('demand',r,gross)
    return (.15+(s.cap-.15)*z)*weights

def recall(s,r,demand):
    if demand<=1.e-10:return 0.
    return min(1.,s.intensity*strength(s.mode,r))

def shrink(s,force,streak,held,now,due):
    if not held or not force or s.release not in ('exit','joint'):return now
    clip=min(due,force*(.05 if streak>1 else .025))
    return min(now,max(0.,held-clip))

def passive(s,force,old):
    if s.release not in ('cash','joint'):return old
    return old-min(.025,old)*force
