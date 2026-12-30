"""MS26+ daily risk policy. Pure arithmetic; no data access. Inputs in account equity units."""
from dataclasses import dataclass
import numpy as np

@dataclass(frozen=True)
class Rule:
    exit: str = 'none'
    budget: str = 'original'
    horizon: int = 5
    mix: float = .5
    core: str = 'both'

def overlap(a,b):
    return np.where(a*b>0,np.minimum(abs(a),abs(b)),0.)

def totals(a):
    return np.array([sum(a[:4]),sum(a[4:])])

def fresh(plan,previous,held,pending):
    if previous is None:return np.zeros_like(plan)
    growth=abs(plan)-overlap(plan,previous)
    missing=np.maximum(0.,abs(plan)-overlap(plan,held))
    return np.maximum(0.,np.minimum(growth,missing)-np.maximum(0.,pending))

class Demand:
    def __init__(self,shock):
        self.shock=np.asarray(shock)
        self.prior=None
        self.history=[]
        self.last_sale=False

    def observe(self,plan,held,pending,rule):
        x=fresh(plan,self.prior,held,pending)
        self.prior=plan.copy()
        uncovered=np.sign(plan)*np.maximum(0.,abs(plan)-overlap(plan,held)-pending)
        self.history=[np.sign(plan)*overlap(v,uncovered)for v in self.history[-4:]]
        self.history.append(np.sign(plan)*x)
        bank=[]
        for i,v in enumerate(reversed(self.history[-rule.horizon:])):
            # A canceled or reversed request cannot retain a recovery claim.
            mass=overlap(plan,v)
            bank.append(mass*(1.-i/rule.horizon))
        self.growth=totals(x)
        self.gap=totals(np.maximum(0.,abs(plan)-overlap(plan,held)-pending))
        self.risk=totals(abs(plan)*self.shock)
        residual=np.maximum(0.,abs(plan)-overlap(plan,held)-pending)
        # Use the strongest outstanding observation on each leg, not repeated daily sums.
        demand=np.minimum(residual,np.max(bank,axis=0))
        if rule.core=='crypto':demand[4:]=0.
        if rule.core=='v7':demand[:4]=0.
        self.open=totals(demand)
        self.urgent=totals(demand*self.shock)
        self.eligible=float(self.open.sum())
        self.rule=rule
        return demand

    def release(self,goal,held,cap):
        q=self.rule
        cash=0.;stop=0.;sale=0.;x=goal.copy()
        if q.exit!='none'and self.eligible>1.e-10:
            debt=self.eligible
            if q.exit in ('pause','free','cut'):
                need=np.maximum(0.,x-held)
                f=min(1.,debt/max(sum(need),1.e-12))
                stop=f*sum(need)
                x-=f*need
            if q.exit=='cut':
                # Pay only the missing portion; reductions required by MS02 count first.
                released=max(0.,cap-sum(x))
                already=max(0.,sum(held)-sum(x))
                room=max(0.,debt-max(released,already))
                kept=np.minimum(held,x)
                sale=min(room,.05 if self.last_sale else .025,sum(kept))
                if sale>0.:x-=kept*(sale/sum(kept))
            if q.exit in ('cash','free','cut'):cash=debt
        self.last_sale=sale>1.e-10
        self.stop=stop;self.sale=sale;self.cash=cash
        assert np.all(x>=-1.e-10)and np.all(x<=goal+1.e-10)
        return np.maximum(0.,x)

    def split(self,desired):
        inc=desired-1.;total=float(inc.sum())
        self.before=inc.copy();after=inc.copy()
        q=self.rule
        if total>1.e-10 and q.budget!='original' and (q.budget=='equal' or self.eligible>1.e-10):
            assert min(inc)>=-1.e-10 and total<=.15+1.e-10
            weight=np.ones(2) if q.budget=='equal'else np.divide(self.urgent,self.risk,out=np.zeros(2),where=self.risk>1.e-12)
            if sum(weight)>0:
                after=(1.-q.mix)*inc+q.mix*total*weight/weight.sum()
                if q.budget=='capped'and after@self.risk>inc@self.risk:
                    after*=max(0.,inc@self.risk)/max(after@self.risk,1.e-14)
        assert min(after)>=-1.e-10 and sum(after)<=total+1.e-10
        self.after=after.copy()
        return desired if np.array_equal(after,inc)else 1.+after
