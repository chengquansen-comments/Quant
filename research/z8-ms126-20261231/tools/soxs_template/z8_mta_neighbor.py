"""Post-selection diagnostics on a pre-frozen neighbor. No addition to the selection pool."""
from .z8_mta_audit import *
W1=Y/'20-neighbor'
arm='109b'
def parts():
    def delta(c,t):return np.diff(np.log(data(c,t)['nav']/data(c,'102')['nav']))
    return m.d.locally(counter.cuts,delta=delta)(arm)
def worker_check(c):
    cfg=settings()
    run,fn=entry(cfg)
    summary=[];impact=[];resp=[];cache={}
    for s in ('normal','half','half3','stuck','single','exOil','native'):
        if s in ('normal','half','half3','stuck'):
            x,trace,mm=simulation(c,arm,s,fn)
            h.store(W1/f'intra-{c}-{s}.npz',**mm)
            for tag in ['equity','pending','buy_first','tie_first']:
                p=mm['peak_'+tag]
                summary.append(dict(cost=c,case=s,stage=tag,hits=sum(p>=1),peak=max(p),day=dates[CUT+int(np.argmax(p))],pendingMinutes=sum(mm['pending_minutes'])))
        else:x,trace=fn(c,arm,s)
        if s=='normal':
            np.testing.assert_allclose(x['nav']/x['nav'][0],data(c,arm)['nav'][CUT:]/data(c,arm)['nav'][CUT],rtol=1.e-9)
        h.store(W1/f'{s}-{c}.npz',**x,**trace)
        for b in ['102','69J','85']:
            impact.append(dict(cost=c,case=s,ref=b,**a.stressrow(x,panel(c,b,s),s)))
        if s!='native':
            for tag,arr in sheet(x,1.3).items():
                if tag=='upper':continue
                summary.append(dict(cost=c,case=s,stage='day-'+tag,hits=sum(arr>=1),peak=max(arr),day=dates[CUT+int(np.argmax(arr))],pendingMinutes=''))
        print(c,s,flush=True)
    tab(W1/f'risk-{c}.csv',summary);tab(W1/f'execution-{c}.csv',impact)
    @lru_cache(8)
    def resize(c,k,scale):return run(c,k,scale=scale)[0]
    match=m.d.locally(counter.match,U=W1,get=data,resized=resize)
    tab(W1/f'equal-{c}.csv',[match(c,arm,b,'full')for b in ['102','69J','85']])
    for tag,intervals in parts().items():
        token=tuple(map(tuple,intervals))
        if token not in cache:
            seq=[cfg[arm]]*N
            for l,r in intervals:seq[l:r]=[cfg['102']]*(r-l)
            w=run(c,arm,route=seq)[0]
            np.testing.assert_allclose(w['nav'][:token[0][0]+1],data(c,arm)['nav'][:token[0][0]+1],rtol=1.e-10)
            file=f'{c}-switch-{tag}.npz';h.store(W1/file,**w);cache[token]=(file,w)
        name,w=cache[token]
        resp.append(dict(cost=c,case=tag,file=name,**compare(w,view(c,'102'),'full')))
    tab(W1/f'restore-{c}.csv',resp)
if __name__=='__main__':
    valid(A2);valid(T)
    assert variants()[arm].ceiling==.975
    seal(W1,'MS109b-check',[A2,T,dest('109')],dict(version=allnames()[arm],schedule=parts(),reason='预设邻档97.5%在全窗四指标改善，但贡献集中及后段回撤未过。看过结果后追加模拟压力、延迟、等名义、撤段，不改变原六场景时钟，不修改预设排名或验收标准。'),allnames())
    try:
        with ProcessPoolExecutor(2)as ex:list(ex.map(worker_check,COST))
        done(W1,posthoc=True)
    except Exception as exc:fail(W1,exc);raise
