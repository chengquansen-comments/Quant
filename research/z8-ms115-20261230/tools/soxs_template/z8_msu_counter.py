"""MS49. Paired reruns, event removal and locked time-ordered selection."""
from .z8_msu_fill import *
from .z8_msf_switch import compare
def delta(c,k):return np.diff(np.log(get(c,k)['nav']/get(c,'D')['nav']))
def cuts(k):
    out={'crisis':[(dates.index('2024-11-01'),dates.index('2024-12-02'))]}
    for c in COST:
        d=delta(c,k)
        positive=sorted([t for t in blocks if sum(d[slice(*t)])>1.e-10],key=lambda t:-sum(d[slice(*t)]))
        for count in (1,3):
            if len(positive)>=count:out[c+str(count)]=sorted(positive[:count])
    return out
def walk(kind):
    universe=['41',*centers]
    path=[Policy()]*N;steps=[]
    for i in range(504,N,126):
        l=0 if kind=='expand'else max(0,i-505)
        h0=min(i+126,N)
        score=lambda k:min(z.metric(get(c,k),l,i-1)['calmar']for c in COST)
        chosen=max(universe,key=score)
        path[i:h0]=[spec[chosen]]*(h0-i)
        steps.append(dict(method=kind,train=dates[l],end=dates[i-1],first=dates[i],until=dates[h0],key=chosen,score=score(chosen)))
    return path,steps
def row(c,k,tag,item,ph='full'):
    return dict(cost=c,key=k,case=tag,**compare(item,get(c,'D'),ph))
def shrink(c,tag,f):
    if tag in spec:return full(c,tag,scale=f)[0]
    if tag=='29':return run0.evaluate(c,tag,scale=f)[0]
    if tag in ('D','A'):return check0.scaled(c,'02'if tag=='D'else'01',f)
    return check0.base_scaled(c,'B'if tag=='JLR96'else tag,f)
@lru_cache(18)
def resized(c,k,f):return shrink(c,k,f)
def match(c,k,b,ph):
    x=get(c,k);y=get(c,b)
    l,r=spans[ph]
    g=lambda o:float(o['rows'][l:r,3].mean())
    high,low,tag=(x,y,k) if g(x)>g(y)else(y,x,b)
    scale=1.075;best=(abs(g(x)-g(y)),scale,high);history=[]
    for _ in range(4):
        if best[0]<=.001:break
        factor=1-(g(high)-g(low))/high['rows'][l:r,4:6].sum(1).mean()
        scale=min(1.075,float(scale*factor))
        high=resized(c,tag,scale);gap=abs(g(high)-g(low))
        history.append([scale,gap])
        if gap<best[0]:best=gap,scale,high
    gap,scale,high=best
    a0,b0=(high,low) if tag==k else (low,high)
    h.store(U/f'match-{c}-{k}-{b}-{ph}.npz',nav=a0['nav'],ref=b0['nav'],cal=a0['cal'],refcal=b0['cal'],rows=a0['rows'],other=b0['rows'])
    return dict(cost=c,key=k,ref=b,side=tag,factor=scale,gap=gap,matched=int(gap<=.001),steps=history,**compare(a0,b0,ph))
def worker49(c):
    removed=[];matched=[];walked=[]
    for k in targets():
        cache={}
        for label,segments in cuts(k).items():
            mask=np.zeros(N,bool)
            for i,r in segments:mask[i:r]=True
            token=mask.tobytes()
            if token not in cache:
                x=full(c,k,route=[Policy()if off else spec[k]for off in mask])[0]
                np.testing.assert_allclose(x['nav'][:np.argmax(mask)+1],get(c,k)['nav'][:np.argmax(mask)+1],rtol=1.e-10)
                file=f'omit-{c}-{k}-{label}.npz'
                h.store(U/file,**x);cache[token]=file,x
            file,x=cache[token]
            for ph in ('full','pre','post'):removed.append(dict(file=file,**row(c,k,label,x,ph)))
        print(c,k,'cuts',flush=True)
        for b in (refs if k=='44'else ['D']):
            matched.append(match(c,k,b,'full'))
        matched.append(match(c,k,'D','post'))
        print(c,k,'matched',flush=True)
    for mode in ('expand','rolling'):
        path,steps=walk(mode)
        x=full(c,'41',route=path)[0]
        np.testing.assert_allclose(x['nav'][:505],get(c,'D')['nav'][:505],rtol=1.e-10)
        h.store(U/f'{mode}-{c}.npz',**x)
        for b in refs:
            y0=get(c,b)
            for step in [dict(first=dates[504],until=dates[-1],key='combined'),*steps]:
                l,r=[dates.index(step[q]) for q in ('first','until')]
                v=z.metric(x,l,r);u=z.metric(y0,l,r)
                walked.append(dict(cost=c,mode=mode,ref=b,key=step['key'],first=dates[l],end=dates[r],**v,otherCM=u['calmar'],relative=v['multiple']/u['multiple']-1))
    for label,t in [('walk',walked),('matched',matched),('withdraw',removed)]:tab(U/f'{label}-{c}.csv',t)
def run49():
    valid(P)
    meta=dict(targets=targets(),sets={k:cuts(k) for k in targets()},time=[walk(v)[1]for v in ['expand','rolling']],
       note='每次独立切回母版，组合和参照同时生效，旧仓不重置。各中心最优与两主项配平MS02全窗和入篮后，44另配平MS29、R、JLR96全窗。按原步数和容差。')
    lock(U,'49-match',[P,prior.U],meta,names|{f'49-{k}-{v}':f'Z8.MS49-{k}-{v}@0.1.0'for k in targets()for v in [*cuts(k),'match','expand','rolling']})
    with ProcessPoolExecutor(2)as pool:list(pool.map(worker49,COST))
    done(U,selected=targets())
if __name__=='__main__':
    try:run49()
    except Exception as e:fail(U,e);raise
