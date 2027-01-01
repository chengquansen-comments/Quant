"""Closed-day pure calculation. No path, portfolio balances or future members in signal inputs."""
import numpy as np
from math import log,sqrt,tanh,fsum
from statistics import median
from .z8_msz_daily import regimes
from .z8_jmt_features import pressure
axes=['自身中期趋势','相对BTC趋势','向上波动优势','近月区间突破','中期强势中的短线回调','下跌后的反抽','冲高回吐后转弱','方向与成交量同向','相对强度加速','多周期趋势共振']
books=['领先减ALT留现','承接BTC突破','强弱竞争总额受限','风险偏离时减半','恶化时转现金','防守期压缩且扩张期加码','修复期提前加码','强币集中及尾部止损','强趋势独立扩张','弱市降风险强市延续']
drops=['删横截面分配','删BTC共同趋势','删成分广度','删自身方向','删相对强弱','删下行不对称','删该组特征','仅保留该组与市场许可','仅留方向与广度','仅保留该组信号']
omits=[{'split'},{'btc'},{'breadth'},{'own'},{'rel'},{'semi'},{'axis'},{'own','rel','semi','split'},{'axis','btc','rel','semi','split'},{'btc','breadth','own','rel','semi','split'}]
def indicators(tape,floors,bars,opens,last):
    t=[z for z in tape if z[0]<=last];mode=regimes(t,floors)
    b={};p=[];r=[];hi=False
    shocks=pressure([q[2] for q in t])
    for i,(d,_,v,*_) in enumerate(t):
        if p:r.append(log(v/p[-1]))
        p.append(v)
        if d not in mode:continue
        hi=v>max(p[-21:-1]) or hi and v>=fsum(p[-20:])/20
        move=log(v/p[-21])
        b[d]=(move,log(v/p[-6]),tanh(move/max(1e-12,sqrt(fsum(w*w for w in r[-20:])))),shocks[i],bool(hi and not mode[d]['bull']),mode[d]['blocked'],mode[d]['bull'])
    own=[]
    for data,op in zip(bars,opens,strict=True):
        data=[q for q in data if q[0]<=last]
        px=[];ret=[];vol=[];q={};sigma=pressure([r[1]for r in data])
        for i,(d,v,_,_,amount,*_) in enumerate(data):
            if px:ret.append(log(v/px[-1]))
            px.append(v);vol.append(amount)
            if d<op or i<66 or d not in b:continue
            def score(n):
                return tanh(log(v/px[-1-n])/max(1e-12,sqrt(fsum(x*x for x in ret[-n:]))))
            norm=max(1e-10,sqrt(fsum(x*x for x in ret[-20:])))
            up=fsum(max(0.,x)**2 for x in ret[-20:])
            asym=(2*up/norm**2-1.)
            m20=log(v/px[-21]);rel=tanh((m20-b[d][0])/norm)
            r5=log(v/px[-6]);ratio=tanh((r5-b[d][1])*2/norm)
            u=score(20);k=score(5);s=score(63)
            top=max(px[-21:-1]);bottom=min(px[-21:-1])
            loc=np.clip(2*log(v/bottom)/max(1e-10,log(top/bottom))-1,-1.,1.)
            peak=log(top/v)/norm
            flow=tanh(fsum(x*y for x,y in zip(ret[-20:],vol[-20:]))/max(1e-12,sqrt(fsum((x*y)**2 for x,y in zip(ret[-20:],vol[-20:])))))
            factors=[s,rel,asym,loc,tanh(s-k),tanh(k-u),tanh(1.-2*peak),flow,tanh(ratio-rel),(s+u+k)/3.]
            q[d]=(factors,u,rel,asym,sigma[i])
        own.append(q)
    return b,own
def panel(ds,info):
    b,own=info;n=len(own)
    z=np.zeros((len(ds),n,14));ok=np.zeros((len(ds),n),bool)
    ref=np.zeros((len(ds),7))
    for i,d in enumerate(ds):
        ref[i]=b[d]
        for j,f in enumerate(own):
            if d in f:
                v=f[d];z[i,j]=[*v[0],*v[1:]];ok[i,j]=True
    return ref,z,ok
def compute(panel,raw,budget,axis,recipe,remove=(),amp=1.):
    ref,z,ok=panel
    assert z.shape[:2]==raw[:,1:].shape and not np.any(raw[:,1:][~ok]>1e-9)
    own=0. if 'own'in remove else z[:,:,10]
    rel=0. if 'rel'in remove else z[:,:,11]
    asym=0. if 'semi'in remove else z[:,:,12]
    spec=np.zeros_like(ok,float) if 'axis'in remove else z[:,:,axis]
    den=2.*int('axis'not in remove)+sum(q not in remove for q in ['own','rel','semi'])
    local=(2.*spec+own+rel+asym)/max(den,1.)
    count=ok.sum(1)
    breadth=np.where(ok,np.sign(z[:,:,10]),0.).sum(1)/np.maximum(1,count)
    btrend=ref[:,2].copy()
    if 'btc'in remove:btrend.fill(0.)
    if 'breadth'in remove:breadth.fill(0.)
    scores=np.where(ok,local,0.)
    mean=scores.sum(1)/np.maximum(count,1)
    weight=2.+int('btc'not in remove)+int('breadth'not in remove)
    pulse=(2.*mean+btrend+breadth)/weight
    lead=np.where(ok,z[:,:,11],0.).sum(1)/np.maximum(count,1)
    if 'rel'in remove:lead.fill(0.)
    leadership=ref[:,4]*(1.-lead)*.5
    # Common clearance. Allocation and optional BTC requests never share released risk twice.
    cut=np.maximum(0.,-pulse);plus=np.maximum(0.,pulse)
    base=np.zeros(len(raw));cash=base.copy();extra=base.copy();rotate=base.copy()
    if recipe==0:cash=.5*leadership+.5*cut
    elif recipe==1:
        cash=.5*leadership+.5*cut;rotate=np.minimum(cash,.5*leadership)
    elif recipe==2:cash=.25*cut
    elif recipe==3:cash=.5*np.maximum(0.,btrend-mean)*.5+.25*cut
    elif recipe==4:cash=np.minimum(1.,2.*cut)
    elif recipe==5:cash=cut;extra=plus
    elif recipe==6:cash=.5*cut;extra=plus*(1.-ref[:,6])
    elif recipe==7:cash=cut;extra=.5*plus
    elif recipe==8:extra=plus
    elif recipe==9:cash=.5*cut+.5*leadership;extra=np.minimum(plus,np.maximum(0.,lead))
    else:raise ValueError(recipe)
    shock=np.maximum(ref[:,3],np.sort(z[:,:,13],1)[:,-2] if z.shape[1]>=2 else 0.)
    open_=np.clip((3.-shock)/1.75,0.,1.)*(ref[:,5]==0.)
    n=len(raw);s=np.zeros((n,3+z.shape[1]));previous=np.zeros(s.shape[1])
    wish=np.column_stack((cash,extra,rotate,local))*amp
    if 'split'in remove:wish[:,3:]=0.
    wish[:,:3]=np.clip(wish[:,:3],0.,1.)
    for j in range(n):
        # Reductions have two times the speed of restoration. Sparse authorizations draw 1/8 per step.
        row=previous+np.minimum(np.maximum(wish[j]-previous,[-.125,-.25,-.25]+[-.25]*z.shape[1]),[.25,.125,.125]+[.125]*z.shape[1])
        row[1:3]=np.minimum(row[1:3],open_[j])
        row[3:][(raw[j,1:]<=0.)|~ok[j]]=0.
        if not np.any(raw[j,1:]>0.):row.fill(0.)
        s[j]=row;previous=row
    rawalts=raw[:,1:];nom=rawalts.sum(1)
    focus=3. if recipe in [2,7]else 1.5
    pr=rawalts*np.exp(focus*s[:,3:])
    pool=nom*(1.-s[:,0])+np.minimum(nom,budget)*s[:,1:2].ravel()
    pool=np.minimum(pool,nom*(1.+open_))
    pr=np.divide(pr,pr.sum(1)[:,None],where=pr.sum(1)[:,None]>0.,out=np.zeros_like(pr))
    ceiling=rawalts*(1.+open_[:,None])
    desired=np.minimum(pool[:,None]*pr,ceiling)
    tail=np.maximum(0.,pool-desired.sum(1))
    free=ceiling-desired
    desired+=free*np.minimum(1.,tail/np.maximum(1e-12,free.sum(1)))[:,None]
    btc=np.minimum(np.maximum(0.,budget-raw[:,0]),nom*np.minimum(s[:,2],s[:,0]))
    if recipe!=1:btc*=0.
    out=np.column_stack((raw[:,0]+btc,desired))
    assert np.isfinite(out).all()and np.min(out)>=-1e-10 and not np.any(desired[rawalts==0.]>1e-10)
    assert np.max(out.sum(1)-raw.sum(1)-np.minimum(nom,budget)*s[:,1])<1.e-9
    return out,s
