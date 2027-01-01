"""Member-symmetric, fully matched reallocation. All amounts are current account fractions."""
from .z8_mtx_model import np,features,parity
rules={'203X':'X','203R':'R','204P':'P','204F':'F','205N':'N','205G':'G','206L':'L','206C':'C'}
labels=['下行贡献平价，等额配对','残差势能，等额配对','盈利且正势能承接','承接且已有净卖出','自然减量已卖出，接收方自然加仓','只让新预算流向盈利腿','只按势能竞争新预算','只按下行边际风险竞争新预算']
def step(key,req,ok,cov,rho,pulse,held,pnl,pending,filled,prev,last,amp=1.):
    code=rules.get(key,'')
    grant=req.copy();tilt=np.zeros_like(req)
    trace=np.zeros((len(req),10));trace[:,0]=req
    use=ok&(req>1.e-10)
    if code and use.sum()>=2:
        s=cov[np.ix_(use,use)];x=req[use];mass=x.sum();w=x/mass
        p=pulse[use];old=last[use];inc=np.maximum(0.,x-old)
        if code=='X':goal=parity(s)
        else:
            score=p
            if code=='C':
                marginal=s@w
                score=-marginal/max(1.e-15,w@marginal)
            goal=w*np.exp(score);goal/=goal.sum()
        want=np.clip(.25*amp*(goal-w),-.25*w,.25*w)
        pace=np.where((prev[use]*want>0)&(old>0.),.05,.025)
        wish=np.sign(want)*np.minimum(abs(want),np.where(prev[use]*want>0,abs(prev[use]),0.)+pace)
        give=np.maximum(-wish,0.)*mass
        free=np.minimum(give,np.maximum(0.,x-held[use]-pending[use]))
        need=np.maximum(wish,0.)*mass
        if code in ('P','F','N','G'):
            need=np.minimum(need,np.where((p>0.)&(old>0.)&(held[use]>0.),np.maximum(pnl[use],0.)/.52,0.))
        if code in ('F','N'):free=np.minimum(free,filled[use])
        if code=='N':
            free=np.minimum(free,np.maximum(old-x,0.))
            need=np.minimum(need,inc)
        if code in ('G','L','C'):free=np.minimum(free,inc)
        pair=min(free.sum(),need.sum())
        add=need*(pair/max(need.sum(),1.e-16));cut=free*(pair/max(free.sum(),1.e-16))
        delta=add-cut
        # Intersection of the funded direction with the original downside-risk ellipsoid.
        a=float(delta@s@delta);b=float(2.*x@s@delta)
        alpha=min(1.,max(0.,-b/a)) if a>0. else float(b<=0.)
        if pair*alpha<=1.e-10:alpha=0.
        candidate=x+alpha*delta
        tilt[use]=(candidate-x)/mass
        grant[use]=candidate
        trace[use,2:]=np.column_stack((p,goal,w,give,free,need,alpha*add,(1.-alpha)*add))
        assert candidate@s@candidate<=x@s@x+1.e-14
        assert np.max(x-candidate-np.maximum(0.,x-held[use]-pending[use]))<1.e-12
    trace[:,1]=grant
    assert abs(grant.sum()-req.sum())<1.e-12
    assert np.array_equal(grant>0.,req>0.)
    return grant,tilt,trace