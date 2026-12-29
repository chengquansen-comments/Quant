"""Fixed screening rule and independent policy replays for the finalists."""
from .z8_mh_joint import *
from . import z8_mx_challenge as matching
from .z8_r10_run_r1 import RUN as EARLY_RUN
from . import z8_r10_book_r1 as book
K=H/'07-challenge-r2'
stresses=['single','half','stuck','half3','exOil','native']
def base_control(k):
    same=[t for t in allkeys if t[:2]==k]
    admitted=[t for t in same if qualify(t)]
    def valid(t):
        for c in COST:
            for ph in ['full','pre','post']:
                u=stats(hist(c,t),*spans[ph]);v=stats(hist(c,k),*spans[ph])
                if u['calmar']<v['calmar']-1.e-9:return False
                if ph=='post'and (u['multiple']<v['multiple']or u['dd']>v['dd']+1.e-9):return False
        return True
    keep=[u for u in same if valid(u)]
    chosen=max(admitted or keep or same,key=lower)
    return dict(leader=max(same,key=lower),eligible=admitted,kept=keep,observed=chosen)
def ret(x):return np.diff(x['nav'])/x['nav'][:-1]
def event_ranges(group='month'):
    ts=np.array([t[:7]if group=='month'else t[:4]+'Q'+str((int(t[5:7])-1)//3+1) for t in dates[LAUNCH+1:]])
    result={}
    for label in sorted(set(ts)):
        ix=np.flatnonzero(ts==label);result[label]=(LAUNCH+int(ix[0]),LAUNCH+1+int(ix[-1]))
    return result
def gains(x,y,group='month'):
    edge=np.diff(np.log(x['nav']/y['nav']))
    return {n:float(sum(edge[l:h]))for n,(l,h)in event_ranges(group).items()}
def remove(k):
    mths=event_ranges()
    masks={(AUG,),(MAY,),tuple(sorted([MAY,AUG]))}
    for c in COST:
        x,y=hist(c,k),hist(c,k[:2])
        d=gains(x,y);f=sorted([n for n,v in d.items()if v>1.e-12],key=d.get,reverse=True)
        for length in [1,3]:
            if len(f)>=length:masks.add(tuple(sorted(mths[n]for n in f[:length])))
        r=gains(x,y,'quarter')
        if max(r.values())>0:masks.add((event_ranges('quarter')[max(r,key=r.get)],))
    return sorted(masks)
def timeplan(p,mode):
    # All configurations are historical; never switch to another host while walking.
    group=[k for k in allkeys if k[:2]==p]
    vals=[p]*N;steps=[]
    for i in range(504,N,126):
        l=0 if mode=='expand'else max(0,i-505)
        selected=max([p,*group],key=lambda t:min(stats(hist(c,t),l,i-1)['calmar']for c in COST))
        h=min(N,i+126);vals[i:h]=[selected]*(h-i)
        steps.append(dict(mode=mode,trainStart=dates[l],trainEnd=dates[i-1],first=dates[i],end=dates[h],chosen=selected))
    return vals[CUT:],steps
def scheduled(c,p,plan):
    w=eng.inp(c)['clip'].copy();signal=np.zeros(1301);brake=signal.copy()
    for i,k in enumerate(plan):
        if k==p:continue
        w[i]=request(c,k)[i]
        s0,v0=security(c,k);signal[i]=s0[i];brake[i]=v0[i]
    if plan[-1]!=p:w[-1]=request(c,plan[-1])[-1]
    fn=bindcredit(signal,brake)
    leg=eng.leg(c,'live');th=[z.spec[p][2]]*1301
    prior=fn(c,'normal',None,eng.inp(c)['base'],leg,th,['base']*1301,None)
    x=fn(c,'normal',None,w,leg,th,['clip']*1301,prior)
    result=joined(c,p,x)
    np.testing.assert_allclose(result['nav'][:505],hist(c,p)['nav'][:505],rtol=1.e-10)
    return result
@lru_cache(12)
def expanded(c,k):
    opt=config0(k)
    out=calculate(opt,True);err=validate(opt,True,out)
    req=j.t.make(c,{d:(v,)for d,v in out.items()},0)
    d0=np.load(EARLY_RUN/'R-main.npz')['dates'][:-1]
    signal=np.stack([out[d] if d>='2021-01-04'else np.zeros(4)for d in d0])
    assert not signal[:,3].any()
    # In the extended test the new two-asset series is injected before volatility, capital and risk approval.
    fn=m.d.locally(eng.early_bank,inp=lambda tag:{'early':signal})(c,'live',z.spec[k[:2]][2],True)
    pre=m.d.locally(book.simulate,bank=fn)('R',c)
    late=runleg(c,k,wide=True,override=req)
    return eng.join(late,pre)
def stressbase(c,b,case):
    if b in ['R','B']:return eng.anchored(c,b,case)
    return eng.load(a.pressure.Z/f'{case}-{c}-{b}.npz')
def simscale(c,k,scale):
    if k in controls:return matching.scaled(c,k,scale)
    # Only the original 1300 sessions enter the 318-period comparison.
    x=runleg(c,k,scale=scale)
    return joined(c,k[:2],x)
def pair(c,k,b):
    p=hist(c,k);q=hist(c,b)
    gross=lambda x:float(x['rows'][LAUNCH:,3].mean())
    tag,high,low=(k,p,q)if gross(p)>gross(q)else(b,q,p)
    factor=1.075;best=(abs(gross(high)-gross(low)),factor,high);log=[]
    for i in range(4):
        if best[0]<=.001:break
        factor=float(min(1.075,factor*(1-(gross(high)-gross(low))/high['rows'][LAUNCH:,4:6].sum(1).mean())))
        high=simscale(c,tag,factor);gap=abs(gross(high)-gross(low))
        log.append([factor,gap])
        if gap<best[0]:best=gap,factor,high
    gap,factor,high=best;x,y=(high,low)if k==tag else(low,high)
    a1,a2=[stats(item,LAUNCH,N)for item in (x,y)]
    store(K/f'match-{k}-{b}-{c}.npz',nav=x['nav'],ref=y['nav'],cal=x['cal'],refcal=y['cal'],rows=x['rows'],other=y['rows'])
    return dict(cost=c,key=k,ref=b,factor=factor,scaled=tag,attempts=log,error=gap,ok=int(gap<=.001),relative=a1['multiple']/a2['multiple']-1,cm=a1['calmar'],refcm=a2['calmar'],dd=a1['dd'],refdd=a2['dd'])
def diag(c,k,b,x,ph='post'):
    l,h=spans[ph];sx=stats(x,l,h);sy=stats(hist(c,b),l,h)
    return dict(cost=c,key=k,ref=b,phase=ph,**sx,relative=sx['multiple']/sy['multiple']-1,delta=sx['calmar']-sy['calmar'])
def checkone(job):
    c,picks=job;eng.boot()
    tables={s:[]for s in ['execution','withdraw','matched','extended','walk']}
    for k in picks:
        p=k[:2]
        print('verify',c,k,flush=True)
        x=expanded(c,k)
        store(K/f'wide-{c}-{k}.npz',**x)
        for mask in remove(k):
            label0='_'.join(dates[l]+'~'+dates[h]for l,h in mask)
            name0=f'omit-{c}-{k}-{label0}.npz'
            if k=='07-47':
                x=eng.load(H/'07-challenge-r1'/name0)
                prior=eng.load(H/'07-challenge'/name0)
                for field in x:np.testing.assert_array_equal(x[field],prior[field])
            else:x=joined(c,p,runleg(c,k,mask=mask))
            np.testing.assert_allclose(x['nav'][:mask[0][0]+1],hist(c,k)['nav'][:mask[0][0]+1],rtol=1.e-10)
            label='_'.join(dates[l]+'~'+dates[h]for l,h in mask)
            file=f'omit-{c}-{k}-{label}.npz';store(K/file,**x)
            for b in [p,'R','B']:
                tables['withdraw'].append(dict(**diag(c,k,b,x),label=label,file=file,removed=len(mask)))
        print('withdrawn',c,k,flush=True)
        for b in [p,'R','B']:tables['matched'].append(pair(c,k,b))
        print('matched',c,k,flush=True)
        x=expanded(c,k)
        for ph in ['full','pre','post']:tables['extended'].append(diag(c,k,p,x,ph))
        for mode in ('rolling','expand'):
            plan,_=timeplan(p,mode)
            x=scheduled(c,p,plan);store(K/f'walk-{mode}-{p}-{c}.npz',**x)
            for b in [p,'R','B']:tables['walk'].append(dict(**diag(c,k,b,x),method=mode))
        print('extended',c,k,flush=True)
    for case in [*stresses]:
        for k in picks:
            p=k[:2];x=runleg(c,k,case)
            store(K/f'{case}-{k}-{c}.npz',**x)
            for b in [p,'R','B']:
                y=stressbase(c,b,case)
                a0=0 if case=='native'else 982
                n=len(x['nav'])-1
                j0=0 if not a0 else days[LAUNCH]-days[CUT]
                rx,ry=[v0['nav'][a0:]for v0 in (x,y)]
                cm,cmref=[rb.engine.nav_stats(u,dates[-len(rx):])['calmar']for u in (rx,ry)]
                cs=[max(1-v0['cal'][j0:]/np.maximum.accumulate(v0['cal'][j0:]))for v0 in (x,y)]
                hits=[];over=[]
                if case!='native':
                    for v0 in (x,y):
                        close,ex=pressure28(v0,1.3,.45,.15)
                        hits.append(int(sum(close[a0:]>=1)));over.append(int(sum(ex[a0:]>=1)))
                tables['execution'].append(dict(cost=c,key=k,ref=b,case=case,n=n-a0,relative=(rx[-1]/rx[0])/(ry[-1]/ry[0])-1,
                    cm=cm,refcm=cmref,dd=cs[0],refdd=cs[1],hits=hits,overlap=over))
            print(case,c,k,time.strftime('%H:%M:%S'),flush=True)
    for name,tbl in tables.items():tab(K/f'{name}-{c}.csv',tbl)
def main():
    check(J)
    picks={p:base_control(p)for p in parents}
    active=[r['observed']for r in picks.values()]
    schedule={p+mode:timeplan(p,mode)[1]for p in parents for mode in ('rolling','expand')}
    lock(K,'validation',dict(policy=protocol,repair='补齐双币反证使用的R10目录及模拟函数导入，复核全部路径，保留旧失败记录。',previous=[digest(H/q/'failed_run.json')for q in ['07-challenge','07-challenge-r1']],picks=picks,withdraw={k:remove(k)for k in active},schedule=schedule,
        assurance='每个母版检验严格入围最高项，无则列保住两段Calmar及入篮后收益风险者，仍无则只检验原始第一并保留淘汰。等平均总名义只缩高侧实际重演，最多4次误差≤0.001。月份、季度回撤切回母版，预热与组合义务延续；早启对照、额外延迟、减仓及第三仓半量、旧仓阻塞、去油、原生94期。历史训练504期、每126期选一次隔离1期。'),[P,B,V,J],allnames)
    writer.write_frozen(K/'selected.json',picks)
    print('selected',picks,flush=True)
    with ProcessPoolExecutor(2)as pool:list(pool.map(checkone,[(c,active)for c in COST]))
    seal(K,checks=active)
if __name__=='__main__':
    try:main()
    except Exception as e:fail(K,e);raise
