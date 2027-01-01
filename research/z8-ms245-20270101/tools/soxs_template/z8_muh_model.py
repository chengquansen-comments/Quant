"""Revocable positive exposure on the MS234A path. No IO, ticker gates or forecasts."""
import numpy as np
from .z8_mua_model import envelope

def fatigue(eff):
    slow=(np.maximum(0.,eff[:,1])+np.maximum(0.,eff[:,2]))*.5
    return np.minimum(1.,2.*np.minimum(slow,np.maximum(0.,slow-eff[:,0])))

def apply(key,common,mother,request,signal,eff,sigma,held,carry,pending,net,owed,price,previous,amp=1.):
    gross=float(request.sum());floor=min(float(common[1:-3].sum()),float(mother.sum()),gross)
    if key=='185EM' or gross<1.e-10 or signal<=0. or amp==0.:
        return request.copy(),0.,[gross,gross,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,1.,0.]
    w=request/gross
    f= fatigue(eff)
    taper=float(w@f)
    downside=taper;dominant=0.
    if key=='239D':
        q=w*(sigma@w);q=q/q.sum() if q.sum()>1.e-14 else w
        dominant=float(q.max())
        # Positive downside risk is never redistributed to a different member.
        downside=float(q@f)
    def burden(x):
        goal=common.copy();goal[1:-3]=w*x
        return float(price(envelope(held,carry,pending,goal,net),owed))
    full=0. if key=='237F'else burden(gross)
    lower=burden(floor)if key in ('238R','239J','239D')else 0.
    room=max(0.,.85-lower)
    required=max(0.,full-lower)
    exhaust=0. if full<=.85 else 1.-min(1.,room/max(required,1.e-12))
    if key=='237F':fraction=taper
    elif key=='238R':fraction=exhaust
    elif key=='239J':fraction=taper*exhaust
    elif key=='239D':fraction=downside*exhaust
    elif key=='240L':fraction=taper*min(1.,full/.85)
    else:raise ValueError(key)
    optional=max(0.,gross-floor)
    desired=np.clip(amp*fraction,0.,1.)*optional/gross
    # Remember the discount on the current permitted target, not on filled inventory.
    bound=.025 if previous<=1.e-10 else .05
    actual=min(optional/gross,max(0.,previous+float(np.clip(desired-previous,-.025,bound))))
    factor=1.-actual
    y=request*factor
    assert floor-1.e-10<=sum(y)<=gross+1.e-10 and np.array_equal(y>1.e-10,request>1.e-10)
    return y,actual,[gross,floor,optional,taper,downside,dominant,lower,full,room,required,exhaust,fraction,desired,actual,factor,actual*gross]
