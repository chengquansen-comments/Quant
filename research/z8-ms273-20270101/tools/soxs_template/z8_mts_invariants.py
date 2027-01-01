"""Numerical invariants of conditional admission. No portfolio inputs needed."""
from .z8_mts_model import *
def run():
    random=np.random.default_rng(187)
    n=0
    for j in range(120):
        g=random.normal(size=(3,2))
        r=random.uniform(0.,1.,3)
        side=int(r[0]<.5)
        target=np.ones(2);target[side]=1.25
        for k,s in family.items():
            out,info=permit(s,r,g,target,.8)
            lower=permit(s,r,g,target,.2)[0]
            assert np.all(lower<=out+1.e-12)
            np.testing.assert_allclose(out,permit(s,1.-r,g[:,::-1],target[::-1],.8)[0][::-1])
            assert abs(out[1-side]-1.)<1.e-12 and out.max()<=1.45+1.e-12
            if (r[0]-.5)*(r[2]-.5)<=0:np.testing.assert_array_equal(out,target)
            short=target.copy();short[side]=1.19
            np.testing.assert_array_equal(permit(s,r,g,short,.9)[0],short)
            if s.rule in ['EL','E','B']:np.testing.assert_array_equal(out,permit(s,r,g*0,target,.8)[0])
            n+=1
        held=random.uniform(-.1,.1,7);due=random.uniform(0,.05,7);z=np.zeros(7)
        def work(old,pend,net,third):
            return room(held,z,old,pend,net,third,.1,target,lambda amounts,c:sum(amounts)+.5*c)
        nil=work(z,z,z[:3],0)
        same=work(held*.75,z,z[:3],0)
        np.testing.assert_allclose(nil,same)
        rev=work(-held,z,z[:3],0)
        inc=work(-held,due,z[:3],0)
        more=work(-held,due,-held[4:]*2,.12)
        assert nil[0]>=rev[0]>=inc[0]>=more[0]and nil[1]<=rev[1]<=inc[1]<=more[1]
        idx=np.array([0,2,3,1,4,5,6])
        np.testing.assert_allclose(more,room(held[idx],z,-held[idx],due[idx],-held[4:]*2,.12,.1,target,lambda amounts,c:sum(amounts)+.5*c))
    print(n,'request checks, 120 inventory and permutation checks')
if __name__=='__main__':run()