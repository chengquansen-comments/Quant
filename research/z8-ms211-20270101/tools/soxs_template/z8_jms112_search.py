"""Whole-account execution and development-only risk normalization."""
from .z8_jms112_early_r1 import *
from . import z8_jms112_early_r1 as early
from collections import defaultdict
from datetime import datetime
from contextlib import nullcontext
from .z8_jms112_early_r1 import join as attach
def join(c,x,w,scale=1.075,sc='normal'):
    # Bind the original before the proxy enters its isolated context, also in spawned workers.
    bank0(c)
    return attach(c,x,w,scale,sc)
@lru_cache(4)
def bank(c,folder=I):return load(folder/(c+'.npz'))
def refpath(c,key=B):
    if key==B:return host(c)
    if key==J:return legacy(c)
    if key=='cash':return load(first/'04-validation'/f'{c}-cash.npz')
    return last.get(c,key)
def replay(c,w,scale=1.075,sc='normal',minute=False):
    with (nullcontext() if minute else last.fast()):
        v,mm=last.replay(c,w[cut:],sc,scale,minute)
    x=join(c,v,w,scale,sc)
    if sc=='normal':
        assert len(x['early'])==cut and not x['earlyrows'][:,16].any()
    return x,mm
def part(x):
    y=last.subset(x)
    return dict(y,early=x['early'],earlyrows=x['earlyrows'],bridge=x['bridge'])
def pf(p,c,k):return p/f'{c}-{k}.npz'
def validate0():
    for c in costs:
        x0=host(c);chk=join(c,x0,bank(c)[B])
        for n in ['nav','cal','turn','rows','bridge']:np.testing.assert_allclose(chk[n],x0[n],atol=1e-12,rtol=1e-12)
        # Frozen scalar tier regression. The new data transform leaves the execution kernel untouched.
        assert read(first/'02-full/parity.json')['error']==0
def caches(c,high,w,scale,folder):
    if high!=B:return replay(c,w,scale)[0]
    n='base-'+c+'-'+str(round(scale*1.e8))
    f=folder/(n+'.npz')
    if f.exists():return load(f)
    result=replay(c,bank(c)[B],scale)[0]
    z.store(f,**part(result))
    return result
def measure(job):
    p,c,k=job
    out=p/f'{c}-{k}.json'
    if out.exists():
        r=read(out)
        for f,h in r['files'].items():assert digest(p/f)==h
        return r['stats']
    start=time.time()
    base=host(c);w=bank(c,p if p==E else I)[k]
    x=replay(c,w)[0]
    goal=min(a.vol(x),a.vol(base))
    high=k if a.vol(x)>=a.vol(base)else B
    s=1.075;gap=max(a.vol(x),a.vol(base))/goal-1;trace=[[s,gap]]
    best=(gap,s,None)
    for j in range(4):
        if best[0]<=.005:break
        slope=(1+gap)/s
        if j:
            old,g=trace[-2];slope=float(np.clip((gap-g)/(s-old),.15,2.))
        s=float(np.clip(s-gap/slope,.80,1.075))
        if high==B and j<2:s=round(s*400.)/400.
        s=round(s,8)
        if min(abs(s-u)for u,_ in trace)<1.e-9:break
        y=caches(c,high,w,s,p)
        gap=a.vol(y)/goal-1.;trace.append([s,gap])
        if abs(gap)<best[0]:best=abs(gap),s,y
    err,scale,new=best
    y=new if new is not None and high==k else x
    b=new if new is not None and high==B else base
    err2=abs(a.vol(y)/a.vol(b)-1.)
    raw=last.auditrow(x,base);eq=last.auditrow(y,b)
    row=dict(cost=c,key=k,high=high,scale=scale if high==k else 1.075,base=scale if high==B else 1.075,
       err=err2,matched=int(err2<=.005),steps=str(trace),**eq,**{'raw'+key:v for key,v in raw.items()})
    ids0={}
    for label,data0 in [(k,x),(k+'-fit',new)]:
        if data0 is None:continue
        f=pf(p,c,label);z.store(f,**part(data0));ids0[f.name]=digest(f)
    save(p,out.name,dict(stats=row,files=ids0,wall=time.time()-start))
    return row
def rank(v,k):
    group=[v[c,k]for c in costs]
    return (min(int(q['matched'])for q in group),min(float(q['cm'])for q in group),min(float(q['diff'])for q in group),
        min(float(q['rawcm'])for q in group),-max(float(q['turn'])for q in group))
def family(p,keys,aliases):
    jobs=[(p,c,k)for k in keys if aliases[k]==k for c in costs]
    poolsize=int(os.environ.get('JMS112_WORKERS',6))
    result={};ordered=[];steps=[]
    with ProcessPoolExecutor(poolsize)as pool:
        futures={(c,k):pool.submit(measure,(p,c,k))for p,c,k in jobs}
        for i,k in enumerate(keys):
            for c in costs:
                key=aliases[k]
                if (c,key) in futures:r=futures[c,key].result()
                else:r=read(P/f'{c}-{key}.json')['stats']
                result[c,k]=dict(r,key=k,alias=key)
            ordered.append(k);winner=max(ordered,key=lambda k:rank(result,k))
            steps.append(dict(loop=i+1,label=k,alias=key,leader=winner,eqLow=rank(result,k)[1],leaderLow=rank(result,winner)[1],both=rank(result,k)[2],raw=rank(result,k)[3]))
            csvout(p,'fit',list(result.values()));csvout(p,'loops',steps)
            if i%5==4 or p==E:print(p.name,i+1,winner,round(rank(result,winner)[1],4),time.strftime('%H:%M:%S'),flush=True)
    return result
def run():
    if (P/'results.json').exists():return check(P)
    check(I);validate0()
    writestage(P,'calmar',[D,I,M],dict(method='逐轮记录。不改策略层以外的机制。前109期按候选复算倒波动份额并重接原合约首期库存，后1300期完整模拟，原始成交与压力审批计算。前109期延迟采用第一期母版、其后延一共同期。1.075起算，波动较高侧最多4次校准，0.8下限，正式侧前两次按0.0025刻度复用相同倍率回放，最后按连续割线修正，按候选比对照波动差0.5%实测复核。未达者保留失败。常规先核对日末风险，开发代表补分钟峰值和六类执行压力。'),__file__)
    same=read(I/'aliases.json')
    results=family(P,list(fixed),same)
    selected=max(fixed,key=lambda k:rank(results,k))
    done(P,loops=100,winner=selected,rank=rank(results,selected))
if __name__=='__main__':
    try:run()
    except Exception:fail(P);raise
