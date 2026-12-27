"""Pre-test opportunity inventory. No new orders or hypothetical returns."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
UP=D.with_name('z8-sv13-20261227')
sys.path.insert(0,str(UP))
from model import *
def observe():
    parent.initialize()
    arr=[];idx={}
    for cost in costs:
        class Traced(Candidate):
            def long(self,bundle):
                base=eng.planned_retry(bundle)
                def visit(day,previous,cash,quantity,asset,last,targets,market,execution,fee,residual):
                    origin=base(day,previous,cash,quantity,asset,last,targets,market,execution,fee,residual)
                    if previous:
                        if id(targets)not in idx:idx[id(targets)]=(len(idx),targets)
                        full=eng.v5.limit.long_leg.retry(day,previous,cash,quantity,asset,last,targets,market,execution,fee,residual)
                        regular=eligible(full,quantity,asset,residual,previous,targets,bundle)
                        action='none'
                        if regular:action=('trim'if full[1]*quantity<0 else ('add' if origin else 'defer'))
                        arr.append(dict(cost=cost,leg=idx[id(targets)][0],day=day,d=previous,asset=asset or '',state=last['state'],
                          nav=last['nav'],mark=last['close_mark'],shares=quantity,order=full[1]if full else 0.,active=bool(origin),outstanding=bool(residual),action=action))
                    return origin
                return visit
        obj=Traced(cost,B,'normal',None)
        out,_,_=obj.build()(a.bundle,a.inputs[cost])
        with np.load(single/'parts'/(cost+'_earthMetal_normal.npz'))as z:
            np.testing.assert_allclose(z['x'][:,0],[q['nav']for q in out[0]['ledger']][-len(z['x']):],rtol=1e-11)
    return arr
if __name__=='__main__':
    arr=observe()
    write_frozen(D/'opportunities.json',arr)
    print(len(arr),Counter((q['cost'],q['leg'],q['action'])for q in arr))

