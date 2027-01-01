"""Frozen zero-strength anchors; exchange names, remove eligibility and vary inventories independently."""
from .z8_muh_book import *
from itertools import permutations
parityC=home/'00-parity'
def proof(item):
    c,k,g=item
    x,m=sim(c,k,strength=0.)
    b=raw(c,g);ref=raw(c,g,True)
    for label in ('nav','cal','rows','turn','book','core','goal','order','rights','limits'):
        np.testing.assert_allclose(x[label],b[label],rtol=1.e-10,atol=1.e-8,err_msg=label)
    for label in m:np.testing.assert_allclose(m[label],ref[label],atol=1.e-8,rtol=1.e-10)
    return dict(key=k,ref=g,cost=c,err=max(abs(x['nav']-b['nav'])),orders=np.max(abs(x['order']-b['order'])))
def run():
    if sealed(parityC):return
    assert sealed(planC)
    freeze(parityC,[planC],dict(proof='联合风险贡献版与精简版归零后逐值复现MS234A，空篮至五成员置换、加入不可用成员、持有和在途扰动。'))
    try:
        r=np.random.default_rng(233);count=0
        def stress(v,owed):return float(np.sum(abs(v))*.36+owed)
        for n in [0,1,2,3,4,5]:
            for _ in range(8):
                ok=r.random(n)>.25;eff=r.normal(size=(n,3));base=r.uniform(.01,.35,n)*ok
                raw0=np.r_[.12,base,-.2,.03,0.];prop=base*r.uniform(.65,1.45,n)
                held=r.normal(0,.15,n+4);carry=r.normal(0,.1,n+4);pend=r.uniform(0.,.04,n+4)
                for key in variants:
                    def apply(ix,h):
                        order=np.r_[0,ix+1,np.arange(n+1,n+4)]
                        sigma=abs(eff)@abs(eff.T)
                        return check.apply(key,raw0[order],prop[ix],prop[ix]*1.1,.1,eff[ix],sigma[np.ix_(ix,ix)],held[order]*h,carry[order]*h,pend[order]*h,np.zeros(3),.15,stress,0.,1.)[0]
                    orig=apply(np.arange(n),1.)
                    for ix in permutations(range(n)):
                        ix=np.array(ix,dtype=int)
                        np.testing.assert_allclose(apply(ix,1.),orig[ix],atol=1.e-12);count+=1
                    for h in (0.,.01,.5,1.):
                        q=apply(np.arange(n),h);assert np.array_equal(q>0.,ok)
                        if ok.any():np.testing.assert_allclose(q/q.sum(),prop/prop.sum(),atol=1.e-12)
                    arr=lambda a:np.insert(a,n+1,0.)
                    xx=check.apply(key,arr(raw0),np.r_[prop,0.],np.r_[prop*1.1,0.],.1,np.vstack((eff,np.zeros(3))),np.pad(abs(eff)@abs(eff.T),((0,1),(0,1))),arr(held),arr(carry),arr(pend),np.zeros(3),.15,stress,0.,1.)[0]
                    assert not xx[-1];np.testing.assert_allclose(xx[:-1],orig,atol=1.e-12)
        with ProcessPoolExecutor(int(os.getenv('MUH_N','3')))as pool:
            rows=list(pool.map(proof,[(c,k,g)for k,g in [('239D',G),('240L',G)]for c in costs]))
        csvout(parityC,'proof',rows);end(parityC,permutations=count)
    except Exception:fail(parityC);raise
if __name__=='__main__':run()