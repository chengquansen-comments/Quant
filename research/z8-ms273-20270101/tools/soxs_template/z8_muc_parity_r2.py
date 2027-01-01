"""No independent reservation must reproduce each original full book, including orders."""
from .z8_muc_book_r2 import *
from itertools import permutations
parityC=home/'00b-parity'
def parity(job0):
    c,k=job0
    x,m=sim(c,k,strength=0.)
    b=raw(c,parent(k));u=raw(c,parent(k),True)
    for field in ('nav','cal','goal','core','order','rows','turn','rights','limits','book'):
        np.testing.assert_allclose(x[field],b[field],rtol=1.e-10,atol=1.e-8,err_msg=field)
    for key in u:np.testing.assert_allclose(m[key],u[key],rtol=1.e-10,atol=1.e-8)
    return dict(cost=c,key=k,ref=parent(k),maxNav=max(abs(x['nav']-b['nav'])),order=np.max(abs(x['order']-b['order'])))
def run():
    if sealed(parityC):return
    assert sealed(planC)
    freeze(parityC,[planC],dict(scope='关闭独立申请时复现两母版。独立状态不得受库存和成分顺序影响。测试净敞口、在途、退出后再入。'))
    try:
        rng=np.random.default_rng(216);n=0
        for width in range(5):
            for _ in range(10):
                alts=rng.random(width)*.3;held=rng.random(width+1)*.3;pending=rng.random(width+1)*.02
                for r in (True,False):
                    for p in (True,False):
                        def call(alt,h,o):return policy.fund(.05,.15,.42,alt,h,o,r,p)
                        target,v,log=call(alts,held,pending)
                        for index in permutations(range(width)):
                            ix=list(index);cc=[0,*[i+1 for i in ix]]
                            g,val,meta=call(alts[ix],held[cc],pending[cc])
                            np.testing.assert_allclose([target,*v[ix],*log],[g,*val,*meta],rtol=1.e-10,atol=1.e-12);n+=1
                        g,val,meta=call(np.r_[alts,0.],np.r_[held,0.],np.r_[pending,0.])
                        np.testing.assert_allclose([g,*val[:-1]],[target,*v],atol=1.e-12)
                        for h,o in [(held*0,pending*0),(held*.01,pending),(held,pending*5),(held,pending*0)]:
                            h0,_,m0=call(alts,h,o)
                            assert m0[1]==log[1] and h0<=max(m0[0],m0[5],m0[6])+1.e-12
                            assert policy.fund(0.,0.,.42,alts,h,o,r,p)[0]==0.
        a0=panel('main')['panel'].copy();g=policy.trend(a0);a0[813:]=0.
        np.testing.assert_array_equal(g[:813],policy.trend(a0)[:813])
        assert np.all(g[g[:,4]>0,0]==0.)and np.all(g[:,2]<=panel('main')['panel'][:,8]/3.+1.e-12)
        with ProcessPoolExecutor(int(os.getenv('MUC_N','2')))as pool:
            rows=list(pool.map(parity,[(c,k)for k in groups[0]for c in costs]))
        csvout(parityC,'parity',rows);end(parityC,permutation=n,pricePrefix=813)
    except Exception:fail(parityC);raise
if __name__=='__main__':run()