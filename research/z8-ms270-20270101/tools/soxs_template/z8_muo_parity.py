"""Frozen zero-strength anchors; exchange names, remove eligibility and vary inventories independently."""
from .z8_muo_book import *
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
    freeze(parityC,[planC],dict(scope='关闭增量复现正式版双成本全部关键委托、收益与分钟压力。空篮、无提前确认、币序、前缀、旧仓未卖、同向涨价和后续部分成交。'))
    try:
        p,v,ok,ph=features()
        u=rule.panel(p,v,ok,ph)
        n=0
        for ix in permutations(range(v.shape[1])):
            np.testing.assert_array_equal(u,rule.panel(p,v[:,ix],ok[:,ix],ph));n+=1
        for size in [0,1,2,3,4,5]:
            y=np.zeros((len(p),size));z0=np.zeros_like(y,bool)
            assert not rule.panel(p,y,z0,ph)[:,7].any()
        for j0 in (1,84,85,101,300,813,982,1003,1299):
            np.testing.assert_array_equal(u[:j0],rule.panel(p[:j0],v[:j0],ok[:j0],ph[:j0]))
        for sign in [-1.,1.]:
            vals=np.array([.3,.3,.3,.3,.3])*sign
            r0=rule.receipts(vals,np.array([.3,.4,.405,.41,.42])*sign,vals*(4./3),vals/30,vals*2)
            np.testing.assert_allclose(r0,sign*np.array([0.,0.,.005,.01,.01]),atol=1e-12)
            assert not rule.receipts(vals,-vals,vals,vals/3,vals*1.2).any()
        for k in variants:
            assert all(rule.request(k,v,0.,.0125,.5,0.,0.)[1]==0. for v in u)
        rows=list(serial(proof0,[(c,'267C',B)for c in costs]))
        csvout(parityC,'proof',rows);end(parityC,permutations=n)
    except Exception:fail(parityC);raise
if __name__=='__main__':run()
