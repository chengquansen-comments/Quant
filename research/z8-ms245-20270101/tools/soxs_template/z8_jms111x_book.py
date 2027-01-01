"""Full dual-cost execution, capacity and paired training risk. A saved job is reusable by digest only."""
from .z8_jms111x_design import *
from bisect import bisect_left
from . import z8_jx124_engine as stressengine,z8_jx140_budget as risk0
import os
@lru_cache(1)
def aliases():return read(screen/'aliases.json')
@lru_cache(2)
def exdata(c):return load(screen/f'{c}.npz')
def vector(c,k):
    if k in newopts:return exdata(c)[k]
    if k[-1]in 'LH' and k[:-1]in newopts:
        w,cap,_=data(c)
        mode,i=newopts[k[:-1]]
        return m.allocate(w,exdata(c)['gates'][:,i-11],cap,mode,.25 if k.endswith('L')else 5/12)
    return pack(c)[k]
def get(c,k):
    key=aliases().get(k,k)
    if key in newopts:return load(pathfile(book,c,key))
    return mainpath(c,key)
def paired(c,k):
    k=aliases().get(k,k)
    if k==B:return host(c),host(c)
    if k not in newopts:return matched(c,k)
    f=read(book/f'{c}-{k}.json')['fit'];x=get(c,k);b=host(c)
    if float(f['scale'])!=1.075:x=load(pathfile(book,c,k+'-fit'))
    if float(f['base'])!=1.075:b=load(pathfile(book,c,k+'-fit'))
    return x,b
def subset(x):
    return {k:x[k]for k in ['nav','cal','turn','rows','core','goal','book','rights','decision','approval','order','prior','third','limits']}
rawpressure=stressengine.pressures
table0=[tuple(np.asarray(v).tolist()for v in items)for items in stressengine.TABLE]
shock0=np.abs(stressengine.g.SEVERE)
def pressure1(core,third,shock,drop,mm):
    if len(core)!=1 or not np.isscalar(third):return rawpressure(core,third,shock,drop,mm)
    stress=-np.sign(core)*shock0*shock
    nom=abs(core*(1.+stress))*stressengine.size
    loss=float(-(core*stress).sum(1)[0])
    for v,(caps,rates,cum) in zip(nom[0].tolist(),table0):
        i=bisect_left(caps,v)
        loss+=1.05*(v*rates[i]-cum[i])/stressengine.size
    return np.array([loss+third*(drop+1.05*mm*(1-drop)+.01)])
@contextlib.contextmanager
def fast():
    with contextlib.ExitStack() as ctx:
        for module in (risk0,a.a.guard):
            if getattr(module,'pressures',None) is rawpressure:ctx.enter_context(patch.object(module,'pressures',pressure1))
        yield
def regression():
    rng=np.random.default_rng(111)
    x=rng.uniform(-.10,.30,(1300,7));x[:2]=0
    for q in x:
        y=q[None]
        np.testing.assert_array_equal(pressure1(y,.25,1.3,.45,.15),rawpressure(y,.25,1.3,.45,.15))
    for c in costs:
        w=vector(c,'F08')
        with fast():x,_=replay(c,w,minute=False)
        oldx=get(c,'F08')
        for n in oldx:np.testing.assert_array_equal(oldx[n],x[n],err_msg=n)
        print('same',c,len(x),flush=True)
def auditrow(x,b):
    s0=a.metric(x,b,0,train);r=a.metric(b,b,0,train)
    q=a.pair.sheet(dict(x,nav=x['nav'][cut:]),1.3)
    peak=np.maximum.reduce([q[n][:train-cut]for n in ['equity','submission','fixed','decision']])
    return dict(cagr=s0['cagr'],dd=s0['dd'],turn=s0['turn'],cm=s0['calmar'],diff=s0['calmar']-r['calmar'],ref=r['calmar'],hits=int(sum(peak>=1)),maxRisk=float(max(peak)))
def unit(job):
    k,c=job;file=book/f'{c}-{k}.json'
    if file.exists():
        entry=read(file)
        for f,g in entry['files'].items():assert digest(book/f)==g
        return entry['fit']
    t=time.time()
    with fast():
        xx=vector(c,k);b=host(c)
        x=replay(c,xx,minute=False)[0]
        high=k if a.vol(x)>=a.vol(b) else B
        target=min(a.vol(x),a.vol(b))
        s=1.075;gap=max(a.vol(x),a.vol(b))/target-1;trace=[[s,gap]];best=(gap,s,None)
        for j in range(4):
            if best[0]<=.005:break
            slope=(1.+gap)/s
            if j:
                s0,g0=trace[-2];slope=float(np.clip((gap-g0)/(s-s0),.15,2.))
            s=float(np.clip(s-gap/slope,.8,1.075))
            if min(abs(s-w[0])for w in trace)<1.e-9:break
            test=replay(c,vector(c,high),scale=s,minute=False)[0]
            gap=a.vol(test)/target-1
            trace.append([s,gap])
            if abs(gap)<best[0]:best=abs(gap),s,test
    err,alpha,test=best
    y=test if high==k and test is not None else x
    u=test if high==B and test is not None else b
    assert abs(abs(a.vol(y)/a.vol(u)-1.)-err)<1.e-4
    raw=auditrow(x,b);risk=auditrow(y,u)
    stats=dict(key=k,cost=c,scale=alpha if high==k else 1.075,base=alpha if high==B else 1.075,err=err,matched=int(err<=.005),steps=str(trace),
               **risk,**{'raw'+q:v for q,v in raw.items()})
    data0={}
    for key,p in [(k,x),(k+'-fit',test)]:
        if p is None:continue
        dest=pathfile(book,c,key);z.store(dest,**subset(p));data0[dest.name]=digest(dest)
    save(book,file.name,dict(fit=stats,files=data0,wall=time.time()-t))
    return stats
def trim(r):
    return {q:float(v)if q not in ('cost','key','steps','high')else v for q,v in r.items()if q not in ('early','late','high')}
def shortlist(rows):
    def rank0(k):
        rr=[rows[c,k]for c in costs]
        return (min(r['matched']for r in rr),min(r['cm']for r in rr),min(r['diff']for r in rr),min(r['rawcm']for r in rr),-max(r['turn']for r in rr))
    return sorted({k for c,k in rows if k in family},key=lambda k:(rank0(k),-list(family).index(k)),reverse=True)
def run():
    if (book/'results.json').exists():return check(book)
    check(screen);check(P)
    if not(book/'protocol.json').exists():
        seal(book,'replay',[plan,screen,P,M],dict(family=newopts,pass0='10轮旧账直接复用，90轮分别全路径重演。单行压力按分档二分，原始双成本F08全字段逐位核对。原账逐分钟撮合保留，逐分钟压力最大值收集放在代表复核。配平口径不变，先匹配成功再按较低Calmar、较差增量、原档Calmar、低换手排序，安全另判。'),__file__)
    else:
        for n,h in read(book/'protocol.json')['data_visibility']['source'].items():assert digest(source/n)==h
    if not (book/'parity.json').exists():
        regression();save(book,'parity.json',dict(raw='F08',costs=costs,error=0,tiers=1300))
    rows={(r['cost'],r['key']):trim(r)for r in table(P,'fit')if r['key']in family}
    todo=[(k,c)for k in newopts if aliases()[k]==k for c in costs]
    loops=[]
    workers=int(os.environ.get('JMS_PROCESSES','4'))
    with ProcessPoolExecutor(workers)as pool:
        futures={(k,c):pool.submit(unit,(k,c))for k,c in todo}
        for i in range(11,101):
            ks=[q+name(i)for q in 'FI']
            for k in ks:
                q=aliases()[k]
                for c in costs:
                    r=futures[q,c].result() if (q,c) in futures else rows[c,q]
                    rows[c,k]=dict(trim(r),key=k)
            leader=shortlist(rows)[0]
            low=lambda k:min(rows[c,k]['cm']for c in costs)
            loops.append(dict(loop=i,method=rules.description(i),fixed=low(ks[0]),idle=low(ks[1]),leader=leader,leaderScore=low(leader)))
            csvout(book,'results',list(rows.values()));csvout(book,'loops',loops)
            print('LOOP',i,round(low(ks[0]),4),round(low(ks[1]),4),leader,round(low(leader),4),time.strftime('%H:%M:%S'),flush=True)
    rank0=shortlist(rows)
    winners=[next(k for k in rank0 if k.startswith(t))for t in 'FI']
    csvout(book,'ranking',[dict(rank=i+1,key=k,lowCM=min(rows[c,k]['cm']for c in costs),worse=min(rows[c,k]['diff']for c in costs))for i,k in enumerate(rank0)])
    done(book,representatives=winners,winner=rank0[0],loops=100,extraJobs=len(todo))
if __name__=='__main__':
    try:run()
    except Exception:fail(book);raise
