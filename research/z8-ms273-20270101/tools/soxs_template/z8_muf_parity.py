"""Frozen zero-strength anchors; exchange names, remove eligibility and vary inventories independently."""
from .z8_muf_book import *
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
    freeze(parityC,[planC],dict(proof='229D和231J关闭干预复现226W，同一执行器复核222T。置换及增删、缺历史、退出、残仓、待成交合成测试。'))
    try:
        r=np.random.default_rng(221);count=0
        for n in range(1,5):
            for _ in range(10):
                b=r.uniform(.01,.6,n);d=b*r.uniform(.03,2.,n);w=b*r.uniform(.75,1.25,n);h=r.uniform(0.,.4,n);profit=r.uniform(-.03,.06,n);ok=b>0.;state=r.uniform(-.2,.1,n)
                for tag in [G]:
                    args=[b,d,w,ok,ok,h,profit,r.uniform(-.85,.85,(n,14)),state,state]
                    v=policy.step(tag,*args)[0]
                    for order0 in permutations(range(n)):
                        ix=list(order0)
                        z0=policy.step(tag,*(x[ix]for x in args))[0]
                        np.testing.assert_allclose(z0,v[ix],rtol=1.e-10,atol=1.e-11);count+=1
                    extra0=policy.step(tag,*(np.r_[x,False]if x.dtype.kind=='b' else np.vstack((x,np.zeros((1,14))))if x.ndim==2 else np.r_[x,0.]for x in args))[0]
                    np.testing.assert_allclose(extra0[:-1],v,atol=1.e-12)
                    assert not extra0[-1]
                    q0=np.r_[.1,b,.2,.1,.3];p0=policy.rollup(q0,q0*.4,q0*.2)[0];assert abs(p0.sum()-q0.sum())<1.e-12 and np.array_equal(p0[-3:],q0[-3:]) and p0[0]==q0[0]
                    for scale0 in [0.,.01,.5,1.]:
                        val=policy.step(tag,b,d,w,ok,ok,h*scale0,profit*scale0,args[7],state,state)[0]
                        assert (val>0).all()
                        zero=policy.step(tag,b*0,d*0,w*0,ok,ok,h,profit,args[7],state,state)[0]
                        assert not zero.any()
        for k in variants:
            for n in (1,2,3,4,6):
                for _ in range(20):
                    b=r.normal(size=n);h=r.normal(size=n);p=r.uniform(0,.1,n);ix=r.permutation(n)
                    assert abs(rules.gap(b,h,p)-rules.gap(b[ix],h[ix],p[ix]))<1.e-10
                    assert rules.gap(0*b,h,p)==0.
                    assert rules.gap(b,b,p)==0.
                    energy=r.normal(size=(3,2));orig=1.+.25*r.random(2)
                    for flag in [True,False]:
                        trial=rules.pace(k,np.array([1.25,1.25]),orig,energy,.5,flag,1.)
                        assert trial[0]<=orig[0]+1.e-10 and trial[1]<=orig[1]+.025+1.e-10
                        if not flag:assert trial[1]<=orig[1]+1.e-10
                    assert rules.release(k,0.,1.,1.,1.)==0. and rules.release(k,.05,0.,1.,1.)==0.
        with ProcessPoolExecutor(int(os.getenv('MUF_N','3')))as pool:
            rows=list(pool.map(proof,[(c,k,g)for k,g in [('229D',G),('231J',G),(T,T)]for c in costs]))
        csvout(parityC,'proof',rows);end(parityC,permutations=count)
    except Exception:fail(parityC);raise
if __name__=='__main__':run()