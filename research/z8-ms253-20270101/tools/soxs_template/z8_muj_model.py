"""Separate buy admission and discretionary sale. One order per leg after the original controls."""
import numpy as np

def pace(proposed,prior):
    # Keep a smaller authorization, distribute only fresh permission in equal proportion.
    old=np.minimum(proposed,np.maximum(0.,prior))
    add=proposed-old
    first=(prior<=1.e-10)&(add>1.e-10)
    step=.025 if first.any()else .05
    return old+add*min(1.,step/max(1.e-12,add.sum()))

def permit(key,upper,held,protected,fast,mid,last_fast,rising,previous):
    pause=np.maximum(protected,np.minimum(held,upper))
    blocked=np.maximum(0.,upper-pause);possible=np.maximum(0.,pause-protected)
    more=np.zeros_like(upper);less=more.copy()
    if key in ('245R','247J'):
        more=.5*((fast>0.).astype(float)+rising.astype(float))
    if key in ('246S','247J'):
        less=(fast<0.)*.5*((last_fast<0.).astype(float)+(mid<0.).astype(float))
    if key=='248L':
        more=np.clip(fast,0.,1.)
        less=np.clip(-fast,0.,1.)
    eligible=upper<=held
    released=pace(blocked*more,previous)
    sold=pace(possible*less*eligible,-previous)
    after=pause+released-sold
    assert np.all(after>=protected-1.e-10) and np.all(after<=upper+1.e-10)
    assert not np.any((after<held-1.e-10)&(upper>held+1.e-10))
    assert not np.any((sold>0.)&(released>0.))
    return after,released-sold,np.column_stack([protected,pause,blocked,possible,fast,mid,last_fast,rising,more,less,released,sold,after])
