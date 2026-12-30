"""Pure order-independent clearing of three spot-direction requests. No I/O."""
import numpy as np

def clear(total, priorities, limits):
    """Capped proportional allocation. Exhausted or ineligible bids do not receive a second allocation."""
    w=np.asarray(priorities,float)
    caps=np.asarray(limits,float)
    assert total>=0 and min(caps)>=0 and min(w)>=0
    out=np.zeros(len(w))
    for _ in range(len(w)):
        left=total-sum(out)
        w=np.where(out<caps-1.e-13,w,0.)
        if left<=1.e-13 or sum(w)==0.:break
        out+=np.minimum(caps-out,left*w/sum(w))
    assert max(out-caps)<=1.e-12 and sum(out)<=total+1.e-12
    return out

def compete(scores,coef,old_total,amount,mode,prev,step,cap=1/3,power=1.):
    """Shared risk envelope, no fixed HYPE claim. Only the unfilled quota may remain in cash."""
    s=np.asarray(scores,dtype=float)
    if mode=='best2':pool=sum(sorted(s)[-2:])
    elif mode=='average':pool=2*sum(s)/3
    elif mode=='prior':pool=old_total if old_total>0 else s[2]
    elif mode=='ceiling':pool=amount
    else:raise ValueError(mode)
    pool=min(pool,amount)
    limits=np.minimum(s,amount*np.array([.5,.5,cap]))
    # Common warm-up with the active ETH and SOL book at the seam; new HYPE starts at zero.
    limits=np.minimum(limits,np.asarray(prev)+amount*np.array([.5,.5,cap])*step)
    x=clear(pool,np.asarray(coef)*s**power,limits)
    return x,pool

def share(plan,scores,original,cap_h,eligible,mode,step):
    """Let a positive HYPE bid compete for the weak legs' released budget, after all original vetoes."""
    out=original.copy();gates=np.zeros(3);last=np.zeros(3);prior=0.
    for i,signal in enumerate(scores):
        b=plan[i,1:]
        move=.35*np.maximum(0.,-signal)-gates
        pace=np.array([.1,.1,.05])*np.where(move*last>0.,2.,1.)
        gates+=np.clip(move,-pace,pace)
        gates[b<=1.e-10]=0.
        last=np.where(b>1.e-10,move,0.)
        z=b*(1.-gates)
        old=original[i,1:]
        if not eligible[i] or b[2]<=1.e-10 or signal[2]<=0.:
            prior=0.;continue
        # Never recycle HYPE's own discount. The third leg cannot manufacture a sale.
        give=sum(b[:2]-z[:2])
        already=np.maximum(old[:2]-z[:2],0.)
        filled=sum(already)
        weights=b*np.maximum(signal,0.)
        if give<=1.e-12 or weights[2]<=1.e-12:
            prior=0.;continue
        source=min(give,filled) if mode=='same' else give
        wish=source*weights[2]/sum(weights)
        room=max(0.,min(1.35*b[2],cap_h[i])-old[2])
        if mode=='third':room=min(room,max(0.,sum(b)/3-old[2]))
        award=min(room,wish,prior+step*b[2])
        slack=0. if mode=='same' else max(0.,give-filled)
        cost=max(0.,award-slack)
        if cost>1.e-12:
            assert cost<=filled+1.e-10
            out[i,1:3]-=already*(cost/filled)
        out[i,3]+=award;prior=award
        assert np.all(out[i,1:]>=-1.e-12)
        assert sum(out[i,1:])<=sum(b)+1.e-10
        if mode=='same':assert abs(sum(out[i])-sum(original[i]))<=1.e-10
    np.testing.assert_array_equal(out[:,0],original[:,0])
    return out

