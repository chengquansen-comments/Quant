"""Accounting counterfactual: same total basket request, original split; no reselection."""
from .z8_mtx_fit import *
diag=home/'11-split'
def task(pair):
    c,k=pair;native=path(c,B);test=path(c,k)
    w=j.intent(c,B).copy();src=test['allocationX'];q=src[:,:,0].sum(1);t=src[:,:,1].sum(1)
    np.testing.assert_allclose(w[cut:-1,1:]*1.075,src[:,:,0],atol=1.e-10)
    w[cut:-1,1:]*=np.divide(t,q,out=np.ones_like(t),where=q>0.)[:,None]
    np.testing.assert_allclose(w[cut:-1,1:].sum(1)*1.075,t,atol=1.e-10)
    np.testing.assert_array_equal(w[:,0],j.intent(c,B)[:,0])
    cash,_=engine.replay(c,w,level=1.075,minute=False,guard=False)
    z.store(fp(diag,c,k),**{n:cash[n]for n in ['nav','cal','rows','goal','core','rights','book','order','third']})
    out=[]
    for ph in ['actual','dual','late','post','native94','lateTwo']:
        l,r=phases[ph];sl=slice(l-cut,r-cut)
        def factor(x):return x['nav'][r]/x['nav'][l]
        full=factor(test)/factor(native)
        cut0=factor(cash)/factor(native)
        rotate=factor(test)/factor(cash)
        assert abs(full-cut0*rotate)<1.e-10
        d0=S*(test['rows'][l:r,:3]-cash['rows'][l:r,:3]).sum(0)
        d1=S*(cash['rows'][l:r,:3]-native['rows'][l:r,:3]).sum(0)
        out.append(dict(cost=c,key=k,phase=ph,change=full-1.,size=cut0-1.,split=rotate-1.,sizeCrypto=d1[0],sizeSemi=d1[1],sizeThird=d1[2],splitCrypto=d0[0],splitSemi=d0[1],splitThird=d0[2],lower=sum(q[sl]-t[sl]>1.e-10),lossOfTarget=1-t[sl].sum()/q[sl].sum(),treatment=factor(test),fixed=factor(cash),base=factor(native)))
    print(c,k,flush=True)
    return out
def run():
    if sealed(diag):return
    assert all(sealed(q)for q in stages)
    freeze(diag,[plan,*stages],dict(why='看到部分转配无法成交后追加的归因，所有九项统一比较。原倍率锁定各候选当天三币实际申请总额，按正式三币原比例一次重演，其余审批、库存、交易全部重新执行。只作总量与组成的路径分解，不按结果排序，非独立可交易版本。',ids={k:'Z8.MS'+k+'-sameTotal@0.1.0'for k in active}))
    try:
        with ProcessPoolExecutor(int(os.getenv('MTX_N','2')))as pool:rows=sum(pool.map(task,[(c,k)for k in active for c in costs]),[])
        csvout(diag,'effects',rows);end(diag,diagnostic=True)
    except Exception:fail(diag);raise
if __name__=='__main__':run()