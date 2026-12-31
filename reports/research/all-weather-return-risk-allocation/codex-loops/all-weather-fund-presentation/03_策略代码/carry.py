"""完整保留原始延期，包括少数原目标为零的情况。"""
import numpy as np
import portfolio as a
EQ=[0,5];GROUPS=[EQ,[1,2],[3],[4]]
def raw(q):
    x=q[:,:6].copy();x[:,4]=q[:,7];return x
def protected(i,q):
    return a.st.protected(q,a.guard[marks[i]],.5)
def rc(i,w):
    return 0. if w[:6].sum()<1.e-12 else a.rc(w,covs[i])
def make(i,w):
    # Reject borrowing. Individual group overflow goes to bills.
    y=w.copy()
    assert y.min()>=-1.e-9 and y.sum()<=1.+1e-9
    y=np.maximum(y,0.)
    for g,c in zip(GROUPS,[.65,.65,.3,.3]):
        if y[g].sum()>c:y[g]*=c/y[g].sum()
    cap=a.limit[i]
    if rc(i,protected(i,y))>cap+1.e-10:
        l,h=0.,1.;s=y[EQ].copy()
        for _ in range(40):
            m=.5*(l+h)
            y[EQ]=s*m
            if rc(i,protected(i,y))<=cap+1.e-10:l=m
            else:h=m
        y[EQ]=s*l
    q=protected(i,y)
    assert rc(i,q)<=cap+2.e-9 and q[6]+q[4]>=y[4]-1.e-9
    return np.r_[q,y[4],rc(i,q),cap]
def pack(z):return np.stack([make(i,q) for i,q in enumerate(z)])
def norm(x):return x/x.sum() if x.sum()>0 else np.zeros_like(x)
def carry(walk,diag):
    global W,marks,days,X,covs
    k='延期参考'
    t=len(a.cl)-1
    next_q=a.target('FIRST',len(a.marks),t,a.cl[-253:],a.ret[-210:])
    W=raw(np.vstack([walk,next_q[:10]]))
    marks=np.r_[a.marks,t];X=a.cl;days=a.dates
    covs=np.array([a.st.covariance(a.ret[u-209:u+1],.25)*252 for u in marks])
    a.limit=np.r_[a.limit,a.goals[-1]['limit']]

    # Reconstruct actual inventory for the monthly sell decision, then cross-check against replay.
    scale=.5
    u=np.zeros(6);cash=nav=1.e5;held=np.zeros(6)
    prior=np.zeros(6,bool);pending=None;rawdbc=0.
    seq=[];navs=[]
    lookup={t:i for i,t in enumerate(marks)}
    for t in range(a.start-1,len(days)+a.start):
        if t>=a.start:
            cash*=a.op[t,6]/X[t-1,6]
            if pending is not None:
                u,cash,_,_=a.st.settle(u,cash,pending,a.op[t,:6],.001)
                pending=None
            cash*=X[t,6]/a.op[t,6]
            nav=cash+u@X[t,:6];navs.append(nav);held=u*X[t,:6]/nav
        if t in lookup:
            i=lookup[t];q=W[i].copy()
            hit=~prior
            hit[4]=False
            add=(held-q).clip(min=0)*hit*scale
            buys=(q-held).clip(min=0);buys[4]=0
            free=max(0.,1-q.sum());available=free+buys.sum()
            if add.sum()>available:add=norm(add)*available
            fund=norm(buys)*max(0.,add.sum()-free)
            z=make(i,q+add-fund)
            prior=(z[:6]>q+1.e-9)&(add>0)
            seq.append(z);rawdbc=z[7];pending=z[:6]*nav/X[t,:6]
            diag.append(dict(key=k,signal=a.days[t],request=add.sum(),kept=np.minimum(add,(z[:6]-q).clip(min=0)).sum(),displaced=fund.sum(),active=int(prior.sum())))
        elif t<len(X)-1 and a.guard[t]!=a.guard[t-1] and rawdbc>0:
            pending=u.copy()
            w4=min(held[4],rawdbc*.5) if a.guard[t] else held[4]+max(0,min(rawdbc-held[4],.30-held[4],cash/nav))
            pending[4]=nav*w4/X[t,4]
    return np.stack(seq),np.array(navs)
