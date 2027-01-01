"""Reproduction, support, permutation, and deliberate divergence checks."""
from .z8_mup_fit import *
from . import z8_muj_model as prior,z8_mui_model as old
def run():
    if sealed(parityC):return
    assert all(sealed(p)for p in stages)
    freeze(parityC,[*stages,planC],dict(scope='MS270E 必须在常规组完整复现跨期账本、成交和分钟压力；MS271L 额外比较。任一真实差异均保留。随机覆盖退还、部分成交、成分置换与极端卖出。'.replace('；','。')))
    try:
        proof=[];count=0
        fields=['nav','cal','rows','turn','book','core','goal','order','rights','limits','third','prior','priority','transfer','releaseRisk','inventoryTest','preProtect']
        for c in costs:
            base=raw(c,G);m0=raw(c,G,True)
            for k in variants:
                x=raw(c,k);mm=raw(c,k,True)
                for key in [*fields,'sales',*m0]:
                    left,right=(base[key],x[key])if key in fields else (base['permits'][:,:,11],x[key])if key=='sales'else (m0[key],mm[key])
                    delta=np.abs(left-right)
                    proof.append(dict(key=k,cost=c,field=key,n=delta.size,changed=np.count_nonzero(delta),max=delta.max()))
                    if k==E:np.testing.assert_allclose(left,right,atol=1.e-10,rtol=1.e-12,err_msg=key)
                assert np.min(x['book'][:,4]/S-x['prior'])>=-1e-8
                assert np.min(x['decision'][:,22]-np.maximum(x['prior'],x['third']))>=-1.e-8
                assert not x['goal'][:982,3].any()
                if k!=E:assert max(x['sales'].sum(1))<=.025000001
                if k in (W3,J3):assert not x['priority'][:,8].any()
        rng=np.random.default_rng(270)
        for size in range(0,7):
            for _ in range(70):
                v=rng.uniform(0.,.05,(size,3));u=rng.uniform(-1.,1.,(size,3))
                held=rng.uniform(0.,.9,size);hi=rng.uniform(0.,.2,size);pnl=rng.uniform(-.1,.12,size)
                q=v@v.T;score=slim.score(held,hi,pnl,np.diag(q),u)
                for a0,b0 in [(np.ones(size),np.zeros(size)),(np.zeros(size),np.ones(size)),(rng.random(size),rng.random(size))]:
                    ref=old.strength('242F',held,hi,pnl,q,u,a0,b0)[:,-1]
                    np.testing.assert_array_equal(score,ref)
                fresh=rng.uniform(0.,.8,size);guard=fresh*rng.random(size);ix=rng.permutation(size)
                for flag in (True,False):
                    prev=u[:,2]if flag else None
                    y,r=slim.sell(fresh,held,guard,u[:,0],u[:,1],prev,1.)
                    y2,r2=slim.sell(fresh[ix],held[ix],guard[ix],u[ix,0],u[ix,1],prev[ix]if flag else None,1.)
                    assert r.sum()<=.025000001 and np.all(y>=guard-1e-10)and np.all(y<=fresh+1e-10)
                    np.testing.assert_allclose(y[ix],y2,atol=1.e-12)
                    assert not np.any((y<held-1e-10)&(fresh>held+1.e-10))
                flow=rng.random((5,2))*.3
                w,s,p=rng.random(3)
                credit=gate.pool(*flow.T)
                # Existing purchases debit previous credit first, never tomorrow's release.
                old0=gate.pool(*flow[:-1].T);remaining=max(0.,old0-flow[-1,1])
                guarded=remaining*(1.-w)+max(0.,credit-remaining)
                assert abs(slim.transmission(flow,w,s,p)-(guarded-max(0.,guarded-p)*s))<1.e-10
                count+=1
        assert abs(slim.transmission(np.array([[0.,.2],[.1,0.]]),1.,0.,0.)-.1)<1.e-10
        for portion in (0.,.1,.5,1.):
            snap=np.zeros((8,7));snap[0,0]=1.;snap[1,0]=7500.;now=snap.copy();now[0,0]-=portion
            assert abs(gate.evidence(snap,now,np.zeros(4),engine.a.risk_fn(S))[0]-.1*portion)<1.e-9
        test=[]
        for volume in [.01,.024,.025,.026,.04,.08,.12]:
            want=np.array([.2]);held=np.array([.25]);guard=want-volume;v=-np.ones(1)
            for previous in [0.,.02]:
                ans,a0,detail=prior.permit('246S',want,held,guard,v,v,v,v>0.,np.array([-previous]))
                _,direct=slim.sell(want,held,guard,v,v,v,1.)
                test.append(dict(desired=volume,oldSale=previous,mother=detail[0,11],lean=direct[0]))
        assert test[-1]['mother']>test[-1]['lean']
        csvout(parityC,'proof',proof);csvout(parityC,'boundary',test);end(parityC,random=count,original=G)
    except Exception:fail(parityC);raise
if __name__=='__main__':run()
