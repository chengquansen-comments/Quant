"""An equivalent guard for MS270E. One remembered sale per eligible asset, no buy release and no history of unfilled quantities."""
import numpy as np
from .z8_mup_model import score
def release(want,held,protected,fast,mid,priorFast,previousSale):
    pause=np.maximum(protected,np.minimum(held,want))
    degree=(fast<0.)*.5*((priorFast<0.).astype(float)+(mid<0.).astype(float))
    proposal=np.maximum(0.,pause-protected)*degree*(want<=held)
    carried=np.minimum(proposal,np.maximum(0.,previousSale))
    inc=proposal-carried
    step=.025 if np.any((previousSale<=1.e-10)&(inc>1.e-10)) else .05
    sold=carried+inc*min(1.,step/max(1.e-12,inc.sum()))
    return pause-sold,sold
