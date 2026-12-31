"""One daily allocation and inventory-separate strategy rights. Research only."""
from dataclasses import dataclass,replace
import numpy as np
from . import z8_core_rights as rights
from . import z8_mta_policy as base

@dataclass(frozen=True)
class Model:
    cycle:str='both'
    dynamic:bool=False
    sweep:float=0.
    enhancement:str='vote'
    lean:bool=False
    ceiling:float=.75
    floor:float=.025

def returned(model,prior,deploy,amount):
    # Only uncommitted cash. Do not release any portion of working inventory.
    locked=max(prior,deploy)
    passive=max(0.,amount-locked)
    original=min(passive,max(0.,amount-.5))
    further=max(0.,passive-original-model.floor)
    return original+model.sweep*further

def share(mode,ratios,requests):
    ends=np.asarray(ratios)[::2]
    assert len(ends)==2
    vote=float(np.mean((ends>.5)+.5*(ends==.5)))
    if mode=='vote':return vote
    if mode=='equal':return .5
    if mode=='smooth':return float(ends.mean())
    if mode=='long':return float(ends[-1])
    if vote!=.5:return vote
    gross=float(sum(requests))
    if gross<=1.e-12:return .5
    if mode=='demand':return float(requests[0]/gross)
    assert mode=='balance'
    return float(requests[1]/gross)

def priority(prev,request):
    # No access to account, executed amount, unfilled balance or age.
    return np.asarray([rights.Leg(str(j),p).continues(q) for j,(p,q) in enumerate(zip(prev,request))],bool)

def book_mask(prev,request,goal):
    return priority(prev,request)&(request*goal>0)

def exit_load(held,carry,goal):
    reduce=lambda q:np.maximum(0.,abs(q)-base.cap.same(q,goal))
    return np.maximum(reduce(held),reduce(carry))
