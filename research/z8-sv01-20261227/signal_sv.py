"""SV01. Daily failed-breakout research; no live imports or mutable registration in signal math."""
import numpy as np
BASE='Z8.J01-vote-style25@0.1.0'
def ident(tag):return 'Z8.SV01-'+tag+'@0.1.0'
K=ident('failure')
# Each row changes one question relative to the frozen primary, unless explicitly noted.
spec={
 BASE:dict(mode='off'),K:{},
 ident('new'):dict(mode='new'),ident('stock'):dict(mode='stock'),
 ident('no-energy'):dict(energy=False),ident('no-market'):dict(market='none'),
 ident('unit-beta'):dict(market='unit'),ident('slow'):dict(recovery='wait'),
 ident('repair'):dict(recovery='price'),ident('no-break'):dict(mode='negative'),
 ident('heat'):dict(mode='heat'),ident('weak-both'):dict(mode='pair'),
 ident('SOXX'):dict(gauge=0),ident('SMH'):dict(gauge=1),
 ident('short15'):dict(high=15),ident('long30'):dict(high=30),
 ident('watch3'):dict(watch=3),ident('watch7'):dict(watch=7),
 ident('beta42'):dict(span=42),ident('beta84'):dict(span=84),
 ident('step2'):dict(step=.02),ident('step3'):dict(step=.03)}
family=list(spec)
neighbors=family[-8:]
def factors(prices,market,high=21,watch=5,span=63):
    """Inputs are logarithms of closes. No endpoint after the decision is visible."""
    P=np.asarray(prices);n=len(P)
    r=np.diff(P.mean(1),prepend=P[0].mean());m=np.diff(market,prepend=market[0])
    delta=np.diff(P,axis=0,prepend=P[:1])
    def roll(x,w):return np.lib.stride_tricks.sliding_window_view(x,w,axis=0)
    def rms(x):return np.r_[np.zeros(20),np.sqrt((roll(x,21)**2).mean(1))]
    up=rms(r.clip(0));dn=rms(r.clip(max=0))
    adverse=np.r_[np.zeros(5,bool),(up[5:]<up[:-5])&(dn[5:]>dn[:-5])]
    h=np.full_like(P,np.nan)
    h[high:]=roll(P,high)[:-1].max(2)
    new=(P>h).any(1)
    last=-1;anchor=np.full(n,-1);fail=np.zeros(n,bool)
    for t in range(n):
        if last>=0 and t-last<=watch:
            anchor[t]=last
            fail[t]=np.all(P[t]<h[last])
        if new[t]:last=t
    a=roll(m[1:],span)[:-1];b=roll(r[1:],span)[:-1]
    x=a-a.mean(1,keepdims=True);y=b-b.mean(1,keepdims=True)
    beta=np.r_[np.zeros(span+1),(x*y).sum(1)/np.maximum((x*x).sum(1),1e-14)]
    return dict(returns=r,market=m,coef=beta,resid=r-beta*m,up=up,down=dn,adverse=adverse,
                anchor=anchor,fail=fail,new=new,bounce=(delta>0).all(1))
def signal(px,market,raw,mode='main',high=21,watch=5,span=63,energy=True,
           recovery='relative',step=.025,market_type=None):
    f=factors(px,market,high,watch,span)
    n=len(px);r=f['returns'];err=f['resid']
    if market_type=='unit':err=r-f['market']
    if market_type=='none':err=r
    size=3*(raw[:,1]-raw[:,0])
    inc=np.diff(size,prepend=size[0])>1.e-10
    free=(size>1e-10)&(abs(raw[:,2])<1.e-10)&(np.arange(n)>=85)
    if mode=='pair':free &= (raw[:,0]<-1e-10)&(raw[:,1]>1e-10)
    risk=free&(r<0)&(err<0)
    if mode!='negative':risk&=f['fail']
    if mode=='heat':risk&=f['adverse']
    if mode=='off':risk[:]=False
    action=np.zeros(n,int);allow=np.ones(n);tranche=0;streak=0;age=0;back=0
    for t in range(n):
        if not free[t]:
            if tranche:action[t]=5
            tranche=streak=age=back=0
        elif risk[t]:
            streak+=1;age=back=0
            boost=(streak>=2 and (not energy or f['adverse'][t]))
            if streak==1 and inc[t] and mode!='stock' and not tranche:
                tranche=1;action[t]=1
            elif boost and mode!='new' and tranche<3:
                tranche+=1;action[t]=2
        else:
            streak=0;age+=1
            ok=bool(f['bounce'][t] and (err[t]>0 or recovery=='price'))
            back=back+1 if ok else 0
            if tranche>0 and (back>=(2 if recovery=='wait' else 1) or age>=5):
                action[t]=3 if back>=(2 if recovery=='wait' else 1) else 4
                tranche-=1
        allow[t]=1.-tranche*step
    return f|dict(eligible=free,increment=inc,risk=risk,action=action,mult=allow)
def policy(P,M,w,k):
    p=dict(spec[k])
    p['market_type']=p.pop('market',None)
    g=p.pop('gauge',None)
    px=P if g is None else P[:,[g,g]]
    return signal(px,M,w,**p)
def path_bank(P,M,w):
    return np.stack([policy(P,M,w,k)['mult'] for k in family])
def apply(bank,key,plan=None,case='normal'):
    state=key;target=[]
    for i in range(bank.shape[1]):
        state=(plan or {}).get(i,state)
        target.append(bank[family.index(state),i])
    a=np.array(target)
    if case in ('delay','lag1','vlag'):a=np.r_[1.,a[:-1]]
    if case in ('vhalf','vstale'):
        used=1.;wait=0
        for i,t in enumerate(a):
            if case=='vhalf':used+=.5*(t-used)
            elif t<used-1e-12 and wait<2:wait+=1
            else:used=t;wait=0
            a[i]=used
    return a

