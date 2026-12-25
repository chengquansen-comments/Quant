"""J18-20. Incremental allocation conditional on the unchanged daily signal and 355 cuts."""
from .z8_j17_run import *
from . import z8_j17_run as prior17,z8_j20_math as math20
from functools import lru_cache
root=home.with_name('z8-j18-20_20261225')
testdir=root.with_name('z8-j18-20-check_20261225')
history=root.with_name('z8-j18-20-history_20261225')
native_dir=root.with_name('z8-j18-20-native_20261225')
audit=root.with_name('z8-j18-20-audit_20261225')
j17=prior17.primary[-1];cash0=prior17.family[-1]
controls20=[j1,j17,cash0];refs=[j1]
settings={};primary=[];neighbors={}
for n,mode in [(18,'market'),(19,'expect'),(20,'marginal')]:
    ks=[]
    for window in (63,42,84):
        k=f'Z8.J{n}-{mode}{window}@0.1.0'
        settings[k]=dict(method=mode,n=window);ks.append(k)
    primary.append(ks[0]);neighbors[ks[0]]=ks[1:]
for mode in ['crypto','nominal','full','same']:
    settings['Z8.J20-'+mode+'@0.1.0']=dict(method=mode,n=63)
family=list(settings);focus=primary[-1];probe=[*controls20,*primary]
spec={j1:parent.spec[j1],**{k:(k,15)for k in [j17,cash0,*family]}}
cfg={k:parent.cfg[j1] for k in spec}
@lru_cache(None)
def panel():
    tape=du.inputs.cached();a,f,terms=tape[:3]
    times=np.array([v[3]-1 for v in terms])
    v=np.vstack([a[0,:4,0],a[times,:4,3]])
    fee=np.add.reduceat(f[:,:4],[v[0] for v in terms],axis=0)
    assert np.isfinite(v).all()and np.min(v)>0
    x=(v[1:]-fee)/v[:-1]-1.
    x[(v[1:,3]==1)|(v[:-1,3]==1),3]=np.nan
    assert np.isfinite(x[:,:3]).all() and np.isfinite(x[982:]).all()
    return x
@lru_cache(None)
def inputs(c):
    ds,cuts,b,orig=source0(c);S=signal(st.diagnostic.load(),cuts,25)
    cash=st.alloc.generate(b,S,'cash',.35)
    np.testing.assert_array_equal(cash,readw(prior17.root,c,cash0))
    book=[q for q in data(prior17.root,'ledger')if q['key']==j1 and q['cost']==c]
    assert [q['day']for q in book]==ds[:-1]
    # PnL through close i, never a term ending after i.
    back=np.array([(float(q['v7'])+float(q['third']))/float(q['equity'])for q in book])
    scale=np.r_[1.,[(1-float(q['reserve']))*float(q['cratio'])for q in book]]
    return ds,b,cash,orig,S,panel(),back,scale
def support20():
    ds,b,z,o,S,x,B,sc=inputs('main')
    out=[]
    first=np.flatnonzero(np.isfinite(x[:,3]))[0]
    for n in (42,63,84):
        for phase,l,r in [('pre',n,982),('post',max(982,first+n),1300)]:
            stats={}
            for i in range(l,r):
                if sum(b[i,1:4]-z[i,1:4])<=1.e-10:continue
                m=x[i-n:i].copy()
                if i<982:m[:,3]=0.
                q=m@z[i,:4]+B[i-n:i]/sc[i]
                risk=math20.gradient(m,q)[1:].clip(0.)
                u=b[i,1:4];v=z[i,1:4]
                signs={'market':[np.prod(1+m[:,:3 if i<982 else 4].mean(1))>1],
                      'edge':math20.win_payoff(m[:,1:])>0,'room':risk*v<(risk@u/max(1,(u>0).sum()))}
                for key,sign in signs.items():
                    for j,val in enumerate(sign):
                        if key!='market' and not u[j]>0:continue
                        stats.setdefault((key,j,bool(val)),[]).append(i)
            for (key,j,side),ids in stats.items():
                out.append(dict(n=n,phase=phase,test=key,asset='all' if key=='market'else 'ESH'[j],side=side,days=len(ids),runs=int(sum(np.diff(np.r_[-5,ids])>1)),years=dict(Counter(ds[i][:4] for i in ids))))
    return out
