"""Symmetric daily permission and soft third-sleeve recall. No IO or execution."""
import numpy as np
from . import z8_mud_model as old
def rollup(plan,held,pending):
    # BTC and the three semiconductors keep their own accounts. The long basket is aggregated only for recall.
    mass=lambda a:np.r_[a[0],sum(a[1:-3]),np.zeros(len(a)-5),a[-3:]]
    return mass(plan),mass(held),mass(pending)
def direction(panel):
    long=panel[:,0];medium=panel[:,10]
    short=np.clip(medium+np.arctanh(np.clip(panel[:,5],-.9999999999,.9999999999)),-1.,1.)
    return long,medium,short
def step(key,b,d,w,ok,old_ok,h,p,ls,first,second,strength=1.):
    valid=ok&(b>1.e-10)
    apply=lambda tag,a,last,amp:old.step(tag,b,d,a,ok,old_ok,h,p,last,amp)
    s2=np.zeros_like(b)
    g=np.where(d<b,np.minimum(w,np.maximum(d,h)),w)
    ideal=d*(sum(w)/sum(d))if sum(d)>1.e-10 else w.copy()
    long,mid,fast=direction(ls)
    # Soft classification is identical across members. The funding test never creates eligibility.
    cushion=np.maximum(0.,np.minimum(long,mid))*np.clip(mid-fast,0.,1.)
    fade=np.maximum(0.,-np.maximum(fast,mid))
    if key=='225TG':
        intermediate,s1,_=apply('222T',w,first,strength)
        y,s2,desired=apply('223G',intermediate,second,strength)
    elif key=='225GT':
        intermediate,s1,_=apply('223G',w,first,strength)
        t,shift,desired=apply('222T',intermediate,second,strength)
        # No incremental release on the same weak coin beyond its allowed headroom.
        room=np.maximum(0.,np.maximum(d,h)-intermediate)
        take=t-intermediate
        ix=(take>1.e-10)&(d<b)
        portion=min(1.,float(np.min(room[ix]/take[ix],initial=1.)))
        y=intermediate+portion*take;s2=shift*portion
        assert abs(y.sum()-intermediate.sum())<1.e-10
    elif key in ('226N','226W'):
        # 226 only varies the recall channel; keep the MS223G mechanism itself unchanged.
        y,s1,desired=apply('223G',w,first,1.)
        intermediate=w
    else:
        origin=w;intermediate=w
        if key=='227P':desired=g+cushion*(w-g)
        elif key=='227F':desired=g+np.where(d<b,0.,-fade*np.maximum(0.,w-h))
        elif key=='228L':
            desired=np.where(d<b,np.minimum(ideal,np.maximum(d,h)),ideal)
        elif key=='228S':
            origin=b
            ratio=d*(b.sum()/d.sum())if d.sum()>1.e-10 else b.copy()
            desired=np.where(d<b,np.minimum(ratio,np.maximum(d,h)),ratio)
            cover=np.where(valid&old_ok,np.minimum(.25*np.minimum(b,h),np.maximum(p,0.)/.52),0.)
            desired=np.minimum(desired,b+cover)
        else:raise KeyError(key)
        if key=='227F':desired=np.maximum(desired,.75*b)
        rel=np.clip(strength*np.divide(desired-origin,b,out=np.zeros_like(b),where=valid),-.25,.25)
        prev=np.where(first*rel>0,np.sign(rel)*np.minimum(abs(first),abs(rel)),0.)
        s1=prev+np.clip(rel-prev,-.10,.05)
        if key=='228S':s1=np.minimum(s1,np.divide(cover,b,out=np.zeros_like(b),where=valid))
        s1=np.where(valid,s1,0.);y=origin+b*s1
    assert (y>=0.).all() and np.array_equal(y>1.e-10,b>1.e-10)
    return y,s1,s2,np.stack([g,ideal,intermediate,desired,cushion,fade],axis=1)