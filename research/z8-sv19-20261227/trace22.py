"""Replay exact long-sleeve state at maintenance thresholds on frozen versions."""
from room import *
import room
def audit(c,k):
    lines=[];ids={}
    class Inspect(room.runner.__globals__['Size']):
        def long(self,bundle):
            original=super().long(bundle)
            def trace(day,d,cash,qty,asset,last,targets,market,execution,fee,residual):
                if id(targets)not in ids:ids[id(targets)]=(len(ids),targets)
                args=(day,d,cash,qty,asset,last,targets,market,execution,fee,residual)
                request=original(*args)
                if d and d>=main_day:
                    before=bundle['previous'].get(d)
                    state,target,weight,tol=targets[d]
                    same=bool(asset and target==asset and before in targets and targets[before][:3]==targets[d][:3])
                    gap=(last['nav']*weight/last['close_mark']-qty)if same else 0.
                    frac=gap*last['close_mark']/last['nav'] if same else 0.
                    lines.append(dict(cost=c,key=k,leg=ids[id(targets)][0],signal=d,day=day,asset=asset or '',
                      qty=qty,nav=last['nav'],gap=gap,tolerance=tol,ratio=frac,same=int(same),pending=int(bool(residual)),
                      order=request[1]if request else 0.))
                return request
            return trace
    probe=Inspect(c,k,'normal',None)
    res,_,_=probe.build()(a.bundle,a.inputs[c])
    with np.load(single/'parts'/(c+'_'+k.split('@')[0]+'_normal.npz'))as z:
        np.testing.assert_allclose(z['x'][:,0],[t['nav']for t in res[0]['ledger']][-len(z['x']):],rtol=1e-11)
    return lines
if __name__=='__main__':
    room.boot()
    q=[]
    for c in costs:
        for k in (K,pair,*near):q.extend(audit(c,k))
    save(D,'orders22',q)
    print('records',len(q))
