"""Causal alternatives to the approval layer, derived only from completed daily bars."""
import math,inspect
import numpy as np
from types import FunctionType
from . import z8_jms93_core as base
def bind(fn,**kw):return FunctionType(fn.__code__,dict(fn.__globals__,**kw),fn.__name__,fn.__defaults__,fn.__closure__)
def decision(dates,regime,btc,features,opens,*,release='base',pooling=0.,n=0,gear=False):
    """Request and admission state is per instrument; BTC, initial protection and stops are retained."""
    class Recovery(base.Bottom):
        def update(self,q,opt):
            old=self.units
            super().update(q,opt)
            if old and old==self.units and self.phase==0 and q['direction']>0:
                if release=='up' or release=='relative' and q['rel']>=.5 or release=='trend' and q['above']:
                    self.units-=1
            return 1.-self.units/8
    class Request(base.Request):
        __init__=bind(base.Request.__init__,Bottom=Recovery)
        next=bind(base.Request.next,Bottom=Recovery)
    class Alloc:
        def __init__(self,length):
            self.slack=0.
            self.bias=np.zeros(length)
        def budget(self,original,pool,own,step):
            # Only unused capacity caused by dilution can be restored. An incumbent cut is never undone.
            head=max(0.,math.fsum(sorted(pool[list(own)])[-2:])-original)
            target=pooling*head
            self.slack=min(target,self.slack+step) if original>0 else 0.
            return original+self.slack
        def tilt(self,w,own,ceiling):
            if not n:return w
            active=np.flatnonzero(w>1.e-12)
            self.bias[w<=1.e-12]=0.
            if len(active)<2:
                self.bias[:]=0.;return w
            risk=np.log([max(own[k]['up'+str(n)],1.e-8)for k in active])
            diff=np.clip(risk-np.average(risk,weights=w[active]),-.5,.5)
            old=self.bias[active]
            desired=np.zeros_like(w);desired[active]=w[active]*(old+np.clip(diff-old,-.125,.125))
            sell=np.minimum(w,np.maximum(-desired,0.))
            buy=np.minimum(np.maximum(ceiling-w,0.),np.maximum(desired,0.))
            step=min(sum(buy),sum(sell))
            move=step*(buy/max(1.e-15,sum(buy))-sell/max(1.e-15,sum(sell)))
            self.bias=np.divide(move,w,out=np.zeros_like(w),where=w>1.e-12)
            out=w+move
            assert abs(sum(out)-sum(w))<1.e-9 and min(out)>=-1.e-10 and max(out-ceiling)<1.e-9
            return np.maximum(out,0.)
    if len(features)==0:
        # Empty eligible basket retains the original standalone BTC regime.
        return ((d,w[:1])for d,w in decision(dates,regime,btc,[{}],['9999-12-31'],release=release,pooling=pooling,n=n,gear=gear))
    src=inspect.getsource(base.decision)
    def edit(tag,replacement):
        nonlocal src
        assert src.count(tag)==1,tag
        src=src.replace(tag,replacement)
    edit('    ref=np.zeros(n);','    alloc=Allocation(n)\n    ref=np.zeros(n);')
    edit("        single=mode==", "        budget=alloc.budget(budget,pool,own,limit/16)\n        single=mode==")
    edit("        yield d,np.r_[unit,alt]","        alt=alloc.tilt(alt,own,bid*factor)\n        yield d,np.r_[unit,alt]")
    scope=dict(vars(base),Request=Request,Allocation=Alloc)
    exec(compile(src,'<member-symmetric transition>','exec'),scope)
    return scope['decision'](dates,regime,btc,features,opens,dict(clip=True,gearOnly=gear))

def fading(nav,kind,fast=3,cap=.25):
    """V7 trailing signed path efficiency. Two-day decisions are never taken inside a session."""
    r=np.diff(np.log(nav))
    out=np.zeros(len(nav));memory=0.
    for i in range(20,len(nav)):
        def eff(v):return float(sum(v)/max(1.e-12,sum(abs(v))))
        slow=max(0.,eff(r[i-20:i]));recent=eff(r[i-fast:i])
        if kind=='turn':strength=min(1.,max(0.,slow-recent))*(1.-abs(recent))
        elif kind=='fade':strength=min(1.,max(0.,slow-recent))
        else:strength=0.
        target=cap*slow*strength
        # Same 1/16 and 1/8 increments as the R recovery ladder.
        memory+=float(np.clip(target-memory,-.125,.0625))
        out[i]=memory
    return out
