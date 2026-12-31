"""MS126–130. Pure closed-day approvals. No calendar or symbol exceptions."""
from dataclasses import dataclass,replace
import numpy as np
from .z8_mtd_model import Model,share,book_mask,priority,exit_load,rights,base

@dataclass(frozen=True)
class Proposal(Model):
    sweep:float=1.
    enhancement:str='demand'
    lean:bool=True
    safety:str='off'
    queue:str='both'
    overlap:bool=False
    reduced:bool=False
    max_hold:float=.025
    credit:float=1.

def budget(mode,r,gross):
    # Only use the two pre-existing inverse-volatility votes and current authorizations.
    p=share('demand',r,gross)
    endpoints=r[::2]
    split=float(np.mean((endpoints>.5)+.5*(endpoints==.5)))==.5
    if mode=='root' and split:
        s=np.sqrt(gross)
        p=float(s[0]/s.sum()) if s.sum()>0 else .5
    w=np.array([p,1-p])
    if mode=='neutral' and split:
        m=w@gross
        if m>0:w*=min(1.,.5*gross.sum()/m)
    assert min(w)>=0 and w.sum()<=1.00000001
    return w

def envelope(x,held,pending,carry,goal,net,boost,stress):
    old=np.maximum(abs(held),abs(carry))
    old[:4]+=pending[:4]
    inc=abs(goal)-base.cap.same(held,goal)
    inc[:4]=np.maximum(0.,inc[:4]-pending[:4])
    fixed=abs(goal)-inc
    due=exit_load(held,carry,goal)
    if x.safety=='off':return goal,0.,due,inc,inc,0.
    # Reconcile existing unpaid claims; never include unconfirmed sale proceeds.
    due=due.copy()
    amount=stress(due,0.) if due.sum()>1.e-12 else 0.
    load=amount
    if x.safety=='ratio':
        pressure=stress(inc,0.) if inc.sum()>1.e-12 else 0.
        load=x.max_hold*amount/max(amount+pressure,1.e-12)
    elif x.safety!='amount':raise ValueError(x.safety)
    heldout=min(x.max_hold,x.credit*load)
    adjusted=goal
    allowed=inc
    if x.overlap and amount>0:
        b=np.maximum(1.,np.repeat(np.asarray(boost),[4,3]))
        optional=inc-np.clip(abs(goal)/b-fixed,0.,inc)
        allowed=inc.copy()
        for section in [slice(0,4),slice(4,7)]:
            debt=due[section].sum()
            allowed[section]-=optional[section]*debt/max(1.e-12,debt+inc[section].sum())
        adjusted=goal-np.sign(goal)*(inc-allowed)
    return adjusted,heldout,due,inc,allowed,amount

def changes(x,prev,request,goal,due):
    if x.queue=='both':return book_mask(prev,request,goal)
    if x.queue=='clean':
        # Unsettled debt affects the queue only; never change membership.
        mask=book_mask(prev,request,goal)
        flags=np.array([due[:4].sum(),due[4:].sum()])<=1.e-10
        return mask & np.repeat(flags,[4,3]) if flags.sum()==1 else mask
    assert x.queue in ('organic','proportional')
    return np.ones(7,bool)

def compact(cfg,held,pending,carry,goal,owed,boost,mask,stress,net,queue):
    # Keep MS109b's envelope, solving only the active grant stages.
    prior=np.maximum(abs(held),abs(carry));prior[:4]+=pending[:4]
    inc=abs(goal)-base.cap.same(held,goal)
    inc[:4]=np.maximum(0.,inc[:4]-pending[:4])
    fixed=abs(goal)-inc
    blocked=np.maximum(np.where(held[4:]*goal[4:]<0,abs(held[4:]),0.),np.where(carry[4:]*goal[4:]<0,abs(carry[4:]),0.))
    floor=fixed.copy()
    floor[4:]=np.maximum(fixed[4:]+blocked,abs(net)-inc[4:])
    line=cfg.ceiling
    def pressure(delta):return stress(np.maximum(prior,floor+delta)/line,owed)
    initial=stress(prior,owed);committed=pressure(0.)
    grant=inc.copy()
    if pressure(inc)>line+1.e-10 and inc.max()>1.e-10:
        grant[:]=0.
        if committed<line-1.e-10:
            if queue=='proportional':groups=(inc,)
            else:
                org=np.clip(abs(goal)/np.maximum(1.,np.repeat(np.asarray(boost),[4,3]))-fixed,0.,inc)
                first=org if queue=='organic'else np.where(mask,org,0.)
                groups=(first,inc-first)
            for g in groups:
                if not np.any(g>0.):continue
                if pressure(grant+g)<=line:grant+=g;continue
                lo,hi=0.,1.
                for _ in range(20):
                    mid=(lo+hi)*.5
                    if pressure(grant+g*mid)<=line:lo=mid
                    else:hi=mid
                grant+=lo*g;break
    rejected=inc-grant
    out=goal.copy()
    if rejected.max()>0:
        out-=np.sign(goal)*rejected
        out[abs(out)<1.e-13]=0.
    ratios=np.divide(out[4:],goal[4:],out=np.ones(3),where=abs(goal[4:])>1.e-13)
    used=pressure(grant)
    assert used<=max(line,committed)+1.e-8 and min(abs(out)-fixed)>-1.e-9
    trace=np.r_[initial,pressure(np.r_[np.zeros(4),inc[4:]]),used,line,float(max(rejected)>1.e-9),
        sum(np.maximum(0.,prior-abs(goal))),sum(rejected[:4]),sum(rejected[4:]),0.,0.,0.,boost,owed]
    return out,np.clip(ratios,0.,1.),trace

def approve(x,oldfn,cfg,held,pending,carry,goal,owed,boost,prev,request,stress,net):
    assert cfg.buffer and cfg.tier=='both' and cfg.ceiling==.975
    adj,heldout,due,inc,allowed,amount=envelope(x,held,pending,carry,goal,net,boost,stress)
    params=replace(cfg,ceiling=cfg.ceiling-heldout)
    mask=changes(x,prev,request,adj,due)
    args=params,held,pending,carry,adj,owed,boost,mask,stress,net-(goal[4:]-adj[4:])
    out,_,trace=compact(*args,x.queue) if x.reduced else oldfn(*args)
    ratios=np.divide(out[4:],goal[4:],out=np.ones(3),where=abs(goal[4:])>1.e-13)
    assert np.min(abs(out)-(abs(goal)-inc))>=-1.e-9 and np.max(abs(out)-abs(goal))<1.e-8
    assert np.min(out*goal)>=-1.e-10
    trace[6]+=sum(inc[:4]-allowed[:4]);trace[7]+=sum(inc[4:]-allowed[4:])
    trace[4]=float(trace[6]+trace[7]>1.e-9)
    trace[8:11]=[sum(due),sum(inc),sum(inc-allowed)]
    return out,np.clip(ratios,0.,1.),trace
