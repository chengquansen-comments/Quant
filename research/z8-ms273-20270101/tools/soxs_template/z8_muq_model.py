"""Pure MS271E specializations. No inventory can confer signal eligibility."""
import numpy as np
from collections import deque
class Memory:
    def __init__(self,n):
        self.trend=np.zeros(n)
        self.concede=np.zeros(n)
        self.discount=np.zeros(n)
        self.lock=np.zeros(n)
        self.sold=np.zeros(n)
        self.tilt=0.
        self.returned=False
        self.recalled=False
        self.boost=0.
        self.used=0.
        self.credit=deque(maxlen=5)
        self.pnl=deque(maxlen=22)
        self.down=deque(maxlen=5)
def tilt(proposal,base,vote,mean,old):
    # MS234A does not read the optional reserve branch, even on a large price shock.
    gross=sum(proposal)
    if gross<=1.e-10 or sum(base)<=1.e-10:return proposal.copy(),0.
    aim=.1*np.clip(vote-mean,-1.,1.)
    step=.05 if old*aim>0. else .025
    cur=old+float(np.clip(aim-old,-step,step))
    if cur*aim<0.:cur=0.
    return proposal*(gross*(1.+cur)/gross),cur
def concede(b,d,w,valid,held,previous):
    # This branch can only subtract. As in the old rule all legs take the same step fraction.
    live=valid&(b>1.e-10)
    target=np.where(d<b,np.minimum(w,np.maximum(d,held)),w)
    goal=np.maximum(-.25,np.divide(target-w,b,out=np.zeros_like(b),where=live))
    keep=np.maximum(goal,np.minimum(0.,previous))
    change=goal-keep
    delta=keep+min(1.,.1/max(float(np.max(-change,initial=0.)),1.e-12))*change
    delta=np.where(live,delta,0.)
    return w+b*delta,delta
def features(tag,panel,eff):
    # Only four columns of the former 14-field feature panel enter the original WF expansion.
    mid=eff[:,1] if tag=='275U' else panel[:,10]
    if tag in ('275F','275U'):fast=eff[:,0]
    else:fast=np.clip(mid+np.arctanh(np.clip(panel[:,5],-.9999999999,.9999999999)),-1.,1.)
    return (panel[:,0]+mid+panel[:,11])/3.,np.maximum(0.,np.minimum(mid,fast))
def allocation(b,valid,old,held,pnl,trend,strength):
    slope,confirm=strength
    live=valid&(b>1.e-10)
    buffer=.25*np.maximum(0.,-slope)
    profit=np.minimum(.25*confirm*np.minimum(b,held),np.maximum(0.,pnl)/.52)
    rate=np.divide(profit,b,out=np.zeros_like(b),where=live&old)
    shift=np.clip(trend+np.clip(rate-buffer-trend,-.10,.05),-.25,.25)
    shift=np.where(live,np.minimum(shift,rate),0.)
    return b*(1.+shift),shift
def factors(eff):
    # Reuse the same signed samples in breadth, profit fatigue and sale permission.
    signs=np.sign(eff)
    slow=.5*(np.maximum(0.,eff[:,1])+np.maximum(0.,eff[:,2]))
    fade=np.minimum(1.,2.*np.minimum(slow,np.maximum(0.,slow-eff[:,0])))
    return signs,fade
def retreat(held,peak,pnl,diag,fade):
    numerator=np.maximum(0.,peak-np.maximum(0.,pnl))
    denom=np.maximum(1.e-12,peak+held*np.sqrt(np.maximum(0.,diag)))
    return np.where((peak>1.e-10)&(held>1.e-10),np.minimum(1.,numerator/denom)*fade,0.)
