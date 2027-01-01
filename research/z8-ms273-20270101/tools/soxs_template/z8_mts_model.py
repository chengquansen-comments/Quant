"""Conditional extension of MS177C. No IO, no order logic."""
from dataclasses import dataclass
import numpy as np
from .z8_mtr_model import LimitR

@dataclass(frozen=True)
class LimitS(LimitR):
    rule:str=''

groups=[['184E','184B'],['185M','185EM'],['186F','186EF','186A'],['187S','187L','187D']]
modes=['E','B','M','EM','F','EF','EFM','ES','EL','EFD']
family={k:LimitS(mode='exit',cap=.25 if k=='185M' else .45,rule=t)for k,t in zip(sum(groups,[]),modes)}
def energy(z,ds):
    ix=np.array([z['sessions'].index(q)for q in ds]);ix[0]-=int(ds[0]==z['dates'][0])
    assert min(ix)>=252
    logs=np.diff(np.log(np.asarray(z['marks'])[:,:,0]),axis=0)
    def side(n):
        r=np.lib.stride_tricks.sliding_window_view(logs,n,axis=0)[ix-n]
        v=r.sum(2)/np.maximum(np.sqrt((r*r).sum(2)),1.e-12)
        return v
    return np.stack([side(n)for n in (21,63,252)],axis=1)

def room(common,carry,pos,pend,net,owed,reserve,baseline,price):
    # Combine the known same-side holdings before adding unsigned pending claims.
    nominal=common*(1.-reserve)*np.repeat(baseline,[4,3])
    fixed=np.maximum(abs(carry),abs(pos))
    fixed[4:]=np.maximum(fixed[4:],abs(net))
    fixed+=pend
    # Assume each reversal opens first. No favourable netting.
    conflict=(nominal*pos<0.)|(nominal*carry<0.)
    conflict[4:]|=nominal[4:]*net<0.
    # A pending amount without a direction cannot be credited.
    booked=np.maximum(fixed,abs(nominal)+pend)
    booked[conflict]=(fixed+abs(nominal))[conflict]
    q=price(booked,owed)
    return max(0.,1.-q/.85),q

def permit(spec,r,trend,baseline,avail):
    code=spec.rule
    if not code or (r[0]-.5)*(r[2]-.5)<=0.:return baseline,[0.,0.,0.,0.,0.]
    j=int(r[0]<.5)
    if baseline[j]<1.25-1.e-9:return baseline,[0.,0.,0.,0.,0.]
    fast,mid,slow=trend[:,j]
    weak=min(mid,slow)
    power=max(0.,weak)
    strength=1.
    if 'F'in code:strength=power/(1.+power)
    if 'S'in code:strength=max(0.,mid)/(1.+max(0.,mid))
    if 'L'in code:strength=2.*min(abs(r[0]-.5),abs(r[2]-.5))
    dec=1.
    if 'M'in code:dec=float(np.clip(1.+fast-max(0.,mid),0.,1.))
    if 'D'in code:dec=float(np.clip(1.+weak,0.,1.))
    space=avail if 'E'in code else 1.
    if code=='B':inc=.15+(spec.cap-.15)*avail
    elif code=='M':inc=.15+(spec.cap-.15)*dec
    else:inc=.15+(.10+(spec.cap-.25)*space*strength)*dec
    target=baseline.copy()
    target[j]=1.+inc
    return target,[j+1.,strength,dec,inc,inc-.25]
