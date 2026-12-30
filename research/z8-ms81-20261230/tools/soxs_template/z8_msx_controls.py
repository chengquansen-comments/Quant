"""Frozen secondary replay. Use a new execution, never splice the returns of winning versions."""
from .z8_msx_run import *
K=U
def masks(k):
    def delta(c,tag):return np.diff(np.log(get(c,tag)['nav']/get(c,'69L')['nav']))
    out=m.d.locally(counter.cuts,delta=delta)(k)
    feb=(dates.index('2024-02-01'),dates.index('2024-03-01'))
    out['bothEvents']=[feb,*out['crisis']]
    return out
def walk(mode):
    universe=['81',*centers];route=[trials['81']]*N;steps=[]
    for i in range(504,N,126):
        l=0 if mode=='expand'else max(0,i-505)
        end=min(i+126,N)
        score=lambda k:min(z.metric(get(c,k),l,i-1)['calmar']for c in COST)
        key=max(universe,key=score)
        route[i:end]=[trials[key]]*(end-i)
        steps.append(dict(train=dates[l],trainEnd=dates[i-1],first=dates[i],until=dates[end],key=key,score=score(key)))
    return route,steps
def stress(c):
    for k in picks():
        for s in ['stuck','single','exOil','native']:
            x,t=late(c,k,s)
            h.store(E/f'{s}-{c}-{k}.npz',**x,**t)
            print(c,k,s,flush=True)
@lru_cache(24)
def scaled(c,k,f):
    if k=='69J':return full(c,'81',scale=f,route=[Test(joint=True,ceiling=.95)]*N)[0]
    return full(c,'81'if k=='69L'else k,scale=f)[0]
def worker(c):
    eq=[];restore=[];forward=[]
    matched=m.d.locally(counter.match,U=K,get=get,resized=scaled)
    for k in picks():
        for b,ph in [('69L','full'),('69L','post'),('69L','pre'),('69J','full')]:eq.append(matched(c,k,b,ph))
        print(c,k,'equal',flush=True)
        cached={}
        for label,sp in masks(k).items():
            sig=tuple(map(tuple,sp))
            if sig not in cached:
                r=[trials[k]]*N
                for l,t in sig:r[l:t]=[trials['81']]*(t-l)
                v=full(c,k,route=r)[0]
                np.testing.assert_allclose(v['nav'][:sig[0][0]+1],get(c,k)['nav'][:sig[0][0]+1],rtol=1.e-10)
                name=f'omit-{c}-{k}-{label}.npz';h.store(K/name,**v)
                cached[sig]=v,name
            v,name=cached[sig]
            for ph in ['full','pre','post']:restore.append(dict(cost=c,key=k,case=label,file=name,**compare(v,get(c,'69L'),ph)))
        print(c,k,'ablate',flush=True)
    for label in ('expand','roll'):
        route,parts=walk(label)
        x=full(c,'81',route=route)[0]
        np.testing.assert_allclose(x['nav'][:505],get(c,'69L')['nav'][:505],atol=1.e-9)
        h.store(K/f'{label}-{c}.npz',**x)
        for b in ['69L','69J']:
            for t in [dict(key='combined',first=dates[504],until=dates[-1]),*parts]:
                i,j0=dates.index(t['first']),dates.index(t['until'])
                v=z.metric(x,i,j0);y=z.metric(get(c,b),i,j0)
                forward.append(dict(method=label,ref=b,cost=c,first=t['first'],end=t['until'],key=t['key'],**v,otherCM=y['calmar'],relative=v['multiple']/y['multiple']-1))
    for name,rows in [('equal',eq),('restore',restore),('walk',forward)]:tab(K/f'{name}-{c}.csv',rows)
def run():
    valid(P)
    with ProcessPoolExecutor(2)as ex:
        for dest,func,notes in [(E,stress,dict(cases=['stuck','single','exOil','native'])),(K,worker,dict(groups={k:masks(k)for k in picks()},forward=[walk(mode)[1]for mode in ('expand','roll')],method='逐版本逐日保留冻结信号状态，按各自时点切换申请，不重置成交及在途。先按完整名义匹配，最多四步，高侧缩小，容差0.001；另列逐仓归因。使用原14段，另核撤销2024年2月与11月，保留原余量。'))]:
            if (dest/'results.json').exists():valid(dest);continue
            lock(dest,'MS82-87-'+dest.name,[P,D],dict(picks=picks(),**notes),names)
            try:list(ex.map(func,COST));done(dest,picks=picks())
            except Exception as ex0:fail(dest,ex0);raise
if __name__=='__main__':run()
