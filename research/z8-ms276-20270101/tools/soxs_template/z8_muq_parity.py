"""Proofs before fitting. Verify unchanged actions and controls over the same, arbitrary signed market states."""
from .z8_muq_fit import *
def run():
    if sealed(parityC):return
    assert sealed(planC) and all(sealed(d)for d in stages)
    freeze(parityC,[planC,*stages],dict(goal='逐字段核对MS271E及MS254C。随机测试单币、空篮、扩充篮子、置换、成交缺口、压力退出与主动回收，检验各层等价边界。'))
    try:
        out=[]
        for c in costs:
            g=raw(c,G);mm0=raw(c,G,True)
            prev=load(fp(mother.compatC,c,P,'raw'))
            for k in variants:
                x=raw(c,k);mm=raw(c,k,True)
                for item in [*prev,'inventoryTest','sales','effective','mix','passive',*mm0]:
                    if item=='sales':a0,b0=g['permits'][:,:,11],x[item]
                    elif item=='effective':a0,b0=g['softflow'][:,[1,3]],x[item]
                    elif item=='mix':a0,b0=np.concatenate([g['mixture'][:,:,[0,2,4]],(g['mixture'][:,:,4]*g['overlay'][:,11,None])[:,:,None]],axis=2),x['mix']
                    elif item=='passive':a0,b0=g['capitalTest'][:,2:6],x['capitalTest'][:,2:6]
                    elif item in mm0:a0,b0=mm0[item],mm[item]
                    else:a0,b0=g[item],x[item]
                    d=abs(a0-b0)
                    out.append(dict(key=k,cost=c,field=item,n=d.size,changed=np.count_nonzero(d),max=d.max()))
                    if k in (A,U,X):np.testing.assert_array_equal(a0,b0,err_msg=k+' '+item)
        rng=np.random.default_rng(273)
        total=0
        for size in range(0,8):
            for _ in range(100):
                ok=rng.random(size)>.2;b=ok*rng.uniform(.01,.6,size)
                old=rng.random(size)>.2;panel=rng.uniform(-1.,1.,(size,14))
                held=rng.uniform(0.,.7,size);pnl=rng.uniform(-.1,.2,size);prev=rng.uniform(-.25,.25,size)
                eff=rng.uniform(-1.,1.,(size,3))
                wf0,st,_=wf.model.step('195WF',panel,b,ok,held,pnl,old,prev,1.)
                w1,st1=rule.allocation(b,ok,old,held,pnl,prev,rule.features(X,panel,eff))
                np.testing.assert_array_equal(wf0,w1)
                np.testing.assert_array_equal(st,st1)
                d=b*rng.uniform(.1,2.,size);last=-rng.uniform(0.,.25,size)
                q,q1,_=original.step('223G',b,d,w1,ok,old,held,pnl,last,1.)
                t,t1=rule.concede(b,d,w1,ok,held,last)
                np.testing.assert_array_equal(q,t);np.testing.assert_array_equal(q1,t1)
                ix=rng.permutation(size)
                for key in (X,V,Y):
                    first=rule.allocation(b,ok,old,held,pnl,prev,rule.features(key,panel,eff))[0]
                    second=rule.allocation(b[ix],ok[ix],old[ix],held[ix],pnl[ix],prev[ix],rule.features(key,panel[ix],eff[ix]))[0]
                    np.testing.assert_array_equal(first[ix],second)
                signs,fade=rule.factors(eff);high=rng.uniform(0.,.2,size);diag=rng.uniform(0.,.01,size)
                np.testing.assert_array_equal(riskRule.score(held,high,pnl,diag,eff),rule.retreat(held,high,pnl,diag,fade))
                lastEff=rng.uniform(-1.,1.,size);protected=b*rng.uniform(0.,1.,size);prior=rng.random(size)*.02
                a0,a1=saleRule.release(b,held,protected,*eff[:,:2].T,lastEff,prior)
                y0,y1=saleRule.release(b,held,protected,*signs[:,:2].T,lastEff,prior)
                np.testing.assert_array_equal(a0,y0);np.testing.assert_array_equal(a1,y1)
                total+=1
        for old0 in (0.,1e-11,.015,.04):
            a0=np.array([.25,0.]);b0=np.array([.25,0.])
            base=gate.third('251B',a0,b0,.1,.1,old0,1.)
            new=gate.third('251B',a0,b0,.1,.1,float(old0>1e-10),1.)
            for s0,t0 in zip(base,new):np.testing.assert_array_equal(s0,t0)
            assert (new[1][2]>0)==(old0>1.e-10)
            assert paceRule.release('231J',.2,.1,old0,1.)==paceRule.release('231J',.2,.1,float(old0>1e-10),1.)
        for old0,expected in [(0.,.025),(.02,.07)]:
            v=-np.ones(1);_,paid=saleRule.release(np.array([.20]),np.array([.25]),np.array([.12]),v,v,v,np.array([old0]))
            assert abs(paid[0]-expected)<1e-12
        csvout(parityC,'proof',out);end(parityC,random=total,step=[.025,.07],recall=True)
    except Exception:fail(parityC);raise
if __name__=='__main__':run()
