"""Post-selection checks for the return and downside-ratio leaders, not extra selection."""
from .z8_mta_proof import *
FF=Y/'19-front'
front=['108','114']
def tests(c):
    cfg=settings()
    run,fn=entry(cfg)
    @lru_cache(16)
    def resize(c,k,scale):return run(c,k,scale=scale)[0]
    match=m.d.locally(counter.match,U=FF,get=view,resized=resize)
    eq=[];execution=[];omissions=[]
    for k in front:
        eq.append(match(c,k,'102','full'))
        for s in ['single','stuck','native']:
            x,t=fn(c,k,s)
            h.store(FF/f'{s}-{c}-{k}.npz',**x,**t)
            for r in ['102','69J','85']:
                execution.append(dict(key=k,ref=r,case=s,cost=c,**a.stressrow(x,panel(c,r,s),s)))
        for case,parts in eventmasks(k).items():
            if not case.startswith(c):continue
            seq=[cfg[k]]*N
            for i,t in parts:seq[i:t]=[cfg['102']]*(t-i)
            w=run(c,k,route=seq)[0]
            np.testing.assert_allclose(w['nav'][:parts[0][0]+1],view(c,k)['nav'][:parts[0][0]+1],rtol=1.e-10)
            file=f'omitted-{k}-{case}.npz';h.store(FF/file,**w)
            omissions.append(dict(key=k,ref='102',case=case[len(c):],cost=c,file=file,**compare(w,view(c,'102'),'full')))
        print(c,k,'supplement checked',flush=True)
    for name,rows in [('restore',omissions),('execution',execution),('equal',eq)]:tab(FF/f'{name}-{c}.csv',rows)
if __name__=='__main__':
    for k in front:valid(dest(k))
    seal(FF,'MS108-114-front',[PLAN,*[dest(k)for k in front]],dict(masks={k:eventmasks(k) for k in front},method='根据既有筛选结果追加索提诺最高与年化最高两版，仅作反证。按各成本恢复对102最佳段和前三段、延迟一决策、阻塞、94期原生、等名义，原排名和全部门槛不变。'))
    try:
        with ProcessPoolExecutor(2)as ex:list(ex.map(tests,COST))
        done(FF,posthoc=True)
    except Exception as exc:fail(FF,exc);raise
