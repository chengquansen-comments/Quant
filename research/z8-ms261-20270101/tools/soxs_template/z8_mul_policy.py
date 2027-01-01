"""Causal daily permission model. No filesystem access or signal creation from intraday bars."""
import numpy as np
def source(evidence,history,credit,offer,ignore=False):
    n=len(history)
    # Each eligible coin contributes identically. A positive stop is still a protective reduction.
    qty=evidence[:,:,1:4].sum(1).copy()
    if ignore:
        qty[:,0]+=qty[:,2];qty[:,2]=0.
    tagged=qty/np.maximum(1e-20,qty.sum(1))[:,None]
    ratio=np.zeros_like(qty)
    stress=np.zeros(n);weak=np.zeros(n);sync=np.zeros(n)
    for i in range(n):
        a=max(0,i-4)
        amounts=[]
        for plus,minus in credit[a:i+1,2:4]:
            amounts.append(max(0.,plus))
            for j,x in enumerate(amounts):
                repay=min(x,minus);amounts[j]-=repay;minus-=repay
        gross=sum(amounts)
        assert abs(gross-offer[i,6])<1e-9
        assert abs(max(0.,gross-offer[i,7])-offer[i,8])<1e-9
        if gross>1e-12:ratio[i]=np.array(amounts)@tagged[a:i+1]/gross
        if i>=22:
            rms=np.maximum(1.e-12,np.mean(history[i-21:i]**2,axis=0)**.5)
            stress[i]=min(1.,max(0.,min(-history[i]/rms)))
            weak[i]=min(1.,max(0.,-history[a:i+1,1].sum()/(rms[1]*5**.5)))
            sync[i]=max(stress[j]*(1.-(i-j)/5.)for j in range(a,i+1))
    assert np.all(ratio>=-1e-10)and np.all(ratio.sum(1)<=1.000001)
    return np.column_stack([ratio,tagged[:,0],stress,weak,sync])
def decide(k,inputs,offers,amp=1.,lag=False):
    n=len(inputs);y=np.zeros((n,3))
    last=0.
    for i,(profit,red,protect,now,day,weak,sync)in enumerate(inputs):
        long,brief=offers[i]
        if k=='253P':a,b=profit,red
        elif k=='254C':a,b=(1.-weak)*(1.-sync),weak*(1.-sync)
        elif k=='256L':a,b=0.,now*(1.-day)
        else:
            assert k in ('255J','255R')
            a,b=profit*(1.-weak),profit*weak+red
        a*=float(long>1e-10);b*=float(brief>1e-10)
        level=min(amp,1./max(1e-12,a+b));a*=level;b*=level
        grant=a*long+b*brief
        top=last+(.05 if last>1e-10 else .025)
        if k in ('255J','255R'):
            limit=grant-sync*max(grant-last,0.)
            if k=='255R':limit-=min(last,grant)*weak*sync
            top=min(top,max(0.,limit))
        r=min(1.,top/max(grant,1e-20))
        y[i]=[a*r,b*r,max(0.,1.-(a+b)*r)]
        last=grant*r
    if lag:
        y[1:]=y[:-1].copy();y[0]=[0.,0.,1.]
        for j in range(2):y[offers[:,j]<=1e-10,j]=0.
        y[:,2]=1.-y[:,:2].sum(1)
    assert np.allclose(y.sum(1),1.) and y.min()>=-1e-10
    return y
def apply_daily(ix,w,rows,turn,approved,path,rate,head):
    delta=w-np.vstack(([0.,0.,1.],w[:-1]))
    extra=np.sum(abs(np.einsum('ij,ijk->ik',delta,approved)),axis=1)
    complete=np.vstack((np.repeat([[0.,0.,1.]],head,axis=0),w))
    debit=np.r_[np.zeros(head),extra]
    net=np.einsum('ij,ijk->ik',complete,rows)
    gross=(complete*turn).sum(1)+debit
    idx=np.repeat(np.arange(len(complete)),np.diff(ix))
    partial=(complete[idx]*path).sum(1)
    partial-=debit[idx]*rate
    assert np.max(abs(partial[ix[1:]-1]-(net[:,:3].sum(1)-debit*rate)))<1e-9
    return net,gross,debit,partial
def mark(ix,parts):
    ret=parts[ix[1:]-1];common=np.r_[1.,np.cumprod(1.+ret)]
    idx=np.repeat(np.arange(len(ret)),np.diff(ix))
    cal=np.r_[1.,common[idx]*(1.+parts)]
    assert min(cal)>0. and np.allclose(cal[ix],common)
    return common,cal
def match(ix,raw,shadow,target,cut,dev):
    v=raw[ix[cut+1:dev+1]-1];diff=shadow[ix[cut+1:dev+1]-1]-v
    sigma=lambda t:np.std(v+t*diff,ddof=1)*252**.5
    a=0.;b=1.
    if (sigma(a)-target)*(sigma(b)-target)<=0.:
        for _ in range(32):
            mid=(a+b)/2
            if (sigma(a)-target)*(sigma(mid)-target)<=0.:b=mid
            else:a=mid
    t=min((a,b),key=lambda q:abs(sigma(q)-target))
    return t,sigma(t)/target-1.