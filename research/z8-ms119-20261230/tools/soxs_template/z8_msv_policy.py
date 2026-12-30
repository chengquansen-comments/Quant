"""Pressure permission only. No prices from the upcoming session or settlement inputs."""
from dataclasses import dataclass
import numpy as np
@dataclass(frozen=True)
class GateRule:
    order:str='off'
    ceiling:float=.90
    restore:bool=False
    reserve:bool=False
    trim:bool=False
    release:bool=False
def retained(held,goal):
    return np.where(held*goal>0,np.minimum(abs(held),abs(goal)),0.)
def permission(cfg,held,pending,carry,goal,owed,boost,memory,stress):
    same=retained(held,goal)
    add=np.maximum(0.,abs(goal)-same)
    add[:4]=np.maximum(0.,add[:4]-pending[:4])
    same=abs(goal)-add
    hold=np.maximum(abs(held),abs(carry));hold[:4]+=pending[:4]
    v=held[4:];b=carry[4:];prior=hold[4:]
    q0=stress(hold,owed)
    def envelope(buy):
        # Same-direction old obligations remain fully reserved until observed termination.
        chosen=same+buy
        z=goal[4:]
        bid=np.maximum(np.maximum(abs(v),chosen[4:])+np.where(v*z<0,np.minimum(abs(v),chosen[4:]),0.),
                       np.maximum(abs(b),chosen[4:])+np.where(b*z<0,np.minimum(abs(b),chosen[4:]),0.))
        return np.r_[np.maximum(hold[:4],chosen[:4]),bid]
    onlyV=np.r_[np.zeros(4),add[4:]]
    before=stress(envelope(onlyV),owed)
    line=cfg.ceiling
    debt=np.maximum(0.,hold-abs(goal))
    if cfg.reserve:line=max(.80,line-max(0.,q0-stress(hold-debt,owed)))
    buy=add.copy();reduced=np.zeros(7);cut=False
    if cfg.order!='off':
        def allocate(start,amount,cap):
            if not np.any(amount>1.e-10)or stress(envelope(start+amount),owed)<=max(q0,cap)+1.e-10:return amount
            lo,hi=0.,1.
            for _ in range(20):
                t=(lo+hi)*.5
                if stress(envelope(start+t*amount),owed)<=cap:lo=t
                else:hi=t
            return amount*lo
        empty=np.zeros(7)
        if cfg.order=='semi':
            buy[4:]=allocate(empty,onlyV,line)[4:]
        elif cfg.order=='coin':
            first=allocate(empty,np.r_[add[:4],np.zeros(3)],.80)
            buy=first+allocate(first,onlyV,line)
        elif cfg.order=='core':
            principal=np.minimum(add,np.maximum(0.,abs(goal)/np.repeat(np.maximum(boost,1.),[4,3])-same))
            x=allocate(empty,principal,line)
            premium=add-principal
            chunk=allocate(x,premium,line)
            if cfg.restore and memory[1]:
                start=stress(envelope(x),owed)
                chunk=allocate(x,chunk,min(line,start+(.025 if memory[1]==1 else .05)))
            memory[1]=(2 if memory[1] and sum(chunk)>1.e-10 else 1)if max(premium-chunk)>1.e-9 or max(principal-x)>1.e-9 else 0
            buy=x+chunk
        else:
            assert cfg.order=='joint'
            buy=allocate(empty,add,line)
        cut=max(add-buy)>1.e-9
        # Even when reducing stored risk never count the requested sale as settled.
        if cfg.trim and q0>line+1.e-10:
            mass=retained(held,goal)
            need=min(.05 if memory[0]else .025,q0-line)
            contribution=max(0.,q0-stress(np.maximum(0.,hold-mass),owed))
            reduced=mass*min(1.,need/max(contribution,1.e-12))
            memory[0]=int(reduced.sum()>1.e-10)
        else:memory[0]=0
    reject=add-buy
    out=goal-np.sign(goal)*(reject+reduced)
    out[np.abs(out)<1.e-13]=0.
    if not np.any(reject+reduced):out=goal.copy()
    factors=np.divide(out[4:],goal[4:],out=np.ones(3),where=abs(goal[4:])>1.e-13)
    assert min(factors)>=-1.e-10 and max(factors)<=1.+1.e-10
    assert min(out*goal)>-1.e-9 and max(abs(out)-abs(goal))<1.e-9
    charged=buy if cfg.order!='semi'else np.r_[np.zeros(4),buy[4:]]
    used=stress(envelope(charged),owed)
    if cfg.order!='off':assert used<=max(q0,line)+1.e-8,(used,q0,line)
    return out,np.clip(factors,0.,1.),np.r_[q0,before,used,line,float(cut),sum(debt),sum(reject[:4]),sum(reject[4:]),sum(reduced),memory,boost,owed]
