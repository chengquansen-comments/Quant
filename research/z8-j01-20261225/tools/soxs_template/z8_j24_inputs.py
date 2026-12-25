"""J22-J25, conditional research sleeves on top of the unmodified J01 clock."""
from .z8_j20_run import *
from . import z8_j20_run as m20,z8_j21_alignment as prior21,z8_j21_ledger as base21,z8_j21_events as event21
from . import z2_v7_directional_ma as mv
recent=mv.RECENT.parents[2]/'v7_20261210_close_inputs/recent_bounded/20261210T235103_020949Z'
root=home.with_name('z8-j22-25_20261225')
testdir=root.with_name('z8-j22-25-check_20261225')
history=root.with_name('z8-j22-25-history_20261225')
native_dir=root.with_name('z8-j22-25-native_20261225')
audit=root.with_name('z8-j22-25-audit_20261225')
settings={};primary=[];neighbors={}
for name,weak,fast,sol in [('J22',False,False,False),('J23',True,False,False),('J22-24',False,True,False),('J23-24',True,True,False),('J25',False,False,True)]:
    ks=[]
    for tag,beta,n in [('base',1.50,63),('lo',1.25,42),('hi',1.75,84)]:
        k=f'Z8.{name}-{tag}@0.1.0';ks.append(k)
        settings[k]=dict(weak=weak,fast=fast,sol=sol,beta=beta if not sol else None,look=n if sol else 5)
    primary.append(ks[0]);neighbors[ks[0]]=ks[1:]
family=list(settings);probe=[j1,*primary];refs=[j1]
spec={j1:parent.spec[j1],**{k:(k,15)for k in family}}
cfg={k:parent.cfg[j1]for k in spec}
focus=primary[2]
@lru_cache(None)
def feeds():
    ds=read_json(du.signal.sleeves/'ledger.json')['main']['dates']
    cal=du.u.official.x.PH.F.schedule(ds[0],ds[-1])
    prices,_,h=locally(mv.inputs,RECENT=recent)(cal)
    P=np.array([[prices[s][d] for s in mv.ETFS]for d in ds])
    return ds,P,{q.name:d for q,d in h.items()}
@lru_cache(None)
def panel24(c):
    ds,prices,_=feeds()
    raw=readw(home,c,'dyn25')
    ledger=[q for q in data(m20.root,'ledger')if q['key']==j1 and q['cost']==c]
    assert [q['day']for q in ledger]==ds[:-1]
    scale=np.r_[[float(q['vratio'])*(1-float(q['reserve']))for q in ledger],1.]
    expo=raw[:,4:]*scale[:,None]
    assert (expo[:,0]<=0).all() and (expo[:,1:]>=0).all()
    # SPY is not counted as a semiconductor contract. It participates in the V7 scalar only.
    beta=3*(-expo[:,0]+expo[:,1])
    both=(expo[:,0]<0)&(expo[:,1]>0)
    returns=panel()[:,:3]
    return raw,prices,beta,both,returns
def flags(P):
    avg=P.copy()
    avg[4:]=np.lib.stride_tricks.sliding_window_view(P,5,axis=0).mean(-1)
    weak=np.all(P<avg,axis=1)
    rising=np.r_[False,np.all(P[1:]>P[:-1],axis=1)]
    repair=rising&np.all(P>=avg,axis=1)
    return weak,rising,repair
def solrisk(b,x,n):
    excess=np.zeros(len(b))
    for i in range(n,len(b)):
        v=x[i-n:i];down=np.minimum(v,0.)
        sigma=np.sqrt((down**2).mean(0))
        load=sigma*b[i,:3]
        # Only SOL vs ETH, both present. Do not penalize a standalone leg.
        if min(load[1:])>1.e-10:
            excess[i]=max(0.,(load[2]-load[1])/(load[2]+load[1]))
    return excess
def support24():
    out=[]
    for c in cost:
        raw,P,beta,both,x=panel24(c);ds=feeds()[0];weak,rising,repair=flags(P)
        for k,v in settings.items():
            if v['sol']:
                scores=solrisk(raw,x,v['look'])
                active=(raw[:,1]>0)&(raw[:,2]>0)&(np.arange(len(raw))>=v['look'])
                masks={'excess':scores>0}
            else:
                high=beta>v['beta'];active=both
                masks={'above':high,'warning':high&weak,'repair':high&repair}
            for tag,mask in masks.items():
                for label,l,r in [('pre',0,982),('post',982,1300)]:
                    for side in [True,False]:
                        ids=np.flatnonzero((active&(mask==side))[l:r])+l
                        out.append(dict(key=k,cost=c,epoch=label,test=tag,side=side,days=len(ids),runs=int(sum(np.diff(np.r_[-3,ids])>1)),annual=dict(Counter(ds[i][:4]for i in ids))))
    return out
