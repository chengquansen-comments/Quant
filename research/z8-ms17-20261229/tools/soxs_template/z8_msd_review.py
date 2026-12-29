"""Paired interventions and execution audit. All results remain research only."""
from .z8_msd_engine import *
from unittest.mock import patch
from .z8_jy_recombine_audit_r1 import pressure28
@lru_cache(64)
def path(c,k):
    return prior.get(c,k)if k in ref else eng.load(P/f'{c}-{k}.npz')
def low(k):
    return min(z.metric(path(c,k))['calmar'] for c in COST)
def preserved(k):
    def meets(c):
        a0,b=[z.metric(path(c,n))for n in (k,'D')]
        return a0['cagr']>=b['cagr']-1.e-10 and a0['dd']<=b['dd']+1.e-10 and a0['calmar']>=b['calmar']-1.e-10
    return all(meets(c)for c in COST)
def choose_test():
    keep=[k for k in centers if k!='18a'and preserved(k)]
    return ['18a',max(keep or [k for k in centers if k!='18a'],key=low)]
def strongest(k,c):
    values=np.diff(np.log(path(c,k)['nav']/path(c,'D')['nav']))
    # Pre-existing blocks; the whole early proxy is its own segment.
    s=[sum(values[l:r])for l,r in blocks]
    return [int(i)for i in np.argsort(-np.array(s))if s[i]>1.e-11]
def months(indexes):
    d0=dates[:-1]
    resets=[i for i,t in enumerate(d0)if i in (0,CUT)or t[:7]!=d0[i-1][:7]]
    return sorted({d0[i][:7]for i in resets if any(blocks[g][0]<=i<blocks[g][1]for g in indexes)})
def scenarios(k):
    choices={'E03':{'2022-01':'B'},'oilGroups':{t:'B'for q in groups.values() if set(q)&set(oil)for t in q}}
    # Use terminal consequences, not just same-month cash.
    for c in COST:
        ranked=strongest(k,c)
        for n in [1,3]:
            if len(ranked)>=n:choices[c+str(n)]={t:'D' for t in months(ranked[:n])}
    return choices
def recovery_test(c,case,base):
    original=inspect.getsource;seen=set()
    before="extra=dict(confirmed=max(0.,sold*(1-d.fee)-buys*(1+d.fee)))"
    after="extra=dict(confirmed=max(0.,sum((q.get(s,0.)-units[s])*op[s] for s in universe)-amount*d.fee))"
    def replace(fn):
        src=original(fn)
        if before in src:
            seen.add(fn.__module__)
            return src.replace(before,after)
        return src
    with patch.object(inspect,'getsource',replace):
        x,doc=replay(c,'D',case)
    corrected=water(x)[:,4].clip(0.)
    return dict(cost=c,scene=case,changed=int(np.sum(abs(x['trace'][:,15]-base['trace'][:,15])>1.e-6)),
      matched=int(np.sum(abs(x['trace'][:,15]-corrected)<1.e-6)),signals=' '.join(sorted(seen)),navError=max(abs(x['nav']/base['nav']-1.)),
      ledgerError=max(abs(x['book'][:,0]-base['book'][:,0])),goalError=np.max(abs(x['goal']-base['goal'])))
def match(c,k,ref0):
    x,y=path(c,k),path(c,ref0)
    g=lambda q:q['rows'][:,3].mean()
    tag,hi,lo=(k,x,y) if g(x)>g(y)else(ref0,y,x)
    best=(abs(g(x)-g(y)),1.075,hi)
    step=1.075;record=[]
    for _ in range(4):
        if best[0]<=.001:break
        step=float(min(1.075,step*(1-(g(hi)-g(lo))/hi['rows'][:,4:6].sum(1).mean())))
        late,_=replay(c,tag,scale=step)
        hi=eng.join(late,early(c,tag,{},step))
        err=abs(g(hi)-g(lo));record.append([step,float(err)])
        if err<best[0]:best=err,step,hi
    gap,alpha,hi=best
    u,v=(hi,lo) if tag==k else(lo,hi)
    h.store(U/f'match-{c}-{k}-{ref0}.npz',nav=u['nav'],ref=v['nav'],rows=u['rows'],other=v['rows'],cal=u['cal'],othercal=v['cal'])
    return dict(cost=c,key=k,ref=ref0,changed=tag,scale=alpha,attempts=record,error=gap,ok=int(gap<=.001),**pair.compare(u,v,'full'))
def carry(c,k,controls):
    late0,doc=replay(c,k,overrides=controls)
    src=early(c,k,controls) if any(m0<'2021-11'for m0 in controls)else early(c,k,{})
    return eng.join(late0,src)
def walk(mode):
    candidates=['D',*centers];schedule={};records=[]
    for i in range(504,N,126):
        low0=0 if mode=='expand'else max(0,i-505);h0=min(N,i+126)
        rank=lambda k:min(z.metric(path(c,k),low0,i-1)['calmar']for c in COST)
        pick=max(candidates,key=rank)
        for n in range(i,h0):
            if dates[n][:7]!=dates[n-1][:7]:schedule[dates[n][:7]]=pick
        records.append(dict(mode=mode,train=dates[low0],end=dates[i-1],first=dates[i],until=dates[h0],winner=pick,calmar=rank(pick)))
    return schedule,records

def job(c):
    eng.boot();selected=choose_test()
    tests={n:[]for n in ('withdraw','matched','walk','stress','field','recovery')}
    registry={}
    for k in list(dict.fromkeys([*centers,*[k for k in candidates if preserved(k)]])):
        registry[k]=scenarios(k) if k in selected else dict(E03={'2022-01':'B'})
        cache={}
        for label,mask in registry[k].items():
            token=tuple(sorted(mask.items()))
            if token not in cache:
                x=carry(c,k,mask)
                first=next(i for i,t in enumerate(dates) if t[:7] in mask)
                np.testing.assert_allclose(x['nav'][:first+1],path(c,k)['nav'][:first+1],rtol=1.e-10)
                cache[token]=x
            x=cache[token]
            y=path(c,k)
            if label=='E03':ref0=eng.load(prior.P/f'{c}-E03.npz')
            elif label=='oilGroups':ref0=eng.load(prior.P/f'{c}-U01.npz')
            else:ref0=path(c,'D')
            h.store(U/f'{c}-{k}-{label}.npz',**x)
            tests['withdraw'].append(dict(cost=c,key=k,case=label,groups=','.join(mask),effect=np.log(y['nav'][-1]/x['nav'][-1]),
                   vsB=x['nav'][-1]/path(c,'B')['nav'][-1]-1,**pair.compare(x,ref0,'full')))
        print(c,k,'switch',flush=True)
    for k in selected:
        tests['matched'].append(match(c,k,'D'))
        print(c,k,'matched',flush=True)
    for mode in ['expand','rolling']:
        plan,_=walk(mode)
        x=carry(c,'D',plan)
        np.testing.assert_allclose(x['nav'][:505],path(c,'D')['nav'][:505],rtol=1.e-10)
        h.store(U/f'{mode}-{c}.npz',**x)
        for k in ('D','B','A'):
            y=path(c,k)
            relative=lambda v:v['nav'][-1]/v['nav'][504]
            tests['walk'].append(dict(cost=c,method=mode,ref=k,relative=relative(x)/relative(y)-1,**z.metric(x,504,N),refCM=z.metric(y,504,N)['calmar']))
    for case in ['normal',*extra]:
        base=book.original(c,'02',case)
        if case in ['normal','half3']:
            test,doc=replay(c,'D',case)
            for f in base:np.testing.assert_array_equal(base[f],test[f])
            tests['field'].append(recovery_test(c,case,base))
        for k in ['D',*selected]:
            if case=='normal':x=eng.load(P/f'late-{c}-{k}.npz')
            elif k=='D':x=base
            else:
                x,doc=replay(c,k,case)
                h.store(U/f'{case}-{k}-{c}.npz',**x)
                if case!='native':crosscheck(x,doc)
            tests['stress'].append(dict(cost=c,key=k,scenario=case,**a.stressrow(x,base,case)))
            if case!='native':
                w=water(x);mask=(w[:,0]>1.e-6)&(x['third']<1.e-12)
                tests['recovery'].append(dict(cost=c,key=k,case=case,need=sum(w[:,1]),net=sum(w[:,5]),coverage=sum(w[:,5])/max(1.e-12,sum(w[:,1])),
                    flat=sum(mask),positive=int(sum(w[mask,4]>1.e-6)),oldOver=int(sum(w[mask,6]>w[mask,4]+1.e-6)),old=sum(w[mask,6]),true=sum(w[mask,4]),remaining=sum(w[mask,7])))
        print(c,case,flush=True)
    for k,rows in tests.items():tab(U/f'{k}-{c}.csv',rows)
def tasks():
    verify_run(P)
    picks=choose_test()
    policies={k:scenarios(k)for k in picks}
    cfg={**names,**{f'Z8.MS23-{k}-{n}@0.1.0':t for k,plans in policies.items()for n,t in plans.items()},
         'Z8.MS23-expand@0.1.0':walk('expand')[0],'Z8.MS23-rolling@0.1.0':walk('rolling')[0]}
    lock(U,'23-review',[P,D,prior.P,ms.P,h.K],dict(versions=cfg,picks=picks,masks=policies,logic='先检验5个中心和保住收益回撤的其他方案在E03切回共同B后相对MS02同切回版本的增量。主检验同时撤所有布油分歧段。再将相对MS02的最大正贡献段和前三段并集在各自月初改用MS02。固定504期训练、隔离一个决策、锁住126期，至下个选标再切换，仅训练期选。六个执行场景，半量用净变现复核原计划字段。'))
    tab(U/'schedule.csv',walk('expand')[1]+walk('rolling')[1])
    with ProcessPoolExecutor(2)as pool:list(pool.map(job,COST))
    done(U,selected=picks)
if __name__=='__main__':
    try:tasks()
    except Exception as e:fail(U,e);raise
