"""J28/J29. Fixed J25 inputs, no retrospective switch by calendar or basket."""
from .z8_j26_state import *
from . import z8_j24_native_r2 as n24,z8_j24_history as h24,z8_j24_segments as seg24
root=home.with_name('z8-j28-29r2_20261225')
testdir=root.with_name('z8-j28-29r2-check_20261225')
history=root.with_name('z8-j28-29r2-history_20261225')
native_dir=root.with_name('z8-j28-29r2-native_20261225')
audit=root.with_name('z8-j28-29r2-audit_20261225')
seg=root.with_name('z8-j28-29r2-segments_20261225')
primary=[];neighbors={};settings={}
for name,kind in [('J28','relative'),('J29','reward')]:
    ks=[]
    for n in (63,42,84):
        k=f'Z8.{name}-{kind}{n}@0.1.0';ks.append(k)
        settings[k]=dict(kind=kind,n=n)
    primary.append(ks[0]);neighbors[ks[0]]=ks[1:]
family=list(settings);refs=[j1,j25];probe=refs+primary
spec={j1:parent.spec[j1],**{k:(k,15)for k in [j25,*family]}}
cfg={k:parent.cfg[j1]for k in spec}
conditions=['normal','delay','half','stuck','thin','cross5']
def signals29(X,kind,n):
    g=np.log1p(X[:,2]);diff=g-np.log1p(X[:,1])
    r=diff if kind=='relative'else g
    den=(r if kind=='relative'else np.minimum(r,0.))**2
    agg=lambda x:np.r_[0.,np.cumsum(x)]
    z,d=agg(r),agg(den)
    numerator=z[n:]-z[:-n];vol=np.sqrt((d[n:]-d[:-n]).clip(1.e-18))
    return np.r_[np.zeros(n),np.tanh(np.maximum(0.,numerator)/vol)]
def support29():
    out=[]
    for c in cost:
        w=readw(home,c,'dyn25');X=old24.panel()[:,:3];days=old24.feeds()[0]
        excess=old24.solrisk(w,X,63)>0
        for k,p in settings.items():
            s=signals29(X,**p)
            for above in [True,False]:
                for ph,l,r in [('pre',0,982),('post',982,1300)]:
                    ix=np.flatnonzero((excess&((s>0)==above))[l:r])+l
                    out.append(dict(cost=c,key=k,phase=ph,positive=above,days=len(ix),episodes=int(sum(np.diff(np.r_[-3,ix])>1)),years=dict(Counter(days[i][:4] for i in ix))))
    return out
def make(w,X,p):
    desired=np.minimum(.5,old24.solrisk(w,X,63))*(1-signals29(X,**p))
    out=w.copy();held=0.;repeat=0
    for i,val in enumerate(desired):
        if val>held:
            held=min(val,held+(.1 if repeat else .05));repeat+=1
        else:
            held=max(val,held-.05);repeat=0
        if w[i,2]==0:held=0.;repeat=0
        out[i,2]*=1-held
    assert np.all(out[:,:4]>=0) and np.array_equal(out[:,[0,1,3,4,5,6]],w[:,[0,1,3,4,5,6]])and np.all(out<=w+1.e-12)and np.all(out[:,2]>=.50*w[:,2]-1.e-12)
    return out
def controls(c,raw):
    X=old24.panel()[:,:3]
    y={'dyn25':raw}
    par=old24.settings[j25]
    y[j25]=raw.copy()
    y[j25][:,2]*=guard24.factors(raw,old24.feeds()[1],np.zeros(len(raw)),np.zeros(len(raw),bool),X,par)
    for k,p in settings.items():
        v=make(raw,X,p)
        for stop in (982,1150):
            np.testing.assert_array_equal(v[:stop],make(raw[:stop],X[:stop-1],p))
        y[k]=v
    return y
def no_v(c,k,case,schedule):return np.ones(len(du.dates))
def engine(*args,**kw):
    return locally(guard24.engine,realized_schedule=no_v,spec=spec,cfg=cfg)(*args,**kw)
