"""Pure incremental transfers and Euler attribution. Inputs are already observable by the decision."""
import numpy as np
def gradient(X,y):
    d=np.minimum(0.,y)
    sd=np.sqrt(np.mean(d*d))
    return (d@X)/(len(d)*sd) if sd>1.e-12 else np.zeros(X.shape[1])
def win_payoff(x):
    p=np.mean(x>0,axis=0)
    up=np.maximum(x,0).mean(0);dn=np.maximum(-x,0).mean(0)
    gain=np.divide(up,p,out=np.zeros_like(p),where=p>0)
    loss=np.divide(dn,1-p,out=np.zeros_like(p),where=p<1)
    expect=gain*p-loss*(1-p)
    risk=np.sqrt((np.minimum(0,x)**2).mean(0))
    return expect/np.maximum(1.e-10,risk)
def bounded(ask,basis,limit):
    left=limit.copy();result=left*0
    for _ in range(3):
        score=basis*(left>1.e-12)
        if score.sum()<1.e-12 or ask<=1.e-12:break
        inc=np.minimum(left,ask*score/score.sum());left-=inc;ask-=inc.sum();result+=inc
    return result
def decide(x,back,b,z,orig,signal,prior,repeat,method):
    # x is a synchronized historical panel. z is 355 after the reduction and before the transfer.
    own,rel=signal[1:].T
    quality=np.maximum([rel[0],own[1],min(own[2],rel[2])],0.)
    if abs(b[3]-orig[3])>1.e-12:quality[2]=0.
    u=b[1:4];w=z[1:4];pool=max(0.,sum(u-w))
    enabled=(u>1.e-10)&(quality>0)
    step=np.array([.10,.10,.05])
    limit=np.minimum((1.35*u-w).clip(0),u*(prior+step*(1+(repeat>0))))
    limit*=enabled
    score=quality*u
    r=x@z[:4]+back
    marg=gradient(x,r)[1:]
    if method=='crypto':marg=gradient(x,x@z[:4])[1:]
    if method=='nominal':marg=np.ones(3)
    positive=marg.clip(0.)
    cap=positive@u/max(1,(u>1.e-10).sum())
    room=np.where(positive>1.e-12,np.maximum(0,cap/np.maximum(positive,1.e-12)-w),limit)
    market=x.mean(1) if np.any(x[:,3]) else x[:,:3].mean(1)
    if method=='market':
        m=market
        result=bounded(pool if np.prod(1+m)>1 else 0.,score,limit)
    elif method=='expect':
        result=bounded(pool,win_payoff(x[:,1:]).clip(0)*u,limit)
    else:
        risk_room=np.minimum(room,limit)
        result=bounded(pool,risk_room,risk_room)
        if method=='same':result=bounded(result.sum(),score,limit)
        if method=='full':result+=bounded(max(0,pool-result.sum()),score,(limit-result).clip(0))
    ratio=np.divide(result,u,out=np.zeros(3),where=u>1.e-10)
    meta=np.r_[pool,result.sum(),np.prod(1+market)-1,win_payoff(x[:,1:]),marg,cap,room,result]
    return result,ratio,meta
def allocate(b,cash,orig,S,X,B,scale,n,method,firstH):
    w=cash.copy()
    traces=np.zeros((len(w),16));prior=np.zeros(3);repeat=prior.copy()
    for i in range(len(w)):
        has=i>=firstH
        if i<n or not np.isfinite(X[i-n:i,:4 if has else 3]).all():
            prior[:]=0.;repeat[:]=0.;continue
        x=X[i-n:i].copy()
        if not has:
            x[:,3]=0.
            assert b[i,3]==0
        # A zero HYPE column before inclusion has no marginal weight and is excluded from market breadth.
        incr,q,meta=decide(x,B[i-n:i]/scale[i],b[i],cash[i],orig[i],S[i],prior,repeat,method)
        w[i,1:4]+=incr;traces[i]=meta
        repeat=np.where(q>1.e-10,repeat+1,0);prior=q
    assert (w>=cash-1.e-10).all() and (w[:,1:4]<=1.35*b[:,1:4]+1.e-10).all()
    assert np.all(w[b==0]==0.) and np.all(w[:,1:4].sum(1)<=b[:,1:4].sum(1)+1.e-10)
    return w,traces
def realized(pieces):
    # Columns 0:4 coins, then V7 and third sleeve. Contributions sum to total downside deviation.
    total=pieces.sum(1);down=total.clip(max=0.)
    e=gradient(pieces,total)
    sd=np.sqrt(np.mean(down**2))
    np.testing.assert_allclose(e.sum(),sd,atol=1.e-12)
    pos=e[:4].clip(0.);share=pos/max(1.e-15,pos.sum())
    d=down<0;loss=(-pieces[d,:4]).clip(0);pool=loss.sum(1)
    live=pool>1.e-10
    return dict(**{k:v for k,v in zip(('btc','eth','sol','hype','v7','third'),e)},risk=sd,down_days=d.sum(),crypto_loss_days=live.sum(),
        share=share.max(),largest='BTC ETH SOL HYPE'.split()[np.argmax(share)],hhi=share@share,absrisk=pos.max(),accountshare=pos.max()/max(1.e-15,e.clip(0).sum()),
        loss_weighted=loss.max(1).sum()/max(1.e-15,pool.sum()),daily_top=(loss[live].max(1)/pool[live]).mean())
