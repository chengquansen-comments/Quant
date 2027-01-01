"""Member-independent cycle observations, stepwise budgeting and cash-covered rotations."""
import numpy as np
rules={'207F':'F','207R':'R','208B':'B','208D':'D','209C':'C','209G':'G','210L':'L','210S':'S'}
labels=['逐币阶段调节','周期强度只调新增配比','同步扩张和走弱','同步走弱单独防守','周期和下行边际风险分新增','同步预算与边际风险联用','只用方向票调预算和新增','只用方向票调总额']
def step(key,req,ok,cov,eff,held,pending,last,bprev,tprev,amp=1.):
    code=rules.get(key,'')
    use=(req>1.e-10)&ok
    budget=np.zeros_like(req);tilt=budget.copy()
    trace=np.zeros((len(req),10));trace[:,0]=req
    sides=np.sign(eff)
    score=((sides+eff)/2.).mean(1)
    votes=sides.mean(1)
    simple=(code in ('L','S'))
    if simple:score=votes
    signed=np.all(sides>0.,1).astype(float)-np.all(sides<0.,1).astype(float)
    net=0. if not ok.any() else float(np.mean((votes if simple else signed)[ok]))
    aim=np.zeros_like(req)
    if code=='F':aim[use]=score[use]
    if code in ('B','D','G','S','L'):aim[use]=min(0.,net) if code=='D' else net
    if code:
        # No carry of budget permission when the base strategy itself exits.
        prev=np.where((last>1.e-10)&use,bprev,0.)
        want=np.clip(.1*amp*aim,-.12,.12)
        speed=np.where(want*prev>0.,.05,.025)
        budget[use]=(prev+np.clip(want-prev,-speed,speed))[use]
        budget=np.where(want*budget<0,0.,budget)
    base=req*(1.+budget);grant=base.copy()
    trace[:,2]=score;trace[:,3]=budget;trace[:,4]=base
    if code in ('R','C','G','L')and use.sum()>=2:
        s=cov[np.ix_(use,use)];x=base[use];mass=x.sum();w=x/mass
        z=score[use].copy()
        if code in ('C','G'):
            z-=s@w/max(1.e-15,w@s@w)
        to=w*np.exp(np.clip(z,-64.,64.));to/=to.sum()
        target=np.clip(.25*amp*(to-w),-.25*w,.25*w)
        keep=(last[use]>0)&(tprev[use]*target>0)
        wish=np.sign(target)*np.minimum(abs(target),np.where(keep,abs(tprev[use])+.05,.025))
        give=np.maximum(-wish,0.)*mass
        free=np.minimum.reduce([give,np.maximum(x-held[use]-pending[use],0.),np.maximum(req[use]-last[use],0.)])
        take=np.maximum(wish,0.)*mass
        agree=min(take.sum(),free.sum())
        add=take*(agree/max(take.sum(),1.e-16))
        delta=add-free*(agree/max(free.sum(),1.e-16))
        a=float(delta@s@delta);b=float(2.*x@s@delta)
        alpha=min(1.,max(0.,-b/a)) if a>0. else float(b<=0.)
        if alpha*agree<=1.e-10:alpha=0.
        grant[use]+=delta*alpha
        tilt[use]=delta*alpha/mass
        trace[use,5:]=np.column_stack((give,free,take,alpha*add,(1.-alpha)*add))
    trace[:,1]=grant
    assert np.all((grant>0)==(req>0))
    assert abs(sum(grant)-sum(base))<1.e-12
    assert grant@cov@grant<=base@cov@base+1.e-14
    assert np.max(base-grant-np.maximum(0.,base-held-pending),initial=0.)<1.e-12
    return grant,budget,tilt,trace