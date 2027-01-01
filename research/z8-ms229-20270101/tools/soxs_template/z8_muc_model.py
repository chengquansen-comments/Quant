"""Pure BTC trend state and funding. Inventory never grants eligibility."""
import numpy as np
def trend(panel):
    state=0.;out=[]
    for p,r20,r63,d63,d252,shock,blocked,bull,unit,native in panel:
        stop=bool(blocked)or unit<=1.e-12 or shock>=3.
        start=bool(r20>0. and r63>0.)
        # After short-term weakness the half state only retains an existing permission.
        target=1. if start else min(state,.5)if r63>0. else 0.
        state=0. if stop else min(state+.125,max(state-.25,target))
        limit=max(0.,min(1.,(3.-shock)/1.75))
        state=min(state,limit)
        budget=min(1.,d252/max(d63,1.e-12))
        out.append([state,budget,state*budget*unit/3.,float(start),float(stop)])
    return np.array(out)
def request(native,ask,replace):
    return ask if replace else np.maximum(native,ask)
def fund(native,standalone,cap,alts,held,pending,replace,priority):
    # Sizing units are fractions of the same account. No reservation is sold twice.
    floor=0. if replace else native
    wish=max(floor,standalone)
    free=max(0.,cap-float(alts.sum()))
    compete=max(0.,wish-max(free,floor))
    trim=min(.25*float(alts.sum()),compete)if priority else 0.
    target=alts*(1.-trim/max(float(alts.sum()),1.e-14))
    encumbered=float(np.sum(np.maximum(abs(held[1:])+abs(pending[1:]),target)))
    room=max(0.,cap-encumbered)
    # A remaining BTC lot can satisfy a still-authorised request, never extend it.
    existing=abs(held[0])+abs(pending[0])
    authorised=min(wish,max(floor,min(free+trim,max(room,existing))))
    assert authorised<=wish+1.e-12 and authorised>=floor-1.e-12
    assert target.sum()+authorised<=max(cap,alts.sum()+floor)+1.e-10
    assert authorised<=max(existing,room,floor)+1.e-12
    return authorised,target,[floor,wish,free,trim,encumbered,room,existing,authorised]