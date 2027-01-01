"""Symmetric per-leg merger, on authorised daily requests only. No BTC or third-account override."""
import numpy as np
def step(key,b,d,w,eligible,old,held,profit,previous,strength=1.):
    b=np.asarray(b)
    valid=eligible&(b>1.e-10)
    simple=key in ('224L','224S')
    above=np.maximum(d-b,0.)
    cover=np.where(valid&old,np.minimum(.25*np.minimum(b,held),np.maximum(profit,0.)/.52),0.)
    if key=='221B':return w.copy(),np.zeros_like(b),w.copy()
    if key=='221M':target=(w+d)*.5
    elif key=='222T':target=d*(w.sum()/d.sum()) if d.sum()>1.e-10 else w.copy()
    elif key=='222P':target=np.minimum(d,b)+np.maximum(0.,w-b)
    elif key=='223G':target=np.where(d<b,np.minimum(w,np.maximum(d,held)),w)
    elif key=='223C':target=np.minimum(w,b+above)
    elif simple:
        target=np.minimum(b,d)+np.minimum(above,cover)
    else:raise KeyError(key)
    origin=b if simple else w
    goal=strength*np.divide(target-origin,b,out=np.zeros_like(b),where=valid)
    goal=np.clip(goal,-.25,.25)
    if simple:
        adj=previous+np.clip(goal-previous,-.10,.05)
        adj=np.minimum(adj,np.maximum(goal,0.))
    else:
        # A common step fraction preserves the basket total for 222T.
        remaining=np.where(previous*goal>0,np.sign(goal)*np.minimum(abs(previous),abs(goal)),0.)
        change=goal-remaining
        step=min(1.,.05/max(float(np.max(change,initial=0.)),1.e-12),.1/max(float(np.max(-change,initial=0.)),1.e-12))
        adj=remaining+step*change
        if key=='222T':
            # Restrict all legs to the same fraction of the zero-sum rotation.
            x=np.divide(target-origin,b,out=np.zeros_like(b),where=valid)
            carry=np.where(previous*x>0,np.minimum(abs(previous),abs(x)*strength),0.)
            step=min(strength,float(np.min(np.divide(np.where(x>0.,.05,.10)+carry,abs(x),out=np.full_like(x,10.),where=abs(x)>1.e-12),initial=10.)),.25/max(float(np.max(abs(x),initial=0.)),1.e-12))
            step=min(step,1./max(float(np.max(-x,initial=0.)),1.e-12)*.99)
            adj=x*step
    adj=np.where(valid,adj,0.)
    value=origin+b*adj
    if key=='222T':assert abs(value.sum()-w.sum())<=1.e-9
    if simple:assert np.all(value<=b+cover*strength+1.e-9)
    assert np.array_equal(value>1.e-10,b>1.e-10)
    assert np.all(value>=0.)
    return value,adj,target