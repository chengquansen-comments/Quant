"""Day-close protection for profitable inventory only. Amounts are fractions of equity unless explicitly quantities."""
import numpy as np
from .z8_muh_model import fatigue

def receipts(q0,px0,goal,q1):
    need=np.maximum(0.,q0*px0-goal)
    received=np.minimum(need,np.maximum(0.,q0-q1)*px0)
    return need,received

def strength(key,held,peak,pnl,sigma,eff,need,sold):
    # Peak has already been reduced for sold units. No estimate of realised PnL enters the signal.
    returned=np.maximum(0.,peak-np.maximum(0.,pnl))
    wait=np.divide(np.maximum(0.,need-sold),need,out=np.zeros_like(held),where=need>1.e-10)
    buffer=held*np.sqrt(np.maximum(0.,np.diag(sigma))) if key!='244L'else np.zeros_like(held)
    q=np.maximum(peak+buffer,1.e-12)
    retreat=np.minimum(1.,returned/q)
    ceiling=np.minimum(1.,peak/q)
    weak=fatigue(eff)
    score=retreat
    if key in ('243W','243J','244L'):score=retreat+(ceiling-retreat)*wait
    if key in ('242F','243J','244L'):score=score*weak
    score=np.where((peak>1.e-10)&(held>1.e-10),score,0.)
    return np.stack([returned,wait,buffer,retreat,weak,score],1)

def protect(base,approved,held,px,prev,anchor,signal,repair,amp):
    # Start a protective episode only for enhancement that is already filled.
    floor=np.minimum(approved,base)
    premium=approved-floor
    owned=np.maximum(0.,np.minimum(held,approved)-floor)
    valid=(held>1.e-10)&(base>1.e-10)&(premium>1.e-10)&(px>0.)
    live=valid&(prev>1.e-10)
    start=valid&~live&(owned>1.e-10)&(signal>1.e-10)
    lock=np.where(live,anchor,np.where(start,np.minimum(held,approved)/np.maximum(px,1.e-12),0.))
    ref=np.minimum(approved,np.maximum(floor,px*lock))
    old=np.where(live,np.minimum(prev,premium),0.)
    desire=np.where(live|start,approved-ref+np.minimum(1.,signal*amp)*(ref-floor),0.)
    # Recovery requires a rising mark and positive completed short efficiency.
    # Once confirmed, both the blocked additions and the old discount may unwind.
    desire=np.where(live&repair&((signal<=1.e-10)|(signal*amp*(ref-floor)<old)),np.minimum(desire,signal*amp*(ref-floor)),desire)
    desire=np.where(live&~repair,np.maximum(old,desire),desire)
    up=np.maximum(0.,desire-old);down=np.maximum(0.,old-desire)
    step=.025 if up[start].sum()>1.e-10 or not live.any() else .05
    result=old+up*min(1.,step/max(up.sum(),1.e-12))-down*min(1.,.025/max(down.sum(),1.e-12))
    result=np.minimum(premium,np.maximum(0.,result))
    result=np.where(result>1.e-10,result,0.)
    final=approved-result
    assert np.all(final>=floor-1.e-10)and np.all(final<=approved+1.e-10)
    assert np.array_equal(final>1.e-10,approved>1.e-10)
    return final,result,np.where(result>0.,lock,0.),np.stack([floor,owned,premium,old,ref,desire,result,final],1)
