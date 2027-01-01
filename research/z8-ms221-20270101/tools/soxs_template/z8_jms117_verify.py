"""Chronological, execution and ablation checks of the locked search and deletion representatives."""
from .z8_jms117_reduce import *
from . import z8_jms117_reduce as reduce,z8_jms108_cross as other
from .z8_jms108_cross import MX,legacy
from .z8_jms108_run import baseline
checks=h.checks
FLOW=root/'05-lock'
scenes=['normal','single','half','half3','stuck','omit']
@lru_cache(1)
def reps():
    info=read(E/'results.json')['results']
    pool=fitinfo()
    safe=[k for k in fixed if all(int(pool[c,k]['matched']) and not(int(pool[c,k]['hits'])or int(pool[c,k]['rawhits']))for c in costs)]
    selected=[info['winner'],info['representative']]
    if safe:selected.append(max(safe,key=lambda q:rank(pool,q)))
    if len(set(selected))==2:
        choices=[k for k in fixed if k not in selected and int(pool['main',k]['matched'])and int(pool['stress',k]['matched'])]
        if choices:selected.append(max(choices,key=lambda k:(-sum(int(pool[c,k][q])for q in ('rawhits','hits')for c in costs),rank(pool,k))))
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
        review='六场景按同倍率、锁定倍率分别对比。前109期所有版本沿用代理成交，只在延迟场景对加密申请延后一共同日，第一天沿用母版。其余执行故障只在有逐笔过程的1300期设置。候选压力原档及配平档逐分钟复核。邻域在上游使用相同的0.8与1.2倍分步目标强度，不提升已有硬约束。撤回整段申请和本轮新增缓冲并维持连续历史，不用事后净值拼贴。原阶段选定后才做删减，另测只加保护及仅改申请，滚动只在当时的100个假设与正式版中选择。'),__file__)
    save(FLOW,'routes.json',dict(routes=r,withdraw=w));csvout(FLOW,'plans',f)
    done(FLOW,winners=reps())
@lru_cache(6)
def compare(c,scene):
    b,mm=baseline(c,scene)
    return attach(c,b,bank(c)[B],scene=='single',False),mm
def produce(c,k,label,w,sc='normal',scale=1.,minute=True,protect=True):
    name0=k+'-'+label
    file=pf(T,c,name0);proxy=pf(T,c,name0+'-minute')
    if file.exists() and (not minute or proxy.exists()):return load(file),load(proxy) if minute else None
    x,mm=replay(c,w,scale,sc,minute,protect)
    z.store(file,**part(x))
    if minute:z.store(proxy,**mm)
    return x,mm
def case(c,k,scene):
    fit=fitinfo()[c,k];rows0=[];stats={};cache={}
    for mode in ['raw','risk']:
        sx,sb=(1.,1.) if mode=='raw'else (float(fit['scale']),float(fit['base']))
        def one(key,scale):
            sig=key,scale
            if sig not in cache:
                if key==B and scale==1.:cache[sig]=compare(c,scene)
                else:
                    name0=scene+('-base' if key==B else '')+('-risk'if scale!=1. else '')
                    cache[sig]=produce(c,k,name0,intent(c,key),scene,scale,protect=key!=B)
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
            row=dict(cost=c,key=k,mode=mode,case=scene,phase=ph,refCM=ref['calmar'],refDD=ref['dd'],refCAGR=ref['cagr'],**a.metric(x,b,l,r))
            if ph=='full':
                row.update(refPeak=eb['peak'],refHits=eb['hits'],refHeavy=eb['heavy'],**{('maxPressure'if q=='peak'else q):p for q,p in ex.items()},**inv,**checks.trade(x))
            rows0.append(row)
    csvout(T,c+'-'+k+'-'+scene,rows0);z.store(pf(T,c,k+'-'+scene+'-riskpath'),**stats)
    return rows0
def control(c,k):
    input0=read(FLOW/'routes.json');output=[];b=host(c);d0={};specs={}
    def run(label,w,typ,l=0,mask=None):
        mask=np.ones(N+1)if mask is None else mask
        sig=hashlib.sha256(w.tobytes()+mask.tobytes()).digest()
        if sig not in d0:
            if np.array_equal(w,intent(c,B))and not mask.any():d0[sig]=(B,b)
            elif k!='W'and np.array_equal(w,intent(c,k))and np.all(mask==1.):d0[sig]=(k,retrieve(c,k)[0])
            else:
                on=cushion(c)*mask
                warm.cache_clear()
                with patch.object(engine0,'cushion',lambda cc:on):
                    d0[sig]=(label,produce(c,k,label,w,minute=False,protect=bool(mask.any()))[0])
                warm.cache_clear()
        actual,x=d0[sig]
        y=a.metric(b,b,l,N)
        output.append(dict(key=k,cost=c,case=label,source=actual,type=typ,first=dates[l],refCM=y['calmar'],refDD=y['dd'],refCAGR=y['cagr'],**a.metric(x,b,l,N)))
    if k=='W':
        for method,seq in input0['routes'].items():
            w=np.stack([bank(c)[q][j]for j,q in enumerate(seq)])
            run(method,w,'walk',525,np.array([float(q!=B)for q in seq]))
    else:
        for edge in 'LH':
            w=intent(c,k+edge)
            run(k+edge,w,'near')
        for key,pairs in input0['withdraw'].items():
            if key.split('-')[0]!=k:continue
            name0=key.split('-')[-1];w=intent(c,k).copy()
            mask=np.ones(N+1)
            for l,h in pairs:w[l:h]=bank(c)[B][l:h];mask[l:h]=0.
            run(name0,w,'withdraw',mask=mask)
        run('noGuard',intent(c,k),'ablate',mask=np.zeros(N+1))
        run('shieldOnly',intent(c,B),'ablate')
    csvout(T,'controls-'+c+'-'+k,output)
    return output
def pairedlegacy(c,k):
    # Keep the original JMS103 and its own upstream chain independent.
    ref=legacy(c);x=retrieve(c,k)[0];result=[]
    goal=min(a.vol(x),a.vol(ref));high=k if a.vol(x)>=a.vol(ref)else J
    alpha=1.;gap=max(a.vol(x),a.vol(ref))/goal-1.
    trials=[[alpha,gap]];best=(gap,alpha,None)
    for j in range(5):
        if best[0]<=.005:break
        if not j:alpha=min(.99,estimate(x if high==k else ref,goal))
        else:
            (s0,g0),(s1,g1)=trials[-2:]
            alpha=float(np.clip(s1-g1/np.clip((g1-g0)/(s1-s0),.12,2.),.25,1.))
        if min(abs(alpha-s0[0])for s0 in trials)<1e-7:break
        if high==k:y=replay(c,intent(c,k),alpha)[0]
        else:
            # Only a historical comparator, keep the parent's actual published calibration rule.
            if alpha*1.075<.8:break
            y=other.oldscaled(c,alpha*1.075)
        gap=a.vol(y)/goal-1.;trials.append([alpha,gap])
        if abs(gap)<best[0]:best=(abs(gap),alpha,y)
    err,sel,new=best
    if new is not None:z.store(pf(T,c,k+'-old'),**{f:new[f]for f in ['nav','rows','turn','cal']})
    for mode in ['raw','risk']:
        v=new if mode=='risk'and high==k and new is not None else x
        u=new if mode=='risk'and high==J and new is not None else ref
        for ph in ['full','actual','late']:
            l,r=clock[ph];rv=a.metric(u,u,l,r)
            result.append(dict(cost=c,key=k,mode=mode,phase=ph,high=high,alpha=sel if mode=='risk'else 1.,
                 err=a.vol(v)/a.vol(u)-1.,refCM=rv['calmar'],refDD=rv['dd'],refCAGR=rv['cagr'],**a.metric(v,u,l,r)))
    return result
def work(job):
    kind,args=job
    if kind=='scenarios':return kind,case(*args)
    if kind=='tests':return kind,control(*args)
    return kind,pairedlegacy(*args)
def run():
    if (T/'results.json').exists():return check(T)
    frozen();keys=reps()
    jobs=[('scenarios',(c,k,sc))for sc in scenes for k in keys for c in costs]+[('tests',(c,k))for k in [*keys,'W']for c in costs]+[('legacy',(c,k))for k in keys for c in costs]
    writestage(T,'challenges',[FLOW,P,E,M,MX],dict(jobs=jobs,comparators='对原103另做配对归因。研究方案只调整加密，若旧103波动更高，旧103自身沿用原组合缩放规则，列出改动侧和误差。仅作对照，不用于按全窗重选。'),__file__)
    tabs=defaultdict(list)
    with ProcessPoolExecutor(int(os.environ.get('JMS117_WORKERS',5)))as pool:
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