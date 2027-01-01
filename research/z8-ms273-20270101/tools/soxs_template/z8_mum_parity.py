"""Frozen zero-strength anchors; exchange names, remove eligibility and vary inventories independently."""
from .z8_mum_book_r1 import *
from itertools import permutations
parityC=home/'00-parity'
def proof0(item):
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
    freeze(parityC,[planC],dict(scope='关闭新增信号复现MS254C，独立核对空篮、成分置换、历史不足、单币、增删和前缀一致。'))
    try:
        rng=np.random.default_rng(257);cases=0
        for count in range(1,7):
            w=rng.random((100,count));y=np.minimum(0.,rng.normal(0.,.03,size=(100,count,63)))
            sigma=y@y.transpose(0,2,1)/63.
            v=measure(w,sigma)
            ix=rng.permutation(count)
            np.testing.assert_allclose(v,measure(w[:,ix],sigma[:,ix][:,:,ix]),atol=1e-12)
            np.testing.assert_allclose(v,measure(np.column_stack((w,np.zeros(100))),np.pad(sigma,((0,0),(0,1),(0,1)))))
            assert not measure(w*0,sigma).any()
            for k in variants:
                assert tilt(k,0.,.1,.8,.3,1.)==.5 and tilt(k,.1,0.,.8,.3,1.)==.5
                assert tilt(k,.1,.2,-.1,.4,1.)==-.5
                assert tilt(k,.1,.2,.8,.3,0.)==.5
                for j0,val in enumerate(v):
                    assert 0.<=tilt(k,val,.025,.8,.3,1.)<=1.
                    cases+=1
        for c in costs:
            f=inputsD(c);q=features(f)
            for idx in (1,63,813,982,1100):
                alt=dict(f,base=f['base'].copy(),sigma=f['sigma'].copy())
                alt['base'][cut+idx:]*=3.
                alt['sigma'][idx:]*=4.
                np.testing.assert_array_equal(features(alt)[:idx],q[:idx])
            np.testing.assert_array_equal(q,inputs(c))
        rows=list(serial(proof0,[(c,k,G)for k in ('259J','260L')for c in costs]))
        csvout(parityC,'proof',rows);end(parityC,permutations=cases)
    except Exception:fail(parityC);raise
if __name__=='__main__':run()
