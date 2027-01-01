"""Finite independent-block bounds on realized streams. Never feeds a strategy or an order."""
import numpy as np
from math import inf,sqrt,log
def blocks(l,h,size,events):
    if size:
        return [(i,min(i+size,h))for i in range(l,h,size)]
    return [(max(l,a),min(h,b))for a,b in events if a<h and b>l]
def envelope(paths):
    # Each block already includes the initial mark. State is incoming peak divided by current NAV.
    rows=[]
    for p in paths:
        v=p/p[:,0:1]
        hi=np.maximum.accumulate(v,axis=1)
        rows.append(list(zip(v.max(1),v.min(1),v[:,-1],np.max(1.-v/hi,axis=1))))
    def best(limit):
        states=[(1.,0.)]
        for row in rows:
            nxt=[]
            for prev,gain in states:
                for peak,low,end,worst in row:
                    if max(worst,1.-low/prev)<=limit+1.e-13:
                        nxt.append((max(prev,peak)/end,gain+log(end)))
            if not nxt:return -inf
            states=[];top=-inf
            for h,l in sorted(nxt,key=lambda q:(q[0],-q[1])):
                if l>top:states.append((h,l));top=l
        return top
    def minDD(minlog):
        a,b=0.,1.
        for _ in range(36):
            m=(a+b)*.5
            if best(m)>=minlog-1.e-12:b=m
            else:a=m
        return b
    return best,minDD
def min_rms(paths):
    # Exact Pareto states: small incoming high and small accumulated sum of squared drawdowns dominate.
    states=[(1.,0.)];n=1
    for p in paths:
        v=p/p[:,0:1];n+=p.shape[1]-1
        highs=np.maximum.accumulate(v,axis=1)
        nxt=[]
        for h,s in states:
            running=np.maximum(highs,h)
            z=((1.-v[:,1:]/running[:,1:])**2).sum(1)
            nxt.extend(zip(running[:,-1]/v[:,-1],s+z))
        states=[];best=inf
        for h,s in sorted(nxt):
            if s<best:states.append((h,s));best=s
    return sqrt(best/n)
def best_es(losses,counts):
    # Exact minimum mean of worst counts losses over one action per block.
    data=np.column_stack(losses)
    lo=np.partition(data.min(0),-counts)[-counts]
    hi=np.partition(data.max(0),-counts)[-counts]
    u=np.unique(data[(data>=lo)&(data<=hi)])
    val=np.zeros_like(u)
    for block in losses:
        sums=[]
        for loss in block:
            a=np.sort(loss)
            x=np.searchsorted(a,u)
            sums.append(np.r_[np.cumsum(a[::-1])[::-1],0.][x]-(len(a)-x)*u)
        val+=np.min(sums,axis=0)
    return float(np.min(u+val/counts))
def best_ratio(pairs):
    # A choice of request and filled amount changes both numerator and denominator.
    lo,hi=0.,1.
    for _ in range(42):
        t=(lo+hi)*.5
        v=(pairs[:,:,1]-pairs[:,:,0]*t).max(axis=1).sum()
        if v>0:lo=t
        else:hi=t
    return lo
def validate():
    import itertools
    rng=np.random.default_rng(261)
    for _ in range(8):
        r=rng.normal(.001,.03,size=(4,3,6))
        v=[np.column_stack((np.ones(3),np.cumprod(1.+a,1)))for a in r]
        counts=rng.integers(5,50,(4,3));hits=np.floor(counts*rng.random((4,3)))
        res=[]
        for opt in itertools.product(range(3),repeat=4):
            sel=(np.arange(4),np.array(opt));z=r[sel].ravel()
            path=np.r_[1.,np.cumprod(1.+z)]
            dd=1.-path/np.maximum.accumulate(path)
            res.append([np.log(path[-1]),dd.max(),np.sqrt(np.mean(dd**2)),-np.sort(z)[:3].mean(),hits[sel].sum()/counts[sel].sum()])
        a=np.array(res);gain,low=envelope(v)
        np.testing.assert_allclose([gain(a[0,1]),low(a[0,0]),min_rms(v),best_es(-r,3),best_ratio(np.stack((counts,hits),axis=2))],
            [a[a[:,1]<=a[0,1]+1e-11,0].max(),a[a[:,0]>=a[0,0]-1.e-11,1].min(),a[:,2].min(),a[:,3].min(),a[:,4].max()],atol=1e-9)
    return 648
