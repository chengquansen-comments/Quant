"""Independent compact execution of the selected closing rule. Same economic ID."""
from .z8_mtk_fit_r2 import *
compactdir=home/'04b-parity'
def minimal(r):
    use=set([r.refill,r.restart])
    class State:
        def __init__(self):
            self.last=None
            if 'giveback'in use:self.basis=0.;self.low=0.;self.units=0.
            if 'weak'in use:self.marks=[]
        def update(self,q,fill,executed,px):
            if 'weak'in use:self.marks=(self.marks+[px])[-6:]
            if 'giveback'in use:
                if executed>0:
                    self.basis=(self.units*self.basis+fill)/q
                    self.low=min(px,self.basis)
                if q<=1.e-14:self.low=self.basis=0.
                elif self.basis:self.low=min(self.low,px)
                self.units=q
        def decide(self,model,i,restart,proposed,px,nav):
            policy=r.restart if restart else r.refill
            if policy=='keep':self.last=None;return proposed,0.,0.,False,False
            if policy=='all':amount=1.
            if policy=='weak':amount=float(len(self.marks)==6 and px>=self.marks[0])
            if policy=='giveback':
                amount=0. if not self.units else 1. if px>=self.basis else min(1.,max(0.,(px-self.low)/max(self.basis-self.low,1.e-15)))
            repeated=self.last is not None and self.last[0]>=i-5 and self.last[1]==restart
            change=amount*r.amount*min(.10*proposed,.025*nav/px)*(2 if repeated else 1)
            self.last=(i,restart) if change>1.e-12 else None
            return proposed-change,0.,0.,False,repeated
    return State
def run():
    if check(compactdir):return
    assert check(dirs[-1]);k=lead();rule=keyrule(k);state=minimal(rule)
    freeze(compactdir,'157-implementation',[plan,dirs[-1]],dict(key=k,version=ids4[k],scope='对选定版本作无损实现验证，不再筛选或重复计票。只保留有效分支需要的成本/低价或五日记忆。',fields=sorted(vars(state()))))
    try:
        records=[]
        for c in costs:
            x=sleeve(locator[k],c,k)
            with patch.object(build,'Short',state):
                y,requests,over,orders=build.inside(c,[rule]*1300)
            for field in x:np.testing.assert_array_equal(x[field],y[field],err_msg=field)
            old=table(locator[k],c+'-'+k+'-short');assert len(old)==len(requests)
            for v,q in zip(old,requests):
                assert (v['day'],v['gauge'],float(v['approved']))==(q['day'],q['gauge'],q['approved'])
            old=table(locator[k],c+'-'+k+'-executed')
            assert len(old)==len(orders)
            for v,q in zip(old,orders):
                assert all(v[field]==str(q[field])for field in v)
            records.append(dict(cost=c,key=k,slots='|'.join(sorted(vars(state()))),closes=len(x['x']),fills=len(orders),checks=len(requests),fields=len(y),maxDiff=0))
        save(compactdir,'same',records);end(compactdir,'两成本按冻结决策重演，保留同一经济版本。',selected=k)
    except Exception as e:failed(compactdir,e);raise
if __name__=='__main__':run()
