"""Incremental approval and free reservation only. Pure functions."""
import numpy as np
def pace(key,base,granted,energy,room,profitable,factor):
    out=granted.copy()
    if key in ('229D','231J','232L'):
        # On negative 21 and 63 period drift, revoke at most five points of the optional sleeve multiplier.
        bad=np.clip(-np.maximum(energy[0],energy[1]),0.,1.)
        out-=np.minimum(.05*factor,np.maximum(0.,out-1.)*bad*factor)
    if key in ('231F','231J','232L') and profitable and base[1]>1. and granted[1]>1.:
        strong=max(0.,min(1.,min(energy[0,1],energy[1,1])))
        cap=min(1.25+.20*room,base[1])
        out[1]+=min(.025*factor,strong*factor*max(0.,cap-out[1]),max(0.,cap-out[1]))
    assert np.all(out>=1.-1.e-9) and np.all(out<=np.maximum(granted,base)+1.e-8)
    return out

def gap(plan,held,pending):
    occupied=np.where(held*plan>0.,abs(held),0.)
    return float(np.maximum(0.,abs(plan)-occupied-abs(pending)).sum())
def release(key,passive,unsettled,prev,factor):
    if key not in ('230R','231J','232L'):return 0.
    ceiling=.025 if key=='232L' or prev<=1.e-10 else .05
    return min(max(0.,passive),max(0.,unsettled),ceiling*factor)
