"""Counterfactual exclusions and execution tests. Use sealed trajectory keys only."""
from .z8_jms108_run import *
from . import z8_jms108_run as runner
from collections import defaultdict
T=home/'04-challenge-r1'
@lru_cache(1)
def lockinfo():return read(V/'results.json')['results']
@lru_cache(1)
def fits():return {(r['cost'],r['key']):r for r in table(P,'fit')}
@lru_cache(8)
def mainpath(c,key):
    return host(c)if key==B else load(pathfile(P,c,key))
def matched(c,k):
    r=fits()[c,k]
    high=r['high']
    xx=mainpath(c,k);b=host(c)
    if float(r['scale'])!=1.075 or float(r['base'])!=1.075:
        y=mainpath(c,k+'-fit')
        if high==B:b=y
        else:xx=y
    assert abs(abs(a.vol(xx)/a.vol(b)-1.)-float(r['err']))<.0001
    return xx,b
def exposures(c,k):
    x=mainpath(c,k);y=host(c)
    d=np.diff(np.log(x['nav']/y['nav']))
    return np.array([d[l:h].sum()for l,h in breaks])
def plans(rep):
    out={}
    for k in rep:
        for c in costs:
            vals=exposures(c,k);order=sorted([i for i,v0 in enumerate(vals)if v0>1.e-10],key=lambda i:-vals[i])
            for n in [1,3]:
                if order:out[(k,c+str(n))]=[breaks[i]for i in order[:n]]
        out[(k,'noQ2')]=[(dates.index('2026-03-31'),dates.index('2026-06-30'))]
    return out
def route(kind,ks):
    nav={}
    for c in costs:
        for k in ks:nav[c,k]=mainpath(c,k)['nav'].copy()
    route=[B]*1301;folds=[]
    for j in range(525,N,126):
        l=0 if kind=='expand' else j-525
        h=min(N,j+126)
        def score0(k):
            def cm(y):
                x=y[l:j-20]
                return ((x[-1]/x[0])**(365.25/(days[j-21]-days[l]))-1)/max(1e-12,max(1-x/np.maximum.accumulate(x)))
            return min(cm(nav[c,k])for c in costs)
        scores={k:score0(k)for k in ks}
        w=max(ks,key=lambda k:scores[k])
        route[j-cut:h-cut]=[w]*(h-j)
        folds.append(dict(type=kind,first=dates[l],lock=dates[j-21],day=dates[j],end=dates[h],key=w,**scores))
    route[-1]=route[-2]
    return route,folds
def pathdec(c,r):
    return np.stack([pack(c)[k][i] for i,k in enumerate(r)])
def trade(x):
    o=x['order'];b=x['book']
    return dict(fills=o[:,:,1].sum()/o[:,:,0].sum(),reduce=o[:,1:,1].sum()/o[:,1:,0].sum(),
        fees=b[:,[14,16,17]].sum(),transfer=b[:,16].sum(),fund=b[:,15].sum(),
        held=np.mean(x['core'][:,0]),requested=np.mean(x['rights'][:,7]),target=np.mean(x['goal'][:,0]),
        conflict=int(sum(x['prior']>x['third']+1e-10)),oweGap=np.min(x['decision'][:,22]-np.maximum(x['prior'],x['third'])))
def stress(x,mm):
    parts,p=a.downside(x,mm)
    fixed=a.pair.sheet(dict(x,nav=x['nav'][cut:]),1.5)['fixed']
    h=int(np.argmax(p));phase=max(parts,key=lambda k:parts[k][h])
    assert sum(mm['minutes'])==2723100
    assert max(mm['submit_error'])<1.e-5 and max(mm['close_error'])<1.e-5
    return dict(peak=max(p),pressureDay=dates[cut+h],source=phase,hits=int(sum(p>=1.)),heavy=int(sum(fixed>=1)),maxHeavy=max(fixed),
        firstBuy=max(mm['peak_buy_first']),pending=max(mm['peak_pending']),sameMinute=max(mm['peak_tie_first'])),p,fixed
def invariant(x):
    r=x['rights']
    np.testing.assert_array_equal(r[:-1,7:14],r[1:,:7])
    assert np.max(abs(x['goal'])-abs(r[:,7:14]))<1.e-8
    assert min(x['decision'][:,22]-np.maximum(x['prior'],x['third']))>=-1e-8
    for i,(state,position,ask)in enumerate(zip(r,x['approval'][:,31:38],x['approval'][:,17:24])):
        for h in [position,np.zeros(7),-position,.001*position]:
            assert np.array_equal(a.rights.priority_mask(state[:7],state[7:14],h,ask,'both'),state[14:21].astype(bool))
    held=np.abs(x['approval'][:,31:38])
    flat=np.abs(r[:,7:14])<1e-12
    return dict(states=4*len(r),exitResidue=int(sum(np.any(flat&(held>1e-7),axis=1))),
        reentry=int(sum(np.any((abs(r[:,:7])<1e-12)&(~flat),axis=1))),reverse=int(sum(np.any(r[:,:7]*r[:,7:14]<0,axis=1))))
def scenario(c,k,sc,scale,role):
    # The exact official original-strength scenarios already exist.
    if k==B and scale==1.075:return baseline(c,sc)
    if sc=='normal':
        if scale==1.075:return saved(P,c,k)
        return saved(P,c,role+'-fit')
    tag=f'{role}-base-{sc}' if k==B else k+'-'+sc+('-eq'if scale!=1.075 else '')
    return ensure(T,c,tag,pack(c)[k],sc,scale)
def stress_test(item):
    c,sc=item;rows=[];data0={};time0=time.time()
    for k in lockinfo()['reps']:
        r=fits()[c,k]
        for mode in ['raw','risk']:
            bfac,fac=(1.075,1.075) if mode=='raw' else (float(r['base']),float(r['scale']))
            x,m0=scenario(c,k,sc,fac,k)
            b,bm=scenario(c,B,sc,bfac,k)
            ext=trade(x)
            assert ext['oweGap']>=-1.e-8
            own,v,heavy=stress(x,m0);other,u,tough=stress(b,bm)
            data0[k+mode]=np.column_stack((v,heavy,u,tough))
            audit=invariant(x) if mode=='raw'else {}
            for ph,l,h in [('full',0,N),('late',train,N),('post',1091,N)]:
                ref=a.metric(b,b,l,h)
                rows.append(dict(cost=c,key=k,case=sc,mode=mode,phase=ph,refCM=ref['calmar'],refDD=ref['dd'],refCAGR=ref['cagr'],
                         **a.metric(x,b,l,h),**ext,**{("pressurePeak" if field=="peak" else field):val for field,val in own.items()},refPeak=other['peak'],refHits=other['hits'],refHeavy=other['heavy'],**audit))
    csvout(T,'checks-'+c+'-'+sc,rows)
    z.store(T/(c+'-'+sc+'-peak.npz'),**data0)
    print('execution',c,sc,round(time.time()-time0,1),flush=True)
    return rows
def tests(c):
    r=lockinfo()['reps'];masks=plans(r)
    b=host(c);inputs=pack(c);results=[]
    paths={inputs[k].tobytes():k for k in [B,C,*config]}
    def measure(k,label,w,method):
        who=paths.get(w.tobytes());target=k+'-'+label
        if who is None:
            x=ensure(T,c,target,w,minute=False)[0];paths[w.tobytes()]=target;who=target
            print(c,target,flush=True)
        elif who in [B,C,*config]:x=mainpath(c,who)
        else:x=load(pathfile(T,c,who))
        l=525 if method=='walk'else 0
        ref=a.metric(b,b,l,N)
        results.append(dict(key=k,cost=c,case=label,source=who,kind=method,first=dates[l],refCM=ref['calmar'],refDD=ref['dd'],refCAGR=ref['cagr'],**a.metric(x,b,l,N)))
    for k in r:
        for name in near[k]:measure(k,name,inputs[name],'near')
        for (key,name),pairs in masks.items():
            if key!=k:continue
            w=inputs[k].copy()
            for l,h in pairs:
                left=max(0,l-cut);right=max(0,h-cut)
                w[left:right]=inputs[B][left:right]
                if right==1300:w[-1]=inputs[B][-1]
            measure(k,name,w,'quarter' if name=='noQ2'else 'events')
    for group in ['F','I','all']:
        for how in ['expand','roll']:
            route0=read(T/'schedules.json')[group+how]
            measure(group,how,pathdec(c,route0),'walk')
    csvout(T,'results-'+c,results)
    return results
def job(item):
    c,sc=item
    if sc=='variants':return tests(c)
    return stress_test(item)
def run():
    if (T/'results.json').exists():return check(T)
    check(V);check(P)
    rep=lockinfo()['reps']
    scenes=['normal','single','half','half3','stuck','omit']
    plan={};folds=[]
    for group in ['F','I','all']:
        ks=[B]+[k for k in config if group=='all'or k.startswith(group)]
        for how in ['expand','roll']:
            seq,logs=route(how,ks)
            folds.extend(dict(group=group,**row)for row in logs)
            plan[group+how]=seq
    masks={k+label:l for (k,label),l in plans(rep).items()}
    if not (T/'protocol.json').exists():
        freeze(T,'tests-r1',[P,V,a.pressureN],dict(repair='首版结果表回撤峰值日期与压力峰值重名，拆列，不变更任何策略或门槛。',failed=digest(home/'04-challenge/failed_run.json'),reps=rep,masks=masks,scenes=scenes,train=folds,
            order='原倍率与开发期锁定等风险倍率。完整执行压力采用历史六情景，1.3倍含实际逐分钟持有、在途、先买和同分钟先买，并记录1.5倍固定本金去重日期。原始申请互换时保留既有记忆与未平义务，五成成交和延迟不同情景独立。撤回用两档成本各自最优及前三正组交叉验证，有几组撤几组。邻域、撤回和重选按原倍率重演。按504期训练+21隔离每126期锁定一次，分别对F、I及合并族选，保留母版资格。'),__file__)
    else:assert read(T/'protocol.json')['data_visibility']['source'][Path(__file__).name]==digest(Path(__file__))
    csvout(T,'folds',folds);save(T,'schedules.json',plan)
    out=[];stressrows=[]
    with ProcessPoolExecutor(2)as pool:
        for sc in ['normal','single','variants','half','half3','stuck','omit']:
            rows=list(pool.map(job,[(c,sc) for c in costs]))
            if sc=='variants':
                for row in rows:out+=row
                csvout(T,'challenge',out)
            else:
                for row in rows:stressrows+=row
                csvout(T,'scenarios',stressrows)
    summary=[]
    for c in costs:
        for k in rep:
            for mode in ['raw','risk']:
                arr=[load(T/(c+'-'+sc+'-peak.npz'))[k+mode]for sc in scenes]
                worst=np.maximum.reduce(arr);peak=int(worst[:,0].argmax())
                summary.append(dict(cost=c,key=k,mode=mode,peak=worst[peak,0],day=dates[cut+peak],scenario=scenes[int(np.argmax([row[peak,0]for row in arr]))],
                    hit=int(sum(worst[:,0]>=1.)),heavy=int(sum(worst[:,1]>=1.)),basePeak=max(worst[:,2]),baseHit=int(sum(worst[:,2]>=1.)),baseHeavy=int(sum(worst[:,3]>=1.)),
                    newHeavy=int(sum((worst[:,1]>=1.)&(worst[:,3]<1.)))))
    csvout(T,'stress',summary);done(T,reps=rep,scenarios=scenes)
if __name__=='__main__':
    try:run()
    except Exception:fail(T);raise
