"""Synthetic properties of daily rights, symmetry, inventory conservation and admission."""
from .z8_mua_model import *
from itertools import permutations
def run():
    rng=np.random.default_rng(211);n=0
    price=lambda x,t:float(sum(x)*.6+t*.45)
    for width in [1,2,3,4]:
        for _ in range(10):
            x=rng.uniform(.001,.22,width+4);x[-3:]*=-1
            h=x*rng.uniform(.1,1.4,width+4);p=.1*abs(h)
            a=rng.uniform(-.9,1.,(width,3));s=np.eye(width)*.01;z=np.zeros(width);ok=np.ones(width,bool)
            for key in rules:
                def test(x,h,p,a,ok):
                    return calculate(key,x,ok,s,a,h,p,z,z,z,1.,h,h[-3:],.03,price,0.)[0]
                y=test(x,h,p,a,ok)
                assert np.all(y>0)
                for pp in permutations(range(width)):
                    q=list(pp);r=[0,*[i+1 for i in q],-3,-2,-1]
                    v=test(x[r],h[r],p[r],a[q],ok[q])
                    assert np.allclose(y[q],v,atol=1.e-12,rtol=1.e-12)
                    n+=1
                for t,j in ((0,0),(.5,.1),(1.,1.),(1.2,0)):
                    assert np.array_equal(test(x,h*t,p*j,a,ok)>0.,x[1:-3]>0.)
                assert not np.any(test(x*0,h,p,a,ok))
                assert np.allclose(test(x,h,p,a,ok&False),x[1:-3])
            for f0 in (0.,.5,1.):
                q,lo,hi,after=submit(f0,h,x*.3,1.,1.,h,p,abs(x[-3:]),.03,price)
                assert 0<=q<=f0 and after<=max(lo,.8)+1.e-9 and hi>=after-1.e-9
                assert submit(f0,h,x*.3,1.,1.,h*1.8,p,abs(x[-3:]),.03,price)[0]<=q+1.e-10
    print(n,'permutations OK')
if __name__=='__main__':run()
