"""MS199-202. Pure member-symmetric allocator, operating only on closed observations."""
import numpy as np
rules={'199D':'D','199C':'C','200R':'R','200DR':'DR','201P':'P','201X':'X','201A':'A','202S':'S','202L':'L'}
labels=['只按共同下行相关去重','按组合下行风险贡献折扣','按剔除BTC的残差势能转配','去重与残差联合','只以确认净卖出支持浮盈腿','下行风险平价','风险平价与残差，确认释放后接替','用一个风险贡献分数代替迭代求解，保持成交约束','简化为下行贡献与残差的单一分数']
def features(history):
    # 63 daily log returns including the completed decision close, BTC then contemporaneous members.
    x=history[:,0];y=history[:,1:]
    b=x-x.mean()
    beta=b@y/max(b@b,1.e-15)
    residual=(y-x[:,None]*beta)[-20:]
    pulse=np.tanh(residual.sum(0)/np.maximum(1.e-12,np.sqrt((residual**2).sum(0))))
    neg=np.minimum(0.,y)
    sigma=neg.T@neg/len(x)
    sd=np.sqrt(np.maximum(1.e-16,np.diag(sigma)))
    corr=np.corrcoef(neg.T)if len(sd)>1 else np.ones((len(sd),len(sd)))
    return sigma,np.nan_to_num(corr),pulse,beta

def parity(cov):
    # Risk-budgeting fixed point, equal component contributions, no cash is levered.
    s=np.sqrt(np.maximum(np.diag(cov),1.e-16))
    x=1./s;x/=x.sum()
    for _ in range(48):
        q=x*(cov@x)
        if min(q)<1.e-16:break
        if np.max(abs(q/q.mean()-1.))<1.e-9:break
        x/=np.sqrt(q/q.mean());x/=x.sum()
    return x

def plan(code,x,sigma,rho,pulse):
    n=len(x)
    if n<2:return x.copy()
    overlap=(np.maximum(rho,0.).sum(1)-1.)/(n-1)
    contribution=x*(sigma@x);total=contribution.sum()
    risk=contribution/max(total,1.e-15)
    if code=='E':return np.ones(n)/n
    if code=='X':return parity(sigma)
    if code=='A':v=parity(sigma)*np.exp(pulse)
    elif code=='D':v=x/(1.+overlap)
    elif code=='C':v=x*np.exp(-risk)
    elif code in ('R','P'):v=x*np.exp(pulse)
    elif code=='DR':v=x*np.exp(pulse)/(1.+overlap)
    elif code in ('S','L'):v=x*np.exp(pulse-risk)
    else:return x.copy()
    return v/v.sum()

def step(key,req,ok,cov,rho,pulse,held,pnl,pending,filled,prev,active,amp=1.):
    # prev is yesterday's active tilt, not a right inferred from a partial fill.
    code=rules.get(key,'')
    use=ok&(req>1.e-10)
    trace=np.zeros((len(req),10));trace[:,0]=req
    grant=req.copy();tilt=np.zeros_like(req)
    if code and use.sum()>=2:
        part=np.ix_(use,use)
        s=cov[part];x=req[use];mass=x.sum();w=x/mass
        desired=plan(code,w,s,rho[part],pulse[use])
        # 25% shrinkage towards the model; first step 2.5 points, 5 subsequently.
        aim=np.clip(.25*amp*(desired-w),-.25*w,.25*w)
        pace=np.where(active[use]&(prev[use]*aim>0),.05,.025)
        target=np.clip(prev[use]+np.clip(aim-prev[use],-pace,pace),-.25*w,.25*w)
        target=np.where(target*aim<=0,0.,np.sign(target)*np.minimum(abs(target),abs(aim)))
        give=np.maximum(-target,0.)*mass
        need=np.maximum(target,0.)*mass
        # No advance on outstanding reductions. Uncommitted original capacity may move to another leg.
        unclipped=np.minimum(give,np.maximum(0.,x-held[use]-pending[use]))
        free=unclipped.copy()
        if code in ('P','A','S'):
            free=np.minimum(free,filled[use])
            need=np.minimum(need,np.where(active[use]&(pulse[use]>0.),np.maximum(pnl[use],0.)/.52,0.))
        add=need*min(1.,sum(free)/max(sum(need),1.e-14))
        # Unused donor reduction stays cash. The basket cannot add passive risk on a rotation.
        candidate=x-give+add
        old=float(x@s@x);new=float(candidate@s@candidate)
        if new>old and new>1.e-16:candidate*=np.sqrt(max(0.,old)/new)
        grant[use]=candidate
        tilt[use]=target
        trace[use,2:]=np.column_stack((pulse[use],desired,w,give,free,need,add,x-candidate+add-give))
        assert candidate@s@candidate<=old+1.e-12
    trace[:,1]=grant
    assert np.min(grant,initial=0.)>=0. and sum(grant)<=sum(req)+1.e-10
    assert np.all((grant>0)==(req>0))
    return grant,tilt,trace