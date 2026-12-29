"""MS36. Separate rerun of the control layer after restoring the archived scaler import."""
from .z8_msr_check import *
from . import z8_ms_checks as check0
prior_U=U
U=H/'03-test-r1'
def shrink(c,tag,f):
    if tag in spec:return evaluate(c,tag,scale=f)[0]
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
def control(c):
    eng.boot()
    removed=[];matched=[];shadow=[];rolling=[]
    for k in targets():
        cache={}
        for label,segments in cuts(k).items():
            mask=np.zeros(N,bool)
            for l,r in segments:mask[l:r]=True
            token=mask.tobytes()
            if token not in cache:
                path=[Rule()if b else spec[k] for b in mask]
                x=evaluate(c,k,route=path)[0]
                np.testing.assert_allclose(x['nav'][:np.argmax(mask)+1],get(c,k)['nav'][:np.argmax(mask)+1],rtol=1.e-10)
                file=f'omit-{c}-{k}-{label}.npz';h.store(U/file,**x)
                cache[token]=file,x
            file,x=cache[token]
            for ph in ['full','post']:removed.append(dict(file=file,**row(c,k,label,x,ph)))
        print(c,k,'withdrawn',flush=True)
        for side in ['real','shadow']:
            x=evaluate(c,k,ablate=side)[0]
            h.store(U/f'{side}-{c}-{k}.npz',**x)
            for ph in ['original','dual','post']:shadow.append(row(c,k,side,x,ph))
        for ph in ['full','post']:matched.append(match(c,k,'D',ph))
        print(c,k,'matched',flush=True)
    for b in ['A','R','JLR96']:matched.append(match(c,'D',b,'full'))
    for mode in ('expand','rolling'):
        path,_=walk(mode);x=evaluate(c,'26',route=path)[0]
        np.testing.assert_allclose(x['nav'][:505],get(c,'D')['nav'][:505],rtol=1.e-10)
        h.store(U/f'{mode}-{c}.npz',**x)
        for k in refs:
            y=get(c,k);one=z.metric(x,504,N);two=z.metric(y,504,N)
            rolling.append(dict(cost=c,mode=mode,ref=k,**one,refcm=two['calmar'],relative=one['multiple']/two['multiple']-1))
    for n,t in [('withdraw',removed),('matched',matched),('shadow',shadow),('walk',rolling)]:tab(U/f'{n}-{c}.csv',t)
def run():
    validate(P)
    masks={k:cuts(k)for k in targets()}
    meta=dict(picks=targets(),roll=[walk(t)[1]for t in ('expand','rolling')],withdraw=masks,
        scope='仅归因，按日切回母版资金许可，所有库存和压力延续。影子单改与实际单改仅在完整执行段隔离。首504后每126期锁定，末期隔离1日。去油场景整段独立重演；撤2022年1月指撤掉该月新增资金干预，并未改动原月选。')
    ids=names|{f'Z8.MS36-{k}-{name}@0.1.0':v for k,opts in masks.items()for name,v in opts.items()}
    ids.update({'Z8.MS36-'+n+'@0.1.0':n for n in ['expand','rolling','real','shadow']})
    validate(E)
    assert meta['picks']==read_json(prior_U/'protocol.json')['parameters']['picks']
    meta.update(failed=digest(prior_U/'failed_run.json'),repair='显式导入冻结的对照缩放模块，复算所有撤回、匹配及滚动账本，已完成的执行压力层保持不动。')
    lock(U,'36-counter-r1',[P,D,prev.P,old.P,E],meta,ids)
    with ProcessPoolExecutor(2)as pool:
        try:list(pool.map(control,COST));done(U,selected=targets())
        except Exception as e:fail(U,e);raise
if __name__=='__main__':run()
