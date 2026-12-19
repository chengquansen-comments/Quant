"""Causal sleeve allocation. All indices denote completed common closes."""
import numpy as np
from scipy.cluster.hierarchy import linkage,leaves_list
from scipy.spatial.distance import squareform

CENTERS=['A'+str(j) for j in range(1,8)]
EXTRA=['Dfactor','Dmrc','Dup','Dother','Dhedge','Tcov','Tdown','Tes','Tjoint','Rcapital','Rzero']
TRIALS=[k+q for k in CENTERS for q in ('','-lo','-hi')]+EXTRA
DELETE=['drop'+str(i) for i in range(8)]+['noShort','noLong']
HMODES=['no','trade','observe']
HCASES=[k+'-'+m for k in ('A0','A7') for m in HMODES]
CLONES=[k+'-'+m+str(n) for k in CENTERS for m in ('copy','near') for n in (2,5,10)]
ALL=['A0']+TRIALS+DELETE+HCASES+CLONES
def norm(a):return a/max(1e-20,a.sum())
def rms(a):return np.sqrt(np.mean(a*a,0))
def downside(a):return rms(np.minimum(a,0))
def estimate(r):
    x=r-r.mean(0)
    cov=x.T@x/len(r)
    vol=np.sqrt(cov.diagonal())
    floor=max(np.median(vol)*.5,1e-5)
    return .8*cov+np.diag(.2*vol**2+np.maximum(0,floor**2-vol**2))
def hrp(C):
    vol=np.sqrt(C.diagonal())
    dist=np.sqrt(np.clip((1-C/np.outer(vol,vol))/2,0,1))
    order=leaves_list(linkage(squareform(dist,checks=False),method='average'))
    w=np.ones(len(order))
    def var(ix):
        p=norm(1/vol[ix]**2)
        return p@C[np.ix_(ix,ix)]@p
    def bisect(ix):
        if len(ix)<2:return
        a,b=np.array_split(ix,2)
        va,vb=var(a),var(b)
        w[a]*=vb/(va+vb);w[b]*=va/(va+vb)
        bisect(a);bisect(b)
    bisect(order)
    return w
def erc(C):
    w=1/np.sqrt(C.diagonal())
    for _ in range(60):
        prev=w.copy()
        for j in range(len(C)):
            a=C[j,j];b=C[j]@w-w[j]*a
            w[j]=2/(np.sqrt(b*b+4*a)+b)
        if max(abs(w-prev))<1e-8:break
    return norm(w)
def beta(r,f):
    x=f-f.mean(0)
    b=np.linalg.lstsq(x,r-r.mean(0),rcond=1e-7)[0]
    return b,x@b
def solve(key,r,f):
    C=estimate(r); vol=np.sqrt(C.diagonal())
    if key=='A1':return norm(np.ones(len(C)))
    if key=='A2':return norm(1/vol)
    if key=='A3':return erc(C)
    if key=='A4':return hrp(C)
    b,common=beta(r,f)
    # Each leg pays for absolute factor overlap with the provisional inverse-vol book.
    loads=abs(b)*f.std(0)[:,None]
    burden=loads.T@(loads@norm(1/vol))
    return norm(1/np.sqrt(vol**2+burden))
def factors(clock,include=True):
    raw=np.array(clock['ratio'])-1
    m=raw[:,:3].mean(1)
    if include:
        at=clock['dates'].index('2025-09-05')
        m[at:]=raw[at:,:4].mean(1)
    so=np.array(clock['soxx'],float)
    return np.column_stack([m,np.nan_to_num(so[1:]/so[:-1]-1)])
def alloc(code,unit,clock):
    dates=clock['dates'];n=len(dates);cut=dates.index('2025-09-05')
    key=code.split('-')[0];method=key if key in CENTERS[:4] else 'A5'
    W=105 if code.endswith('-lo') else 147 if code.endswith('-hi') else 126
    mode=code.split('-')[-1]
    f=factors(clock,mode not in ('no','trade'))
    # Last eight SOXX closes unavailable. Use only trailing paired observations for fitting.
    valid=np.isfinite(np.array(clock['soxx'][1:],float))
    mult=4.
    if key=='A1':mult=3.8 if mode=='lo' else 4.2 if mode=='hi' else 4.
    keep=np.ones(8,bool)
    if key.startswith('drop'):keep[int(key[-1])]=False
    if key=='noLong':keep[6:]=False
    if key=='noShort':keep[4:6]=False
    clone=mode.startswith(('near','copy'))
    count=int(mode[4:]) if clone else 1
    values=np.zeros((n,8));base=values.copy();ratios=values.copy()
    budget=np.ones(8);run=np.zeros(8);cap=1.;streak=0
    dynamic=key in ['A6','A7',*EXTRA,*DELETE]
    for i in range(n):
        live=keep.copy()
        if i<cut or mode in ('no','trade','observe'):live[3]=False
        if not i or i==cut or i>=63 and dates[i][:7]!=dates[i-1][:7]:
            ids=np.flatnonzero(live)
            train=unit[max(0,i-W):i];ok=valid[max(0,i-W):i]
            y=train[ok][:,ids].copy()
            mapping=ids
            if clone:
                # Metadata coalescing is enabled only for A5-A7.
                copies=np.repeat(train[ok,4:5],count,axis=1)
                if mode.startswith('near'):
                    copies[:,1:]+=.03*train[ok,6:7]
                if method=='A5':y[:,list(ids).index(4)]=copies.mean(1)
                else:
                    mapping=np.r_[ids,np.repeat(4,count-1)]
                    y=np.column_stack([y,copies[:,1:]])
            a=solve(method,y,f[max(0,i-W):i][ok]) if i>=63 else norm(np.ones(len(mapping)))
            w=np.bincount(mapping,weights=a,minlength=8)
            if i>=cut and mode=='trade':
                w*=7/8;w[3]=1/8
        base[i]=w
        if dynamic and i>=63:
            R=unit[max(0,i-252):i].copy()
            if mode in ('no','trade'):R[:,3]=0.
            sample=R
            if key=='Dfactor':
                _,sample=beta(R[valid[max(0,i-252):i]],f[max(0,i-252):i][valid[max(0,i-252):i]])
            if key=='Dmrc':
                sample=R*(R@w)[:,None]
                sample=-np.maximum(sample,0)
            a,b=downside(sample),downside(sample[-21:])
            change=.60*np.clip(2*(a-b)/np.maximum(a+b,1e-12),-1,1)
            goal=1+np.minimum(change,0)
            if key=='Dup':goal+=np.clip(change,0,.20)
            # Same-direction confirmation, slower for sparse BTC and HYPE.
            delta=goal-budget;direction=np.sign(delta)
            run=np.where(np.sign(run)==direction,run+direction,direction)
            step=np.where(np.isin(np.arange(8),[0,3]),.0125,.025)
            step*=np.where(abs(run)>=3,2.,np.where(abs(run)==2,0.,1.))
            budget+=np.clip(delta,-step,step)
            if mode in ('no','trade','observe'):budget[3]=1.
            if key not in ('A6','Dfactor','Dmrc','Dup','Dother','Dhedge'):
                # Force the HYPE risk-only member to affect estimates without taking capital.
                riskw=w.copy()
                if mode=='observe' and i>=cut:riskw=riskw*7/8;riskw[3]=1/8
                p=R@riskw
                def risk(x):
                    if key=='Tcov':return x.std()
                    if key=='Tes':return max(0,-np.sort(x)[:int(np.ceil(len(x)*.05))].mean())
                    if key=='Tjoint':return max(downside(x),-x.min()/3)
                    return downside(x)
                lo,hi=risk(p),risk(p[-21:])
                target=1-.4*max(0,(hi-lo)/max(lo+hi,1e-12))
                sign=np.sign(target-cap)
                streak=streak+sign if np.sign(streak)==sign else sign
                move=.025 if abs(streak)==1 else 0 if abs(streak)==2 else .05
                cap+=np.clip(target-cap,-move,move)
            if key in ('Dother','Dhedge'):
                C=estimate(R);v=C@(w*np.maximum(0,1-budget))
                pick=(budget>=1-1e-9)&(w>0)
                if key=='Dhedge':pick&=v<0
                extra=norm(w*pick)*max(0,1-w@budget)
            else:extra=0
        else:extra=0
        ratios[i]=budget*cap
        values[i]=(w*budget+extra)*cap*mult
    # Next close activation. HYPE is eligible at the first actual basket decision.
    lag=np.maximum(0,np.arange(n)-1);lag[cut]=cut
    # At membership change avoid same-close use of today's budget update.
    values[cut]=base[cut]*ratios[cut-1]*mult
    return values[lag],base,ratios

