"""Causal trend features, executed marginal receipts and desired caps. No account IO."""
import numpy as np
def panel(p,ratios,ok,phase):
    # Inputs are completed daily observations at the common close. No next phase in any feature.
    n=len(phase);out=np.zeros((n,12))
    start=-1;travel=0.;peak=0.;startF=-1
    for i in range(n):
        ph=phase[i]
        if ph==0:
            if i==0 or phase[i-1]!=0:
                start=i;travel=0.;peak=p[i];startF=-1
            else:travel+=abs(p[i]-p[i-1])
        elif ph==1 and start>=0:
            if startF<0:startF=i
            travel+=abs(p[i]-p[i-1])
        else:
            start=-1;travel=0.;peak=0.;startF=-1
        net=0.;hold=0.
        if start>=0:
            peak=max(peak,p[i])
            net=p[i]-p[start]
            hold=max(0.,net)/max(1.e-12,peak-p[start])
        eff=min(1.,max(0.,net)/max(1.e-12,travel))
        r=np.diff(p[max(0,i-5):i+1]);sq=r*r
        balance=np.dot(np.sign(r),sq)/max(1.e-15,sum(sq)) if len(r)==5 else 0.
        visible=ratios[i][ok[i]&np.isfinite(ratios[i])]
        volume=float(np.median(visible)) if len(visible)else 0.
        score=(eff*max(0.,balance))**.5*min(1.,volume)
        age=i-start+1 if start>=0 else 0
        ext=i-startF+1 if startF>=0 else 0
        out[i]=ph,start,age,ext,eff,balance,volume,score,hold,net,len(visible),travel
    return out
def receipts(prior,now,native,first,approved):
    # Express quantities at previous marks. Cover the entire native target and existing inventory first.
    side=np.sign(first)
    same=lambda w:np.maximum(0.,w*side)
    left=np.maximum(same(prior),same(native))
    return np.minimum(abs(first),np.maximum(0.,np.minimum(same(now),same(approved))-left))*side
def request(k,row,cash,cap,fixed,prior,peak):
    ph,_,age,ext,eff,bal,vol,score,retained=row[:9]
    if ph==0:
        rate={'266P':0.,'267M':fixed,'267C':score,'268F':score,'269L':eff}.get(k,0.)
        # A partial pilot can unlock only the portion evidenced by inventory increases.
        second=min(cap,cash)*rate if age>=2 else 0.
        return cap,second,0.
    if ph==1 and k in ('268F','269L')and 1<=ext<=5 and peak>1.e-10:
        f=retained if k=='268F' else eff
        return 0.,0.,min(prior,peak*(6.-ext)/5.*f)
    return 0.,0.,0.
