"""Frozen zero-strength anchors; exchange names, remove eligibility and vary inventories independently."""
from .z8_muk_book import *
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
    freeze(parityC,[planC],dict(scope='转移和流动性干预归零复现MS246S，检查成分置换、现金缓冲、未卖和部分卖出、买入回补、无趋势及反向。'))
    try:
        price=engine.a.risk_fn(S)
        r=np.random.default_rng(249);cases=0
        for size in range(1,6):
            for _ in range(5):
                plan=r.uniform(-.3,.3,size);stock=r.uniform(-.35,.35,size);pending=r.uniform(0.,.01,size)
                v=model.gap(plan,stock,pending)
                assert not model.gap(0.*plan,stock,pending).any()
                assert np.all(model.gap(plan,stock,abs(plan))==0.)
                for order in permutations(range(size)):
                    ix=np.array(order)
                    np.testing.assert_allclose(v[ix],model.gap(plan[ix],stock[ix],pending[ix]),atol=1.e-12);cases+=1
        for ratio in [0.,.01,.5,1.]:
            w=np.full((8,7),0.);w[0,:4]=1.;w[1,:4]=7500.
            y=w.copy();y[0,1]=1.-ratio
            goal=w[0]*.1;goal[1]=0.
            proof=model.evidence(w,y,goal,price)
            assert abs(proof[0]-.1*ratio)<1.e-10
            if ratio==0.:assert proof[2]==0.
            assert not model.evidence(w,y,w[0]*.1,price).any()
        assert abs(model.pool([.10,.20,0.],[0.,0.,.15])-.15)<1.e-10
        assert model.pool([.1,.2],[.1,.25])==0.
        for k in variants:
            v=np.array([.1,0.]);old=np.array([.08,.02])
            np.testing.assert_allclose(model.third(k,v,old,.05,0.,0.,1.)[0],v)
            y0,x0=model.third(k,v,old,.3,.2,0.,1.)
            assert x0[2]==0. and sum(v-y0)<=.025+1.e-9
            z0=model.third(k,v,old,.3,.2,.03,1.)[0]
            assert np.all(z0<=v+1.e-10)and np.all(z0>=0.)
        with ProcessPoolExecutor(int(os.getenv('MUK_N','3')))as pool:
            rows=list(pool.map(proof0,[(c,k,G)for k in ('251B','252L')for c in costs]))
        csvout(parityC,'proof',rows);end(parityC,permutations=cases)
    except Exception:fail(parityC);raise
if __name__=='__main__':run()