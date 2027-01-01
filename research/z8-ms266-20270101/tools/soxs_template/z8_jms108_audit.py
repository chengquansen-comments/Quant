"""Score frozen raw, volatility-matched and chronological portfolios."""
from .z8_jms108_cross import *
from . import z8_jms108_test_r1 as stress0,z8_jms108_cross as cross,z8_jms108_heritage_r1 as history
T=stress0.T
L=history.L
rb=a.rb
def ret(x):return np.diff(x['nav'])/x['nav'][:-1]
def navigate(c,k):
    if k==J:return legacy(c)
    if k in sides:return load(pathfile(T,c,k[:3]+'-'+k))
    return mainpath(c,k)
def families(out,leaders):
    archived=load(L/'families.npz')
    added=[*config,C,*[q for k in leaders for q in near[k]]]
    keys=[B,*added]
    local={c:np.column_stack([ret(navigate(c,k))for k in keys])for c in costs}
    old=list(archived['keys'])
    union={c:np.column_stack([archived[c],local[c][:,1:]])for c in costs}
    np.testing.assert_allclose(union['main'][:,old.index('MS/'+B)],local['main'][:,0],atol=1e-10)
    for pop,names,arr,tries in [('local',keys,local,len(keys)),('cumulative',old+added,union,750+len(added))]:
        for ph in ['full','design','late','pre','post']:
            lo,hi=segments[ph];used={};keep=[];slots=[]
            for j,k in enumerate(names):
                code=tuple(np.rint(arr[c][lo:hi,j]*1e10).astype('i8').tobytes()for c in costs)
                if code not in used:used[code]=len(keep);keep.append(j)
                slots.append(used[code]);out['family'].append(dict(scope=pop,phase=ph,key=k,representative=names[keep[slots[j]]]))
            mat={c:arr[c][lo:hi,keep]for c in costs}
            for n in (6,8):
                z0=rb.audit.pbo(mat,n,[names[j]for j in keep])
                out['pbo'].append(dict(scope=pop,phase=ph,n=n,inputs=len(names),unique=len(keep),pbo=z0['pbo'],splits=len(z0['splits']),ties=sum(t['rank_fraction']==.5 for t in z0['splits'])))
                for rec in z0['splits']:out['folds'].append(dict(scope=pop,phase=ph,n=n,**rec))
            for k in added:
                for c in costs:
                    val=rb.dsr(mat[c],slots[names.index(k)],tries)
                    out['dsr'].append(dict(scope=pop,phase=ph,key=k,cost=c,trials=tries,**(val or {})))
    z.store(A/'daily_family.npz',keys=np.asarray(keys),**local)

def attribution(tab,c,k,x,b):
    raw=pack(c)[B];new=pack(c)[k]
    l=0;g=load(Q/f'main-{c}.npz')['gain'][-1300:]
    move=(new-raw)[:-1]
    # Compare strategy request, post-risk goal, closing inventory and actually charged portfolio P&L.
    for ph,(l0,h0) in segments.items():
        l=max(cut,l0)-cut;h=h0-cut
        sl=slice(l,h);s0=slice(l0,h0)
        xn=x['rows'][s0];bn=b['rows'][s0]
        q=x['goal'][sl,:4];p=b['goal'][sl,:4]
        dx=xn[:,:3]-bn[:,:3]
        f=xn[:,4:7].mean(0)/bn[:,4:7].mean(0)
        matched=bn[:,:3]*f
        reserve=(1.-xn[:,7])/(1.-bn[:,7])
        eq=bn[:,:2].sum(1)*reserve+bn[:,2]
        assert min(1+eq)>0
        ticket=move[sl];alt=(ticket[:,1:]*g[sl,1:]).sum()
        rawDelta=(new[sl].sum(1)-raw[sl].sum(1))
        tab['contribution'].append(dict(cost=c,key=k,phase=ph,affected=int(sum(ticket[:,0]>1.e-10)),rawMax=max(abs(rawDelta)),meanBTC=ticket[:,0].mean(),
            goalDiffMean=np.mean(q.sum(1)-p.sum(1)),goalAbsolute=np.mean(abs(q.sum(1)-p.sum(1))),goalBTC=(q[:,0]-p[:,0]).mean(),
            actualDiff=np.mean(xn[:,4]-bn[:,4]),actualBTC=(x['core'][sl,0]-b['core'][sl,0]).mean(),
            markedBTC=ticket[:,0]@g[sl,0],markedALT=alt,crypto=dx[:,0].sum()*S,semi=dx[:,1].sum()*S,third=dx[:,2].sum()*S,
            sameReserve=np.prod(1.+xn[:,:3].sum(1))/np.prod(1.+eq)-1,meanReserve=xn[:,7].mean(),reserveResidual=max(abs(reserve*(1-bn[:,7])-(1-xn[:,7]))),
            nominal=np.prod(1.+xn[:,:3].sum(1))/np.prod(1.+matched.sum(1))-1,nominalResidual=max(abs(xn[:,4:7].mean(0)-bn[:,4:7].mean(0)*f)),
            cashDelta=np.mean(xn[:,7]-bn[:,7]),transferDelta=x['book'][sl,16].sum()-b['book'][sl,16].sum(),fundDelta=x['book'][sl,15].sum()-b['book'][sl,15].sum()))
    if k not in lockinfo()['reps']:return
    d=np.diff(np.log(x['nav']/b['nav']))[cut:]
    active=move[:,0]>1.e-10
    for j in range(1300):
        if not active[j] and abs(d[j])<1e-10:continue
        tab['trace'].append(dict(cost=c,key=k,day=dates[cut+j],end=dates[cut+j+1],rawBTC=raw[j,0],extra=move[j,0],
            baseline=sum(raw[j]),request=sum(new[j]),strategy=x['rights'][j,7],goal=x['goal'][j,0],held=x['core'][j,0],
            pending=x['approval'][j,38],changeHeld=x['core'][j,0]-b['core'][j,0],changeNet=x['book'][j,0]-b['book'][j,0],
            log=d[j],active=int(active[j])))
    for i,j in np.flatnonzero(np.diff(np.r_[False,active,False].astype(int))).reshape(-1,2):
        tab['episodes'].append(dict(cost=c,key=k,start=dates[cut+i],end=dates[cut+j],n=j-i,
               relative=np.expm1(d[i:j].sum()),btc=(move[i:j,0]*g[i:j,0]).sum(),alt=(move[i:j,1:]*g[i:j,1:]).sum(),
               first5=np.expm1(d[i:i+5].sum()) if i+5<=len(d)else None))
def assess(tab,c,k,x,b,use):
    tag=dict(cost=c,key=k,mode=use)
    ld=np.diff(np.log(x['nav']/b['nav']));ld[abs(ld)<1e-12]=0.
    for ph,(l,h)in (segments|{'dual':(cut,1091),'native94':(N-94,N)}).items():
        s0=a.metric(x,b,l,h);r=a.metric(b,b,l,h)
        tab['metrics'].append(dict(**tag,phase=ph,first=dates[l],end=dates[h],refCM=r['calmar'],refDD=r['dd'],refYear=r['cagr'],
            refSort=r['sortino'],refTurn=r['turn'],vol=a.vol(x,l,h),refVol=a.vol(b,l,h),riskGap=a.vol(x,l,h)/a.vol(b,l,h)-1.,**s0))
        if ph not in ('full','pre','post','late'):continue
        for w in [126,252]:
            for tail in (False,True):
                r0=rb.windows(dates[l:h+1],x['nav'][l:h+1],b['nav'][l:h+1],w,tail)
                tab['windows'].append(dict(**tag,phase=ph,n=w,tail=tail,win=r0['wins'],count=r0['count'],joint=sum(y['joint']for y in r0['rows']),rest=r0['remainder'],status=r0['status']))
                for rec in r0['rows']:tab['windows_detail'].append(dict(**tag,phase=ph,n=w,tail=tail,**rec))
    for flavor,groups in [('events',breaks),('blocks',[(i,min(N,i+63))for i in range(cut,N,63)])]:
        vals={str(i):float(ld[l:h].sum())for i,(l,h)in enumerate(groups)}
        ca=rb.concentration(vals)
        for j,(l,h)in enumerate(groups):
            tab['events'].append(dict(**tag,group=flavor,idx=j,start=dates[l],end=dates[h],log=vals[str(j)],excess=np.expm1(vals[str(j)])))
        tab['concentration'].append(dict(**tag,group=flavor,**ca,residual=ld.sum()-sum(vals.values())))
    ts=np.array(dates[1:])
    mask=(ts>='2026-04-01')&(ts<='2026-06-30')
    assert sum(mask)==62
    for y in range(2021,2027):
        ii=np.flatnonzero((ts>=str(y))&(ts<str(y+1)))
        l=ii[0];h=ii[-1]+1
        tab['years'].append(dict(**tag,year=y,first=dates[l],last=dates[h],gain=x['nav'][h]/x['nav'][l]-1,ref=b['nav'][h]/b['nav'][l]-1,
            rel=np.expm1(ld[ii].sum()),without=np.expm1(ld.sum()-ld[ii].sum()),noQ2=np.expm1(ld[~mask].sum())))
    return ld
def sample(tab,k,use,v):
    for ph in ['full','late','post']:
        l,h=segments[ph];n=h-l
        d=v[l:h]
        cs=np.vstack((np.zeros(2),np.tile(d,(2,1)).cumsum(0)))
        for width in (63,126):
            rng=np.random.default_rng(108000+width)
            freq,rem=divmod(n,width);ii=rng.integers(0,n,(5000,freq));rr=rng.integers(0,n,5000)
            dist=np.expm1((cs[ii+width]-cs[ii]).sum(1)+cs[rr+rem]-cs[rr])
            for j,c in enumerate(costs):
                lo,mid,hi=np.quantile(dist[:,j],[.025,.5,.975])
                tab['bootstrap'].append(dict(key=k,mode=use,cost=c,phase=ph,width=width,low=lo,median=mid,high=hi,positive=(dist[:,j]>1.e-10).mean(),both=(dist.min(1)>1.e-10).mean()))
def run():
    if (A/'results.json').exists():return check(A)
    for p in (I,P,V,T,Y,L):check(p)
    reps=lockinfo()['reps'];winner=lockinfo()['leader']
    freeze(A,'assessment',[D,I,P,V,T,Y,L,JA,a.auditN],dict(
        scope='所有20条常规与配平条件，不把事后最高当开发胜者。主族包括MS185EM、20条新路径、同壳103和4个预定邻档。累计读取MS历史729列和旧103所在119列，按双成本1e-10去重。旧MS尝试次数748并计两次未完成尝试。新25项，旧119列若全部已出现不重复增加DSR次数。保留完整分列和数据缺口。开发期校准和后段漂移单列。按收益对数差拆年度、共同14组及63期；另用63和126期同步循环抽块5000次。等名义和同预留均只归因。',locked=reps),__file__)
    out=defaultdict(list)
    families(out,reps)
    for k in [B,J,C,*config]:
        for mode in ['raw','risk'] if k not in [B,J] else ['raw']:
            delta=[]
            for c in costs:
                x,b=matched(c,k) if mode=='risk'else (navigate(c,k),host(c))
                delta.append(assess(out,c,k,x,b,mode))
                if mode=='raw'and k not in [B,J]:
                    attribution(out,c,k,x,b)
                if k!=J:
                    if mode=='raw' or float(fits()[c,k]['scale'])==1.075:
                        mm=baseline(c)[1] if k==B else load(pathfile(P,c,k+'-minutes'))
                    else:mm=load(pathfile(P,c,k+'-fit-minutes'))
                    ex,_,_=stress(x,mm)
                    out['execution'].append(dict(cost=c,key=k,mode=mode,**ex,**trade(x)))
            if k in config:sample(out,k,mode,np.stack(delta,1))
    for n,rows in out.items():csvout(A,n,rows)
    done(A,leader=winner,representatives=reps,passed=[],history='seen')
if __name__=='__main__':
    try:run()
    except Exception:fail(A);raise
