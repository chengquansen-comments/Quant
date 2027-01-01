"""Continuous risk admission in the research ledger, no position or order side effects."""
from dataclasses import dataclass
import numpy as np
from .z8_mtn_model import Limit,request
EPS=1.e-10
@dataclass(frozen=True)
class RuleQ:
    mode:str='base'
    cap:float=.15
    scale:float=1.075

def full(s,r,gross):
    return request(Limit(s.cap,'demand' if s.mode=='base'else 'confirm'),r,gross)
def eligibility(mode,old,goal,owed):
    if mode in ('base','confirm'):return False
    if mode in ('legacy','exit','simple'):return old>EPS and goal<=EPS
    if mode=='reduce':return old>goal+EPS
    assert mode in ('pool','direct')
    return True

class Budget:
    def __init__(self,stress):
        self.stress=stress
    def risk(self,trial):
        return self.stress(np.maximum(self.locked,trial),self.owed)
    def offer(self,s,common,carry,pos,pend,net,owed,old,goal,reserve,request0):
        # Overlay controls the expansion only. Old obligations and cash stay untouched.
        self.owed=owed
        self.joint=False
        self.locked=np.maximum(abs(pos),abs(carry))
        self.locked[4:]=np.maximum(self.locked[4:],abs(net))
        self.locked+=pend
        current=abs(common)*(1.-reserve)
        self.share=1.-reserve
        fullcost=self.risk(current*(1.+np.repeat(request0,[4,3])))
        floor=self.risk(current)
        price=self.stress(np.zeros(7),owed)
        added=max(0.,fullcost-floor)
        assert price>=0. and floor>=price-1.e-8
        ok=eligibility(s.mode,old,goal,owed)
        if not ok:
            release=0.
        else:
            self.joint=s.mode!='legacy'
            if s.mode in ('legacy','exit'):
                # Charge the residual against the risk of the entire enhancement.
                extra=self.stress(current*(1.+np.repeat(request0,[4,3])),0.)-self.stress(current,0.)
                release=max(0.,1.-price/max(extra,1.e-12))
            elif s.mode in ('pool','reduce'):
                release=np.clip((.85-floor)/max(added,1.e-12),0.,1.)
            else:
                # Only the capacity check, followed by the original approvals.
                release=1.
        return request0*release,[float(ok),float(self.joint),price,floor,fullcost,added,release]
    def admit(self,envelope,reserve):
        if reserve<=1.e-9:return True
        if not self.joint:return envelope.sum()*(1.-reserve)+reserve<=.90+1.e-9
        return self.risk(envelope*(1.-reserve))<=.85+1.e-10
