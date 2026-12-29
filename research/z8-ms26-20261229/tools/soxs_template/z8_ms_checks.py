"""Refute MS deletions with matched actual turnover, intervention and causal rolling selection."""
from .z8_ms_book import *
from . import z8_r10_book_r1 as proxy
from .z8_r10_run_r1 import RUN as origin
from .z8_mx_challenge import scaled as base_scaled
EPS=1.e-10
def pick(x,ref,l,r):
    a0,b=[z.metric(v,l,r)for v in (x,ref)]
    return (int(a0['cagr']>=b['cagr']-EPS),int(a0['dd']<=b['dd']+EPS),int(a0['calmar']>=b['calmar']-EPS))
@lru_cache(72)
def get(c,k):
    if k in ['R','B','07','10']:return z.joint(c,k)
    return eng.load(P/f'{k}-{c}-full.npz')
def size(k):return {'11':3,'06':2}.get(k[:2],1)
def eligible(k,c,l,h):
    x,b=get(c,k),get(c,short(k))
    win=pick(x,b,l,h)
    return sum(win),z.metric(x,l,h)['calmar']
def rank(k,l=0,r=N):
    samples=[(l,r)]+[(max(i,l),min(j,r))for i,j in (spans['pre'],spans['post']) if l<LAUNCH<r and min(j,r)-max(i,l)>=2]
    scores=[eligible(k,c,i,j)[0]for i,j in samples for c in COST]
    return sum(scores),size(k),min(eligible(k,c,l,r)[1] for c in COST)
def pool(code):return [k for k in variants if len(k)>2 and variants[k]['host']==code]
def chosen():
    return [max(pool(b),key=rank)for b in hosts]
def plan(code,method):
    default=aliases[code]
    route=[default]*N;notes=[]
    for i in range(504,N,126):
        l=0 if method=='expand'else max(0,i-505)
        h=min(N,i+126);mx=rank(default,l,i-1)[0]
        ok=[k for k in pool(code) if rank(k,l,i-1)[0]==mx and
            any(not np.array_equal(get(c,k)['nav'][l:i],get(c,default)['nav'][l:i])for c in COST)]
        winner=max(ok,key=lambda k:rank(k,l,i-1)) if ok else default
        route[i:h]=[winner]*(h-i)
        notes.append(dict(host=code,method=method,trainingStart=dates[l],trainingEnd=dates[i-1],
                          decision=dates[i],settlement=dates[h],key=winner,eligible=len(ok)))
    return route[CUT:],notes
def years_months():
    out={}
    for i,d in enumerate(dates[1:]):
        if d[:7] not in out:out[d[:7]]=[i,i+1]
        out[d[:7]][1]=i+1
    return out
def masks(k):
    periods=years_months()
    sets={'Q2':[(periods['2026-04'][0],periods['2026-06'][1])],
          'April-August':[(periods['2026-04'][0],periods['2026-08'][1])],
          'May18':[(dates.index('2026-05-18'),dates.index('2026-05-28'))]}
    for c in COST:
        diff=np.diff(np.log(get(c,k)['nav']/get(c,short(k))['nav']))
        vals={m:sum(diff[i:j])for m,(i,j) in periods.items()if i>=CUT}
        positives=sorted([t for t in vals if vals[t]>1.e-12],key=vals.get,reverse=True)
        for n in [1,3]:
            if len(positives)>=n:sets[c+str(n)]=[tuple(periods[t])for t in sorted(positives[:n])]
    return sets
def ratio(x,y,l,h):
    q0,q1=[z.metric(v,l,h)for v in (x,y)]
    return dict(relative=q0['multiple']/q1['multiple']-1,cm=q0['calmar'],refCM=q1['calmar'],
                dd=q0['dd'],refDD=q1['dd'],gross=q0['gross'],refgross=q1['gross'])
def wide(c,k):
    raw=generate(k,True)
    req=j.t.make(c,{d:(v,)for d,v in raw.items()},0)
    d0=np.load(origin/'R-main.npz')['dates'][:-1]
    signal=np.stack([raw[d]if d>='2021-01-04'else np.zeros(4)for d in d0])
    assert not signal[:,3].any() and not req[:982,3].any()
    fn=m.d.locally(eng.early_bank,inp=lambda tag:{'early':signal})(c,'live',z.spec[parent(k)[:2]][2],True)
    pre=m.d.locally(proxy.simulate,bank=fn)('R',c)
    return eng.join(simulate(c,k,wide=req),pre)
def scaled(c,k,factor):
    key=parent(k)[:2];late=simulate(c,k,scale=factor)
    bank=eng.early_bank(c,'live',z.spec[key][2],False)
    src=inspect.getsource(proxy.simulate)
    assert src.count('1.075')==3
    env=dict(vars(proxy),bank=bank,ratio0=factor,beg=j.start)
    exec(compile(src.replace('1.075','(ratio0 if i>=beg else 1.075)'),'<MS matched request>','exec'),env)
    return eng.join(late,env['simulate']('R',c))
def matched(c,k,b,phase):
    x=get(c,k);y=get(c,b)
    l,h0=spans[phase]
    mean=lambda d:float(d['rows'][l:h0,3].mean())
    tag,high,low=(k,x,y) if mean(x)>mean(y)else(b,y,x)
    best=abs(mean(high)-mean(low)),1.075,high
    target=1.e-5 if b==short(k)else .001
    factor=1.075;history=[]
    for i in range(4):
        if best[0]<=target:break
        factor=float(min(1.075,factor*(1.-(mean(high)-mean(low))/high['rows'][l:h0,4:6].sum(1).mean())))
        high=scaled(c,tag,factor)if tag in variants else base_scaled(c,tag,factor)
        error=abs(mean(high)-mean(low));history.append([factor,error])
        if error<best[0]:best=error,factor,high
    gap,factor,high=best
    candidate,ref=(high,low) if tag==k else (low,high)
    h.store(U/f'match-{c}-{k}-{b}-{phase}.npz',nav=candidate['nav'],ref=ref['nav'],cal=candidate['cal'],refcal=ref['cal'],rows=candidate['rows'],other=ref['rows'])
    return dict(key=k,cost=c,ref=b,phase=phase,side=tag,scale=factor,error=gap,tolerance=target,ok=int(gap<=target),
               attempts=history,**ratio(candidate,ref,l,h0))
def execute(c):
    eng.boot()
    tables={q:[] for q in ['remove','walk','matched','wide','stress']}
    for k in chosen():
        b=short(k);x=get(c,k);y=get(c,b)
        print(c,k,'selected',flush=True)
        base=eng.load(h.K/f'wide-{c}-{parent(k)}.npz')
        a0=wide(c,b)
        for n in ['nav','cal','rows']:np.testing.assert_allclose(a0[n],base[n],atol=1.e-10,rtol=1.e-10)
        alt=wide(c,k)
        h.store(U/f'wide-{k}-{c}.npz',**alt)
        for phase in ['pre','post','full']:tables['wide'].append(dict(key=k,cost=c,ref=b,phase=phase,**ratio(alt,a0,*spans[phase])))
        print(c,k,'dual',flush=True)
        plans={}
        for method in ('expand','rolling'):
            route,_=plan(variants[k]['host'],method)
            if tuple(route)not in plans:
                plans[tuple(route)]=join(c,k,simulate(c,k,route=route))if any(t!=b for t in route)else y
            replay=plans[tuple(route)]
            np.testing.assert_allclose(replay['nav'][:505],y['nav'][:505],rtol=1e-10)
            h.store(U/f'{method}-{c}-{k}.npz',**replay)
            for name,l in [('test',504),('post',LAUNCH)]:tables['walk'].append(dict(key=k,cost=c,ref=b,phase=name,method=method,**ratio(replay,y,l,N)))
        for phase in ['full','post']:
            for tag in [b,'R','B']:
                tables['matched'].append(matched(c,k,tag,phase))
            print(c,k,phase,'matched',flush=True)
        replays={}
        for name,ranges in masks(k).items():
            route=[k]*1300
            for l,h0 in ranges:route[l-CUT:h0-CUT]=[b]*(h0-l)
            # Identical requested inputs on a mask imply an exact reuse of that path.
            w0,a0,o0=vectors(c,k);w1,a1,o1=vectors(c,b)
            mask=np.array([v!=k for v in route])
            changed=mask & ((w0[:-1]!=w1[:-1]).any(1)|(a0[:-1]!=a1[:-1])|(o0!=o1))
            sig=changed.tobytes()
            if sig not in replays:
                replays[sig]=join(c,k,simulate(c,k,route=route)) if changed.any()else x
            item=replays[sig]
            np.testing.assert_allclose(item['nav'][:ranges[0][0]+1],x['nav'][:ranges[0][0]+1],rtol=1.e-10)
            h.store(U/f'omit-{c}-{k}-{name}.npz',**item)
            for phase in ['post','full']:
                tables['remove'].append(dict(cost=c,key=k,phase=phase,ref=b,case=name,days=int(changed.sum()),**ratio(item,y,*spans[phase])))
        print(c,k,'withdrawn',flush=True)
    for scene in scenes[1:]:
        for k in chosen():
            x=simulate(c,k,case=scene);y=original(c,k,scene)
            h.store(U/f'{scene}-{c}-{k}.npz',**x)
            for phase,start0 in ([('native',0)]if scene=='native'else [('original',0),('post',982)]):
                n=len(x['nav'])-1-start0
                points=dates[-n-1:];idx=0 if start0==0 else days[LAUNCH]-days[CUT]
                v=x['nav'][start0:];u=y['nav'][start0:]
                metric=lambda w:rb.engine.nav_stats(w,points)['calmar']
                loss=lambda w:max(1-w['cal'][idx:]/np.maximum.accumulate(w['cal'][idx:]))
                tables['stress'].append(dict(key=k,ref=short(k),cost=c,case=scene,phase=phase,start=points[0],n=n,
                  relative=(v[-1]/v[0])/(u[-1]/u[0])-1,cm=metric(v),refCM=metric(u),dd=loss(x),refDD=loss(y)))
        print(c,scene,flush=True)
    for name,tbl in tables.items():tab(U/(name+'-'+c+'.csv'),tbl)
def main():
    check(P);picks=chosen()
    details=dict(picks=picks,timing={k:masks(k)for k in picks},method='前后两币分别用提前启用的同母版，不能把延伸损失计给精简项；事后配平缩高侧重算，目标与母版误差1e-5，正式对照0.001，最多4轮。非零差不足时保留。按季度和4到8月连段保留切回，月榜取双成本各自最佳及前三的并集。压力另验。')
    start(U,'checks',details,[P,D,h.K])
    writer.write_frozen(U/'selected.json',details)
    tab(U/'schedule.csv',[row for code in hosts for method in ['expand','rolling']for row in plan(code,method)[1]])
    with ProcessPoolExecutor(2)as pool:list(pool.map(execute,COST))
    done(U,checks=picks)
if __name__=='__main__':
    try:main()
    except Exception as e:fail(U,e);raise
