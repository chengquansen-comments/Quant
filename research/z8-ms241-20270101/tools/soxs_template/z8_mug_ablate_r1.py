"""Diagnostic-only controls after the raw screen. No change to main trial set or promotion."""
from .z8_mug_fit import *
probe=home/'14b-ablation'
roles={'P100':'233P','C100':'235C','uncentered':'234A'}
def jobs0():
    off={}
    for c in costs:
        rel=np.diff(np.log(raw(c,'234A')['nav']/raw(c,G)['nav']))
        a0=sorted([(l,r)for l,r in breaks if l>=cut and sum(rel[l:r])>0],key=lambda v:-sum(rel[slice(*v)]))
        assert len(a0)>=3
        for n in (1,3):off[c+str(n)]=a0[:n]
    return off
def worker(item):
    tag,c,blocked=item
    k=roles.get(tag,'234A')
    old=joint.modify
    env=dict(vars(joint))
    text0=inspect.getsource(old)
    assert text0.count('tested[-3:]*=1.25')==1
    exec(compile(text0.replace('tested[-3:]*=1.25','tested[-3:]*=1.00'),'<MS236 reserve ablation>','exec'),env)
    n=[]
    def here(i,*args):
        n.append(i)
        if tag in ('P100','C100'):return env['modify'](*args)
        v=list(args)
        if tag=='uncentered':v[4]=0.
        if any(l<=i<r for l,r in blocked):v[-1]=0.
        return old(*v)
    # The nested replay may recompute a prefix; use actual common-day index on every pass.
    fn=inspect.getsource(sim);marker='joint.modify(key,common.copy(),'
    assert fn.count(marker)==1
    env0=dict(sim.__globals__,diag_hook=here)
    exec(compile(fn.replace(marker,'diag_hook(cut+i,key,common.copy(),'),'<MS236 indexed ablation>','exec'),env0)
    x,_=env0['sim'](c,k,minute=False)
    assert set(n)==set(range(cut,N)),(len(n),n[:5],n[-5:])
    if tag=='uncentered':assert np.all(x['overlay'][:,3]==0.)
    if blocked:
        for l,r in blocked:np.testing.assert_array_equal(x['overlay'][l-cut:r-cut,11],1.)
    if blocked:
        ix=min(l for l,r in blocked)
        np.testing.assert_allclose(x['nav'][:ix+1],raw(c,k)['nav'][:ix+1],atol=1.e-9,rtol=1.e-10)
    z.store(fp(probe,c,tag),index=np.array(n),**{s:x[s] for s in ('nav','cal','rows','goal','overlay')})
    print(tag,c,flush=True)
def run():
    if sealed(probe):return
    assert sealed(metricsC)
    off=jobs0()
    ids0={tag:'Z8.MS236-diag-'+tag+'@0.1.0'for tag in [*roles,*off]}
    freeze(probe,[metricsC,fitC],dict(interrupted=digest(home/'14-ablation/failed_run.json'),fix='归因执行器可能重复计算前缀。改用账本真实决策序号，保存调用轨迹，核对全窗覆盖及撤回区间倍率。主实验一直使用决策序号，未重选。',registration=ids0,roles=roles,off=off,scope='事后归因，原倍率完整账本。P100与C100只将行业估算由1.25换为1，压力折扣不变；uncentered将过去均票设零，保留当期票和步幅。按两个成本分别撤去234A相对231J最佳及前三个事件，关闭新总额偏移而保留原231J；按日真实反馈。三条额外对照进入扩展PBO，事件撤回只诊断。禁止借此重选。'.replace('；','。')))
    try:
        work=[];alias={};seen={}
        for tag in ids0:
            blocked=sorted(off.get(tag,[]))
            sig=tag if not blocked else str(blocked)
            if sig not in seen:
                seen[sig]=tag
                for c in costs:work.append((tag,c,blocked))
            alias[tag]=seen[sig]
        with ProcessPoolExecutor(int(os.getenv('MUG_N','2')))as pool:list(pool.map(worker,work))
        rr=[]
        for tag in ids0:
            for c in costs:
                x=load(fp(probe,c,alias[tag]))
                for ref in [G,B,roles.get(tag,'234A')]:
                    y=raw(c,ref)
                    for ph in ('actual','post','dual','late','native94'):
                        l,r=phases[ph];v=(x['rows'][l:r,:3]-y['rows'][l:r,:3]).sum(0)*S
                        rr.append(dict(key=tag,ref=ref,phase=ph,cost=c,source=alias[tag],cr=v[0],industry=v[1],park=v[2],**a.metric(x,y,l,r)))
        csvout(probe,'effect',rr);end(probe,diagnostic=True,versions=ids0,paths=len(work))
    except Exception:fail(probe);raise
if __name__=='__main__':run()