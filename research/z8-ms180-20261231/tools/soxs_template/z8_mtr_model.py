"""MS180-183. Raise only the agreement request. No new execution or live-account permissions."""
from dataclasses import dataclass
import numpy as np
from .z8_mtq_model import RuleQ,full
@dataclass(frozen=True)
class LimitR(RuleQ):
    even:bool=False

def request(s,r,gross):
    if s.even and (r[0]-.5)*(r[2]-.5)<=0.:
        return np.array([.075,.075])
    return full(s,r,gross)

def advance(values,fields):
    # Stop when neither Calmar series has set a new high for two consecutive rungs.
    best={f:-np.inf for f in fields}
    missed=0
    for record in values:
        raised=any(record[f]>best[f]+1.e-10 for f in fields)
        missed=0 if raised else missed+1
        for f in fields:best[f]=max(best[f],record[f])
        if missed>=2:return False
    return True
