"""Ridge-regularized smoothed quantile fit. NumPy only. Exact pinball validation."""
import numpy as np
def solve(x,y,tau):
    # Normalized inputs only. Divide residual smoothing by the same y scale before raw reporting.
    a=np.column_stack([np.ones(len(y)),x])
    penalty=np.full(a.shape[1],4.)
    penalty[0]=0.
    theta=np.zeros(a.shape[1])
    theta[0]=np.quantile(y,tau)
    def objective(b):
        u=y-a@b
        return ((tau-.5)*u+.5*np.hypot(u,.02)).sum()+.5*np.dot(b*penalty,b)
    for _ in range(100):
        u=y-a@theta
        hyp=np.hypot(u,.02)
        grad=penalty*theta-a.T@((tau-.5)+.5*u/hyp)
        hess=np.diag(penalty)+a.T@((.0002/hyp**3)[:,None]*a)
        error=np.max(np.abs(grad))
        if error<1.e-6:return theta,error
        step=np.linalg.solve(hess,grad)
        scale=1.;base=objective(theta)
        while objective(theta-scale*step)>base-1.e-4*scale*(grad@step)+1.e-13:
            scale*=.5
            assert scale>1.e-13
        theta-=scale*step
    raise ValueError(("did not converge",tau,error))
def fit(x,y,test,tau):
    mu=x.mean(axis=0)
    sd=x.std(axis=0)
    sd[sd<1e-12]=1.
    b=y.std()
    assert b>1e-12
    coeff,err=solve((x-mu)/sd,(y-y.mean())/b,tau)
    return y.mean()+b*(coeff[0]+((test-mu)/sd)@coeff[1:]),err
def pinball(y,p,tau):
    u=y-p
    return np.maximum(tau*u,(tau-1)*u)
if __name__=="__main__":
    rng=np.random.default_rng(20261216)
    x=rng.normal(size=(80,4));x[:,1]=0
    y=x[:,0]+rng.normal(size=len(x))
    for t in [.2,.5,.8]:
        p,e=fit(x,y,x[0],t)
        q,_=fit(x*3+5,y*3+7,x[0]*3+5,t)
        r,_=fit(x,-y,x[0],1-t)
        assert abs(q-3*p-7)<1e-6 and abs(p+r)<1e-6
        assert np.allclose(pinball(y,p,t),pinball(-y,-p,1-t))
        print(t,p,e)
