"""MS154-157. No I/O. Per-gauge daily adjustments to existing orders only."""
from dataclasses import dataclass,replace
@dataclass(frozen=True)
class Rule:
    refill:str='keep'
    restart:str='keep'
    attack:str='keep'
    amount:float=1.
    compact:bool=False

def stage(n,parent):
    if n==0:return {'154G':Rule(refill='giveback'),'154M':Rule(refill='weak')}
    if n==1:return {'155R':replace(parent,restart='weak'),'155S':replace(parent,restart='all')}
    if n==2:return {'156T':replace(parent,attack='two'),'156Q':replace(parent,attack='trend')}
    assert n==3
    return {'157E':replace(parent,compact=True),
            '157S':replace(parent,refill='weak' if parent.refill!='keep'else 'keep',
                    restart='weak'if parent.restart!='keep'else 'keep',attack='keep',compact=True),
            '157O':replace(parent,restart='keep',attack='keep',compact=True)}
class Short:
    def __init__(self):
        self.units=0.;self.basis=0.;self.best=0.;self.marks=[];self.previous=None
    def update(self,q,fill,executed,px):
        assert abs(self.units+executed-q)<1.e-7*max(1.,q)
        if executed>0:
            assert fill>0 and q>0
            self.basis=(self.units*self.basis+fill)/q
            self.best=min(px,self.basis)
        if q<=1.e-14:self.basis=0.;self.best=0.
        elif self.basis:self.best=min(self.best,px)
        self.units=q
        self.marks.append(px);self.marks=self.marks[-6:]
    def decide(self,model,i,restart,proposed,px,nav):
        # Inputs are complete at this close. Never alter a pending remainder or exit.
        weak=len(self.marks)==6 and self.marks[-1]>=self.marks[0]
        policy=model.restart if restart else model.refill
        if not self.units:profit=0.
        else:profit=1.-px/self.basis
        pull=0. if not self.units else min(1.,max(0.,(px-self.best)/max(self.basis-self.best,1.e-15)))
        if self.units and profit<=0:pull=1.
        if model.compact:
            strength={'keep':0.,'weak':float(weak),'all':1.,'giveback':pull}[policy]
        else:
            if policy=='keep':strength=0.
            elif policy=='weak':strength=float(weak)
            elif policy=='giveback':strength=pull
            elif policy=='all':strength=1.
            else:raise ValueError(policy)
        again=self.previous is not None and self.previous[0]>=i-5 and self.previous[1]==restart
        trim=strength*model.amount*min(.10*proposed,.025*nav/px)*(2 if again else 1)
        self.previous=(i,restart)if trim>1.e-12 else None
        assert 0<=trim<proposed
        return proposed-trim,profit,pull,weak,again
def boost(model,initial,yesterday,facts):
    if initial<=1. or model.attack=='keep':return initial
    if model.attack=='two':ready=yesterday>1.
    elif model.attack=='trend':ready=facts['above20']and facts['rising20']
    else:raise ValueError(model.attack)
    return initial if ready else 1.+(initial-1.)*.5
