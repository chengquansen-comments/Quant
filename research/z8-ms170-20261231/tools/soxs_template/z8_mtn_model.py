"""Pure, symmetric allocation of a requested enhancement. Existing step, stress and fill gates follow."""
from dataclasses import dataclass
import numpy as np
from .z8_mte_model import budget as old
@dataclass(frozen=True)
class Limit:
    cap:float=.15
    mode:str='demand'
    scale:float=1.075

def request(spec,ratios,gross):
    assert len(ratios)==3 and len(gross)==2 and min(gross)>=0
    left,right=ratios[0],ratios[-1]
    agree=(left-.5)*(right-.5)>0.
    if spec.mode=='single':
        q=float(right>.5)+.5*float(right==.5)
        return spec.cap*np.array([q,1.-q])
    if spec.mode=='simple':
        # Only a common direction can draw the extra tranche. No split or even allocation.
        return spec.cap*np.array([float(min(left,right)>.5),float(max(left,right)<.5)])
    weight=old('demand',ratios,gross)
    if spec.mode=='demand':return spec.cap*weight
    if spec.mode=='confirm':return (spec.cap if agree else .15)*weight
    assert spec.mode=='room'
    # Only the incremental amount above 15% is damped. It does not spend a pending exit.
    return (.15+(spec.cap-.15)*max(0.,1.-float(sum(gross))))*weight

def in_units(pair,ratios,gross):
    s=Limit(*pair)
    if s.mode=='demand' and s.cap==.15:return old('demand',ratios,gross)
    a=request(s,ratios,gross)
    assert min(a)>=0 and sum(a)<=s.cap+1.e-12
    return a/.15
