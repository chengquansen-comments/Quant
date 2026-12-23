"""Frozen daily quote-time inputs, no intraday signal or trade timing."""
from .z3_v35_replay_r2 import *
from . import z3_v35_replay_r2 as prev35
def observe(a,t,m,scale,step=5,guard=1):
    # Last complete minute ends at Beijing 07:59. The last 5m bucket is 4m.
    assert t>=1 and m-guard>t
    ids=np.r_[np.arange(t,m-guard,step),m-guard]-1
    assert ids.max()<m-guard and ids.min()==t-1
    px=a[ids,:4,3]
    assert np.isfinite(px).all() and np.all(px>0)
    r=np.diff(np.log(px),axis=0)
    u=np.linalg.norm(np.maximum(r,0),axis=0);d=np.linalg.norm(np.minimum(r,0),axis=0)
    net=np.log(px[-1]/px[0]);sd=np.maximum(scale*np.sqrt((m-guard-t)/1440.),1e-10)
    np.testing.assert_allclose(r.sum(axis=0),net,atol=1e-12)
    return np.column_stack([net,u,d,sd])
def signals(mkt,marks,step=5,guard=1):
    return np.asarray([observe(mkt[0],t,m,np.array(marks[i]['sigma']),step,guard) if t>=4320 else np.zeros((4,4)) for i,(t,m,o,e,dep) in enumerate(mkt[2])])
def support(ds,prices,marks):
    mkt=prices;data=signals(mkt,marks);out={}
    reference=read_json(prev35.ROOT18/'ledger.json')['paths'][B]
    for c in COST:
        plans=paths()[1]
        fn=prev35.compiler('normal')
        mt,dead=prev35.clock(mkt,marks,[B]*len(ds),False)
        fn.__globals__.update(policies=[B]*len(ds),vols=compute(mkt,ds),deadlines=dead,marks=marks,proxy=False)
        stats,b=fn(mt,ds,*plans[c],x.Z1.FEES[c],REF,seed=SIZE,fixed=True,full=True)
        np.testing.assert_allclose(b['nav'],reference[c]['nav'],rtol=1e-11)
        rows={}
        for order,cl in zip(b['orders'],b['classes'],strict=True):
            cat,i,submit,stop=cl
            j=order[2]
            if mkt[2][i][0]<4320:continue
            r,u,d,s=data[i,j]
            flags={'up':r>0,'upvol':u>d,'agree':r*(u-d)>0,'high':np.hypot(u,d)>s}
            for k,v in flags.items():
                for side in [cat,('bid' if order[4]>0 else 'ask')]:
                    key='/'.join(['pre' if ds[i]<HYPE else 'post',side,k,str(int(v))])
                    rows.setdefault(key,[]).append(i)
        out[c]={k:dict(n=len(v),days=len(set(v)),years=dict(Counter(ds[i][:4] for i in v)),groups=sum(j==0 or t-v[j-1]>5 for j,t in enumerate(v))) for k,v in rows.items()}
    return out
if __name__=='__main__':
    ds,plans=paths();mkt=tape();marks=read_json(feed35.INPUT)['rows']
    for k,v in support(ds,mkt,marks)['main'].items():
        if k.split('/')[1] in ('bid','ask'):print(k,v['n'],v['groups'])
