"""MS163-166. Closed daily observations. No positions or execution evidence as qualification."""
from dataclasses import dataclass
@dataclass(frozen=True)
class Design:
    trend:str='off'
    guard:str='off'
    strength:float=1.

def ratio(negative,positive):
    return negative/(negative+positive) if negative+positive>0. else 0.

class Overlay:
    def __init__(self,route):
        self.route=route
        self.cut=0.
        self.streak=0
    def __call__(self,r,hist,last):
        d=self.route[min(r['i'],len(self.route)-1)]
        v=r['normal'];three=r['d3'];twenty=r['d20']
        # Causal 3-day directional efficiency, including the observation at this close.
        loss=max(0.,-three)
        travel=sum(abs(t['d1'])for t in hist[-2:])+abs(r['d1'])
        eff=min(1.,loss/travel)if travel>0 else 0.
        if d.trend!='off' and v>1.2:
            scale={'sign':float(three<0.),'speed':eff}[d.trend]
            v-=.2*min(1.,d.strength*scale)
        if d.guard=='one':
            # One response, using only 3-day efficiency, no state for decline or release.
            if v>=1.:v-=.0625*min(1.5,d.strength*eff)
        elif d.guard!='off':
            advance=twenty-three
            if d.guard=='giveback':
                pressure=ratio(loss,max(0.,advance)) if advance>0. else 0.
            else:
                assert d.guard=='profit'
                pressure=eff if twenty>0. else 0.
            if r['i']<20 or v<1.:pressure=0.
            self.streak=self.streak+1 if pressure>0. else 0
            target=.25*min(1.,pressure*d.strength)
            step=.125 if self.streak>1 else .0625
            self.cut=max(0.,self.cut-.125,min(target,self.cut+step)) if v>=1. else 0.
            v-=self.cut
        else:self.cut=0.;self.streak=0
        return v
