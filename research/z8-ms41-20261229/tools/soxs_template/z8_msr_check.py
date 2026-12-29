"""MS36. Same-window budget matching, dependency removal and execution checks."""
from .z8_msr_run_r1 import *
from .z8_msd_engine import water
from .z8_msf_switch import compare
from .z8_jy_recombine_audit_r1 import pressure28
import hashlib
E=H/'03-risk'
@lru_cache(80)
def get(c,k):
    if k in refs:return base(c,k)
    return eng.load(P/f'{c}-{k}.npz')
def lower(k,ph='full'):
    return min(z.metric(get(c,k),*spans[ph])['calmar']for c in COST)
def targets():
    return list(dict.fromkeys(['33','34',max(candidate,key=lower)]))
def delta(c,k):
    return np.diff(np.log(get(c,k)['nav']/get(c,'D')['nav']))
def cuts(k):
    out={'oil':[(dates.index('2022-01-03'),dates.index('2022-02-01'))],
         'spring':[(dates.index('2026-03-31'),dates.index('2026-08-31'))],
         'weekend':[(dates.index('2026-07-31'),dates.index('2026-08-03'))]}
    for c in COST:
        diff=delta(c,k)
        grouped=sorted([q for q in blocks if sum(diff[slice(*q)])>1.e-10],key=lambda q:-sum(diff[slice(*q)]))
        if grouped:out[c+'1']=grouped[:1]
        if len(grouped)>=3:out[c+'3']=sorted(grouped[:3])
    return out
def walk(kind):
    universe=['26',*candidate]
    path=[Rule()]*N;steps=[]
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
def execution(c):
    eng.boot();rows=[]
    for case in scenes[1:]:
        for k in targets():
            x,f,shadow=late(c,spec[k],case)
            h.store(E/f'{case}-{c}-{k}.npz',**x,actual=f,reference=shadow)
            for b in refs:
                y=book.original(c,'01'if b=='A'else'02',case) if b in ('A','D')else eng.anchored(c,'R'if b=='R'else'B',case)
                v=a.stressrow(x,y,case)
                coverage=reference=added=''
                if case!='native':
                    a0,b0=[water(t)for t in (x,y)]
                    coverage=float(sum(a0[:,5])/sum(a0[:,1]))
                    reference=float(sum(b0[:,5])/sum(b0[:,1]))
                    q,r=[pressure28(t,1.3,.45,.15)[0]for t in (x,y)]
                    added=int(sum((q>=1)&(r<1)))
                rows.append(dict(cost=c,key=k,ref=b,case=case,netReturned=coverage,reference=reference,added=added,**v))
        print(c,case,flush=True)
    tab(E/f'stress-{c}.csv',rows)
def run():
    validate(P)
    masks={k:cuts(k)for k in targets()}
    meta=dict(picks=targets(),roll=[walk(t)[1]for t in ('expand','rolling')],withdraw=masks,
        scope='仅归因，按日切回母版资金许可，所有库存和压力延续。影子单改与实际单改仅在完整执行段隔离。首504后每126期锁定，末期隔离1日。去油场景整段独立重演；撤2022年1月指撤掉该月新增资金干预，并未改动原月选。')
    ids=names|{f'Z8.MS36-{k}-{name}@0.1.0':v for k,opts in masks.items()for name,v in opts.items()}
    ids.update({'Z8.MS36-'+n+'@0.1.0':n for n in ['expand','rolling','real','shadow']})
    lock(U,'36-counter',[P,D,prev.P,old.P],meta,ids)
    lock(E,'36-stress',[P,D,ms.U,h.K],dict(picks=targets(),cases=scenes[1:],scope='原1300期相同日历，原生重开94期，禁止用正常代理替代执行压力。兼报新增压力超限日期。'),names)
    with ProcessPoolExecutor(2)as pool:
        try:list(pool.map(execution,COST));done(E,selected=targets())
        except Exception as e:fail(E,e);raise
        try:list(pool.map(control,COST));done(U,selected=targets())
        except Exception as e:fail(U,e);raise
if __name__=='__main__':run()
