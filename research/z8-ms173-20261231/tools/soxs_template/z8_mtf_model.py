"""MS131–135. Research-only net fill evidence and daily permissions."""
from . import z8_mte_model as mother
from .z8_mte_model import np,dataclass,replace,book_mask,exit_load,base
@dataclass(frozen=True)
class Rule(mother.Proposal):
    safety:str='amount'
    queue:str='clean'
    reduced:bool=True
    source:str='none'
    duration:int=1
    allocation:str='extra'
    trend:bool=False
    temper:bool=False
    fraction:float=.25
    simple:bool=False
    leaner:bool=False

def receipt(previous,snapshot,proof):
    # Convert only overlapping prior sell intent and net inventory reduction.
    if previous is None:return np.zeros(7)
    q,px,goal=previous
    now=snapshot[0]
    left=base.cap.same(q,now)
    sold=np.maximum(0.,abs(q)-left)
    old=q*px
    evidence=np.minimum(sold*px,np.maximum(0.,abs(old)-base.cap.same(old,goal)))
    # A synthetic subscription change on its own does not qualify as a V7 exit.
    evidence[4:]*=((q[4:]*proof)<0)
    evidence[evidence<1.e-11]=0.
    return evidence

class Water:
    def __init__(self):
        self.prev=None;self.px=[];self.notes=[];self.balance=[];self.active=False
    def apply(self,r,snapshot,proof,oldfn,cfg,held,pending,carry,goal,owed,boost,prev,want,stress,net):
        received=receipt(self.prev,snapshot,proof)
        self.px.append(snapshot[1].copy())
        if r.leaner:self.px=self.px[-6:] if r.trend or r.temper else []
        args=(cfg,held,pending,carry,goal,owed,boost,prev,want,stress,net)
        regular,bet,info=mother.approve(r,oldfn,*args)
        out=regular.copy();line=info[3];priorline=line
        netrelease=received.copy()
        if r.source=='coin':netrelease[4:]=0.
        if r.source=='semi':netrelease[:4]=0.
        if r.source=='none':netrelease.fill(0.)
        bank=stress(netrelease,0.) if netrelease.any() else 0.
        self.balance=[(ttl-1,v) for ttl,v in self.balance if ttl>1 and v>1.e-10]
        if r.leaner and r.duration==1:self.balance=[]
        if bank>0:self.balance.append((r.duration,bank))
        room=sum(v for ttl,v in self.balance)
        # Eligibility is fixed by day-level strategy intent, never by a residual fill.
        live=book_mask(prev,want,goal)[4:]
        direction=np.zeros(3)
        if len(self.px)>5 and (r.trend or r.temper):
            direction=np.sign(want[4:])*np.log(self.px[-1][4:]/self.px[-6][4:])
        veto=np.maximum(0.,abs(goal[4:])-abs(regular[4:]))
        repair=live & (direction>0) if r.trend else live
        fresh=abs(goal)-base.cap.same(held,goal)
        fresh[:4]=np.maximum(0.,fresh[:4]-pending[:4])
        fixed=abs(goal)-fresh
        extra=np.maximum(0.,abs(regular)-np.maximum(fixed,abs(goal)/np.maximum(1.,np.repeat(boost,[4,3]))))
        on=room>1.e-10 and r.source!='none'
        frac=r.fraction if r.simple or not self.active else min(.75,2*r.fraction)
        self.active=on
        cut=np.zeros(7);add=np.zeros(7);debit=0.
        if on:
            if r.temper:
                # No forced sales, no use of forecast returns.
                cut[4:]=extra[4:]*(direction<0)*live*frac
            budget=min(room,.025*frac)
            add[4:]=veto*repair*frac
            if add.any():
                add*=min(1.,budget/max(1.e-12,stress(add,0.)))
                if r.allocation=='swap':
                    # Only unissued optional requests from the other core may be replaced.
                    alt=sum(extra[:4])
                    add*=min(1.,alt/max(1.e-12,sum(add)))
                    cut[:4]=extra[:4]*sum(add)/max(alt,1.e-12)
                elif r.allocation=='extra':
                    line=min(.975,line+budget)
                else:raise ValueError(r.allocation)
            if add.any() or cut.any():
                # Solve against the unmodified inventory/old orders and third reservation.
                # Preserve all non-replaced MS129E grants; never activate a prior expired order.
                prior=np.maximum(abs(held),abs(carry));prior[:4]+=pending[:4]
                floor=fixed.copy()
                block=np.maximum(np.where(held[4:]*goal[4:]<0,abs(held[4:]),0.),np.where(carry[4:]*goal[4:]<0,abs(carry[4:]),0.))
                floor[4:]=np.maximum(fixed[4:]+block,abs(net)-fresh[4:])
                basegrant=abs(regular)-cut-fixed
                def pressure(t):return stress(np.maximum(prior,floor+basegrant+add*t)/line,owed)
                t=1.
                if pressure(t)>line:
                    lo,hi=0.,1.
                    for _ in range(20):
                        mid=(lo+hi)*.5
                        if pressure(mid)<=line:lo=mid
                        else:hi=mid
                    t=lo
                if r.allocation=='swap' and t<1:
                    # If the exchange does not fit, do not surrender a viable grant.
                    cut[:4]=0.;add[:]=0.;basegrant=abs(regular)-cut-fixed
                info[2]=pressure(t)
                assert info[2]<=max(info[3],line,stress(np.maximum(prior,floor)/line,owed))+1.e-8
                add*=t
                out=regular+np.sign(goal)*(add-cut)
                bet=np.divide(out[4:],goal[4:],out=np.ones(3),where=abs(goal[4:])>1.e-13)
                info[3]=line
                info[6:8]=[sum(abs(goal[:4])-abs(out[:4])),sum(abs(goal[4:])-abs(out[4:]))]
                info[4]=float(max(info[6:8])>1.e-9)
                if add.any():debit=max(stress(add,0.),line-priorline)
        assert debit<=room+1.e-9
        use=debit
        for i,(ttl,v)in enumerate(self.balance):
            z=min(use,v);self.balance[i]=(ttl,v-z);use-=z
        assert np.max(abs(out)-abs(goal))<1.e-8 and np.min(abs(out)-fixed)>-1.e-8
        assert max(abs(out[:4])-abs(regular[:4]))<=1.e-9 and min(out*goal)>-1.e-8
        assert line<=.975 and max(add[4:]*~live)==0.
        self.notes.append(np.r_[received,bank,room,debit,priorline,line,frac,regular,add,cut,direction,info[2]])
        self.prev=(snapshot[0].copy(),snapshot[1].copy(),out.copy())
        return out,np.clip(bet,0.,1.),info
