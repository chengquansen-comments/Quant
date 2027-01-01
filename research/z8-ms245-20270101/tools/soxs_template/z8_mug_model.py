"""Basket-level permissions. No additional token selection; the upstream proportions never change."""
import numpy as np
from . import z8_mua_model as sector

def signal(eff,ok):
    if not ok.any():return 0.
    return float(np.sign(eff[ok]).mean(1).mean())
def modify(key,common,proposal,score,mean,held,carry,pending,net,owed,price,prev,amp):
    base=sum(common[1:-3]);want=sum(proposal)
    # The rescaling denominator is the native aggregate. A single authorization preserves relative weights.
    if want<=1.e-10 or base<=1.e-10 or amp<=0. or key=='185EM':
        return proposal.copy(),0.,[base,want,score,mean,0.,0.,0.,1.,0.,want,want,1.]
    delta=float(np.clip(score-mean,-1.,1.))
    rolling=key in ('234A','235C','235J')
    state=0.
    if rolling:
        aim=.10*amp*delta;pace=.05 if prev*aim>0. else .025
        state=prev+float(np.clip(aim-prev,-pace,pace))
        if state*aim<0.:state=0.
    corrected=want*(1.+state)
    reference=common.copy()
    reference[1:-3]=proposal*(base/want)
    reserve=key!='234A'
    tested=reference.copy()
    tested[-3:]*=1.25
    load=price(sector.envelope(held,carry,pending,tested,net),owed)
    room=max(0.,1.-load/.85) if reserve else 1.
    strength=min(1.,max(0.,1.-amp*(1.-room))) if key=='233P'else room
    if key=='236L':
        # A weaker vote may restrict existing enhancement but cannot reduce the native base or create new rights.
        strength=room*(1.+float(np.clip(amp*delta,-1.,0.)))
    raised=max(0.,corrected-base)
    approved=corrected-raised*(1.-strength)
    ratio=approved/want
    y=proposal*ratio
    assert np.all(y>=0.)and np.array_equal(y>1.e-10,proposal>1.e-10)
    return y,state,[base,want,score,mean,delta,state,load,strength,raised,corrected,approved,ratio]
