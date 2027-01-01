"""Frozen zero-strength anchors; exchange names, remove eligibility and vary inventories independently."""
from .z8_muj_book import *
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
    freeze(parityC,[planC],dict(proof='联合与精简许可归零后逐值复现MS234A，空篮至五成员置换、加入不可用成员、残仓和减仓未完成核对。'))
    try:
        r=np.random.default_rng(241);count=0
        for size in range(6):
            for _ in range(4):
                base=r.uniform(.01,.4,size);held=r.uniform(0.,.6,size);upper=base*r.uniform(.80,1.6,size)
                peak=r.uniform(.001,.05,size);pl=peak*r.uniform(-1.,1.,size);px=r.uniform(.001,.3,size)
                eff=r.normal(size=(size,3));sg=np.diag(r.uniform(0.,.01,size));needed=r.uniform(0.,.1,size);received=needed*r.uniform(0.,1.,size)
                for k in variants:
                    def trial(ix):
                        args=(held,peak,pl)
                        signal=protect.strength(k,held[ix],peak[ix],pl[ix],sg[np.ix_(ix,ix)],eff[ix],needed[ix],received[ix])[:,-1]
                        return protect.protect(base[ix],upper[ix],held[ix],px[ix],0.*px,0.*px,signal,px<0.,1.)[0]
                    v=trial(np.arange(size))
                    u0=upper.copy();prior=r.uniform(-.12,.12,size)
                    def alt(ix):
                        return policy.permit(k,u0[ix],held[ix],v[ix],eff[ix,0],eff[ix,1],eff[ix,2],eff[ix,0]>0.,prior[ix])[0]
                    z0=alt(np.arange(size))
                    assert np.all(z0>=v-1.e-10)and np.all(z0<=upper+1.e-10)
                    assert np.min(z0[np.where(upper>held)]-held[np.where(upper>held)],initial=0.)>=-1.e-10
                    stopped=policy.permit(k,0.*upper,held,0.*v,*[eff[:,i]for i in range(3)],eff[:,0]>0.,prior)
                    assert not stopped[0].any() and not stopped[1].any()
                    for seq0 in permutations(range(size)):
                        ix=np.array(seq0,dtype=int)
                        np.testing.assert_allclose(v[ix],trial(ix),atol=1.e-12);np.testing.assert_allclose(alt(ix),z0[ix],atol=1.e-12);count+=1
                    for f0 in (0.,.001,.5,1.):
                        a0=protect.protect(base,upper,held*f0,px,0.*px,0.*px,np.ones(size),px<0.,1.)[0]
                        assert np.all(a0>=np.minimum(base,upper)-1.e-10)
                        stop=protect.protect(base*0.,upper*0.,held*f0,px,upper,held,peak,px>0.,1.)
                        assert not any(q.any()for q in stop[:3])
                        nr,got=protect.receipts(held,px,base,held*f0)
                        assert np.all(got<=nr) and np.all(got>=0.)
                    xs=[np.r_[q,0.]for q in (base,upper,held,px)]
                    sc=protect.strength(k,held,peak,pl,sg,eff,needed,received)[:,-1]
                    test0=protect.protect(*xs,np.zeros(size+1),np.zeros(size+1),np.r_[sc,0.],np.zeros(size+1,bool),1.)[0]
                    np.testing.assert_allclose(test0[:-1],v,atol=1.e-12)
                    assert test0[-1]==0.
        with ProcessPoolExecutor(int(os.getenv('MUJ_N','3')))as pool:
            rows=list(pool.map(proof,[(c,k,G)for k in ('247J','248L')for c in costs]))
        csvout(parityC,'proof',rows);end(parityC,permutations=count)
    except Exception:fail(parityC);raise
if __name__=='__main__':run()