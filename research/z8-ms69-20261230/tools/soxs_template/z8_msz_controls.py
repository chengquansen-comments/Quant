"""Frozen secondary replay. Use a new execution, never splice the returns of winning versions."""
from .z8_msz_run import *
K=H/'05-controls'
def masks(k):
    def delta(c,tag):return np.diff(np.log(get(c,tag)['nav']/get(c,'63L')['nav']))
    return m.d.locally(counter.cuts,delta=delta)(k)
def walk(mode):
    universe=['69L',*pool];route=[models['69L']]*N;steps=[]
    for i in range(504,N,126):
        l=0 if mode=='expand'else max(0,i-505)
        end=min(i+126,N)
        score=lambda k:min(z.metric(get(c,k),l,i-1)['calmar']for c in COST)
        key=max(universe,key=score)
        route[i:end]=[models[key]]*(end-i)
        steps.append(dict(train=dates[l],trainEnd=dates[i-1],first=dates[i],until=dates[end],key=key,score=score(key)))
    return route,steps
def stress(c):
    for k in focus():
        for s in ['stuck','half','half3','exOil','native']:
            x,t=late(c,k,s)
            h.store(U/f'{s}-{c}-{k}.npz',**x,**t)
            print(c,k,s,flush=True)
@lru_cache(24)
def scaled(c,k,f):
    return full(c,{'63L':'69L','63J':'69J'}.get(k,k),scale=f)[0]
def worker(c):
    eq=[];restore=[];forward=[]
    matched=m.d.locally(counter.match,U=K,get=get,resized=scaled)
    for k in focus():
        for b,ph in [('63L','full'),('63L','post'),('63J','full')]:eq.append(matched(c,k,b,ph))
        print(c,k,'equal',flush=True)
        cached={}
        for label,sp in masks(k).items():
            sig=tuple(map(tuple,sp))
            if sig not in cached:
                r=[models[k]]*N
                for l,t in sig:r[l:t]=[models['69L']]*(t-l)
                v=full(c,k,route=r)[0]
                np.testing.assert_allclose(v['nav'][:sig[0][0]+1],get(c,k)['nav'][:sig[0][0]+1],rtol=1.e-10)
                name=f'omit-{c}-{k}-{label}.npz';h.store(K/name,**v)
                cached[sig]=v,name
            v,name=cached[sig]
            for ph in ['full','pre','post']:restore.append(dict(cost=c,key=k,case=label,file=name,**compare(v,get(c,'63L'),ph)))
        print(c,k,'ablate',flush=True)
        for line in [.85,.95]:
            label=str(int(100*line));r=[replace(models[k],ceiling=line)]*N
            w=full(c,k,route=r)[0]
            h.store(K/f'line-{c}-{k}-{label}.npz',**w)
            # Compare with the existing MS61 clock at the identical add-only ceiling.
            other=seed.get(c,'61a'if line==.85 else '61b')
            for ph in ['full','pre','post']:restore.append(dict(cost=c,key=k,case=label,file=f'line-{c}-{k}-{label}.npz',**compare(w,other,ph)))
    for label in ('expand','roll'):
        route,parts=walk(label)
        x=full(c,'69L',route=route)[0]
        np.testing.assert_allclose(x['nav'][:505],get(c,'63L')['nav'][:505],atol=1.e-9)
        h.store(K/f'{label}-{c}.npz',**x)
        for b in ['63L','63J']:
            for t in [dict(key='combined',first=dates[504],until=dates[-1]),*parts]:
                i,j0=dates.index(t['first']),dates.index(t['until'])
                v=z.metric(x,i,j0);y=z.metric(get(c,b),i,j0)
                forward.append(dict(method=label,ref=b,cost=c,first=t['first'],end=t['until'],key=t['key'],**v,otherCM=y['calmar'],relative=v['multiple']/y['multiple']-1))
    for name,rows in [('equal',eq),('restore',restore),('walk',forward)]:tab(K/f'{name}-{c}.csv',rows)
def run():
    valid(E)
    with ProcessPoolExecutor(2)as ex:
        for dest,func,notes in [(U,stress,dict(cases=['stuck','half','half3','exOil','native'])),(K,worker,dict(groups={k:masks(k)for k in focus()},forward=[walk(mode)[1]for mode in ('expand','roll')],method='逐版本逐日保留冻结信号状态，按各自时点切换申请，不重置成交及在途。恢复三期回收时无既往第二槽则置零。先按完整名义匹配，最多四步，高侧缩小，容差0.001；另列逐仓归因。附加85/95两档为看过预设家族后的敏感性检查，对照同额度的原61a与61b，不能计为独立通过。'))]:
            if (dest/'results.json').exists():valid(dest);continue
            lock(dest,'MS69-80-'+dest.name,[P,E,I,D],dict(picks=focus(),**notes),names)
            try:list(ex.map(func,COST));done(dest,picks=focus())
            except Exception as ex0:fail(dest,ex0);raise
if __name__=='__main__':run()
