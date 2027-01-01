"""Chronological, execution and ablation checks of the locked search and deletion representatives."""
from .z8_jms112_reduce_r1 import *
from . import z8_jms112_reduce_r1 as reduce,z8_jms108_cross as other
FLOW=root/'05a-controls'
scenes=['normal','single','half','half3','stuck','omit']
@lru_cache(1)
def reps():
    info=read(E/'results.json')['results']
    pool=fitinfo()
    safe=[k for k in fixed if all(int(pool[c,k]['matched']) and not(int(pool[c,k]['hits'])or int(pool[c,k]['rawhits']))for c in costs)]
    selected=[info['winner'],info['representative']]
    if safe:selected.append(max(safe,key=lambda q:rank(pool,q)))
    return list(dict.fromkeys(selected))
def schedule():
    nav={(c,k):np.load(pf(P,c,k))['nav'] if k!=B else host(c)['nav'] for c in costs for k in [B,*fixed]}
    routes={};folds=[];withdraw={}
    for kind in ['expand','roll']:
        decisions=[B]*(N+1)
        for i in range(525,N,126):
            l=0 if kind=='expand'else i-525;end=i-21;stop=min(N,i+126)
            def score(k):
                def cm(c):
                    v=nav[c,k][l:end+1]
                    return ((v[-1]/v[0])**(365.25/(days[end]-days[l]))-1.)/max(1e-10,max(1-v/np.maximum.accumulate(v)))
                return min(cm(c)for c in costs)
            best=max([B,*fixed],key=score)
            decisions[i:stop]=[best]*(stop-i)
            folds.append(dict(method=kind,start=dates[l],lock=dates[end],first=dates[i],last=dates[stop],key=best,low=score(best),ref=score(B)))
        decisions[-1]=decisions[-2];routes[kind]=decisions
    for k in reps():
        for c in costs:
            x,b=retrieve(c,k);d=np.diff(np.log(x['nav']/b['nav']))
            pairs=[(l,h)for l,h in breaks if d[l:h].sum()>1e-10]
            pairs.sort(key=lambda f:-d[f[0]:f[1]].sum())
            for n in [1,3]:
                if pairs:withdraw[k+'-'+c+str(n)]=pairs[:n]
        withdraw[k+'-quarter']=[(dates.index('2026-03-31'),dates.index('2026-06-30'))]
        withdraw[k+'-noProxy']=[(0,cut)]
    return routes,folds,withdraw
def frozen():
    if (FLOW/'results.json').exists():return check(FLOW)
    check(P);check(E);r,f,w=schedule()
    writestage(FLOW,'challenge-design',[P,E,a.pressureN],dict(selections=reps(),brackets=[.8,1.2],reruns=w,scenes=scenes,walk=f,
        review='六场景按同倍率、锁定倍率分别对比。前109期所有版本沿用代理成交，只在延迟场景对加密申请延后一共同日，第一天沿用母版。其余执行故障只在有逐笔过程的1300期设置。候选压力原档及配平档逐分钟复核。邻域在上游使用相同的0.8与1.2倍分步目标强度，不提升已有硬约束。撤回整段申请并维持连续历史，不用事后净值拼贴。原阶段选定后才做删减，滚动只在当时的100个假设与正式版中选择。'),__file__)
    save(FLOW,'routes.json',dict(routes=r,withdraw=w));csvout(FLOW,'plans',f)
    done(FLOW,winners=reps())
@lru_cache(6)
def compare(c,scene):
    b,mm=baseline(c,scene)
    return join(c,b,bank(c)[B],1.075,scene),mm
def produce(c,k,label,w,sc='normal',scale=1.075,minute=True):
    name0=k+'-'+label
    file=pf(T,c,name0);proxy=pf(T,c,name0+'-minute')
    if file.exists() and (not minute or proxy.exists()):return load(file),load(proxy) if minute else None
    x,mm=replay(c,w,scale,sc,minute)
    z.store(file,**part(x))
    if minute:z.store(proxy,**mm)
    return x,mm
def case(c,k,scene):
    fit=fitinfo()[c,k];rows0=[];stats={};cache={}
    for mode in ['raw','risk']:
        sx,sb=(1.075,1.075) if mode=='raw'else (float(fit['scale']),float(fit['base']))
        def one(key,scale):
            sig=key,scale
            if sig not in cache:
                if key==B and scale==1.075:cache[sig]=compare(c,scene)
                else:
                    name0=scene+('-base' if key==B else '')+('-risk'if scale!=1.075 else '')
                    cache[sig]=produce(c,k,name0,intent(c,key),scene,scale)
            return cache[sig]
        x,mm=one(k,sx);b,mb=one(B,sb)
        if scene=='normal':
            for ref,now in zip(retrieve(c,k)if mode=='raw'else riskpair(c,k),[x,b]):
                for field in ['goal','core','order','turn','rows','cal','nav','rights','book']:
                    np.testing.assert_allclose(ref[field],now[field],rtol=1e-11,atol=1e-10,err_msg=field)
        ex,v,h=checks.stress(x,mm);eb,vb,hb=checks.stress(b,mb)
        inv=checks.invariant(x)
        stats[mode]=np.column_stack((v,h,vb,hb))
        for ph in ['full','actual','late','post']:
            l,r=clock[ph];ref=a.metric(b,b,l,r)
            rows0.append(dict(cost=c,key=k,mode=mode,case=scene,phase=ph,refCM=ref['calmar'],refDD=ref['dd'],refCAGR=ref['cagr'],refPeak=eb['peak'],refHits=eb['hits'],refHeavy=eb['heavy'],
                **a.metric(x,b,l,r),**{('maxPressure'if q=='peak'else q):p for q,p in ex.items()},**inv,**checks.trade(x)))
    csvout(T,c+'-'+k+'-'+scene,rows0);z.store(pf(T,c,k+'-'+scene+'-riskpath'),**stats)
    return rows0
def control(c,k):
    input0=read(FLOW/'routes.json');output=[];b=host(c);d0={};specs={}
    def run(label,w,typ,l=0):
        sig=hashlib.sha256(w.tobytes()).digest()
        if sig not in d0:
            if np.array_equal(w,intent(c,B)):d0[sig]=(B,b)
            elif k!='W' and np.array_equal(w,intent(c,k)):d0[sig]=(k,retrieve(c,k)[0])
            else:d0[sig]=(label,produce(c,k,label,w,minute=False)[0])
        actual,x=d0[sig]
        y=a.metric(b,b,l,N)
        output.append(dict(key=k,cost=c,case=label,source=actual,type=typ,first=dates[l],refCM=y['calmar'],refDD=y['dd'],refCAGR=y['cagr'],**a.metric(x,b,l,N)))
    if k=='W':
        for method,seq in input0['routes'].items():
            w=np.stack([bank(c)[q][j]for j,q in enumerate(seq)])
            run(method,w,'walk',525)
    else:
        for edge in 'LH':
            w=intent(c,k+edge)
            run(k+edge,w,'near')
        for key,pairs in input0['withdraw'].items():
            if key.split('-')[0]!=k:continue
            name0=key.split('-')[-1];w=intent(c,k).copy()
            for l,h in pairs:w[l:h]=bank(c)[B][l:h]
            run(name0,w,'withdraw')
    csvout(T,'controls-'+c+'-'+k,output)
    return output
def pairedlegacy(c,k):
    b=retrieve(c,k)[0];y=legacy(c);out=[]
    high=k if a.vol(b)>=a.vol(y)else J
    goal=min(a.vol(b),a.vol(y));s=1.075;gap=max(a.vol(b),a.vol(y))/goal-1;trace=[[s,gap]]
    best=(gap,s,None)
    for j in range(4):
        if best[0]<=.005:break
        slope=(1.+gap)/s
        if j:
            prev,old=trace[-2];slope=float(np.clip((gap-old)/(s-prev),.15,2.))
        s=float(np.clip(s-gap/slope,.8,1.075))
        if min(abs(s-w[0]) for w in trace)<1.e-9:break
        x=other.oldscaled(c,s) if high==J else replay(c,intent(c,k),scale=s)[0]
        gap=a.vol(x)/goal-1;trace.append([s,gap])
        if abs(gap)<best[0]:best=(abs(gap),s,x)
    err,alpha,change=best
    if change is not None:z.store(pf(T,c,k+'-old'),**{f:change[f]for f in ['nav','rows','turn','cal']})
    for mode in ['raw','risk']:
        v=change if mode=='risk'and high==k and change is not None else b
        u=change if mode=='risk'and high==J and change is not None else y
        for ph in ['full','actual','late']:
            l,h=clock[ph];ref=a.metric(u,u,l,h)
            out.append(dict(cost=c,key=k,mode=mode,phase=ph,high=high,alpha=alpha if mode=='risk' else 1.075,
              err=a.vol(v)/a.vol(u)-1.,refCM=ref['calmar'],refDD=ref['dd'],refCAGR=ref['cagr'],**a.metric(v,u,l,h)))
    return out
def work(job):
    kind,args=job
    if kind=='scenarios':return kind,case(*args)
    if kind=='tests':return kind,control(*args)
    return kind,pairedlegacy(*args)
def run():
    if (T/'results.json').exists():return check(T)
    frozen();keys=reps()
    jobs=[('scenarios',(c,k,sc))for sc in scenes for k in keys for c in costs]+[('tests',(c,k))for k in [*keys,'W']for c in costs]+[('legacy',(c,k))for k in keys for c in costs]
    writestage(T,'challenges',[FLOW,P,E,M,MX],dict(jobs=jobs,comparators='优胜者及精简代表均与原JMS103按开发期配平，沿其原有早段账本与MX01等价执行。仅作对照，不用于按全窗重选。'),__file__)
    tabs=defaultdict(list)
    with ProcessPoolExecutor(int(os.environ.get('JMS112_WORKERS',5)))as pool:
        for i,(kind,result)in enumerate(pool.map(work,jobs)):
            tabs[kind]+=result
            if (i+1)%4==0:csvout(T,kind,tabs[kind]);print('check',i+1,len(jobs),flush=True)
    for c in costs:
        for k in keys:
            for mode in ['raw','risk']:
                arr=[load(pf(T,c,k+'-'+sc+'-riskpath'))[mode]for sc in scenes]
                v=np.maximum.reduce(arr);i=int(np.argmax(v[:,0]))
                tabs['stress'].append(dict(cost=c,key=k,mode=mode,peak=v[i,0],day=dates[cut+i],scene=scenes[int(np.argmax([r[i,0]for r in arr]))],hits=int(sum(v[:,0]>=1)),heavy=int(sum(v[:,1]>=1)),refPeak=max(v[:,2]),refHits=int(sum(v[:,2]>=1)),refHeavy=int(sum(v[:,3]>=1))))
    for key,vv in tabs.items():csvout(T,key,vv)
    done(T,reps=keys)
if __name__=='__main__':
    try:run()
    except Exception:fail(T if (T/'protocol.json').exists()else FLOW);raise

