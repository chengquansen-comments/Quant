"""Post-selection explanations. Freeze criteria before releasing the held segment."""
from .z8_jms117_metrics import *
O=root/'06c-diagnostic'
HEAD=root/'01b-analysis-plan'
def policy():
    if (HEAD/'results.json').exists():return check(HEAD)
    check(I)
    seal(HEAD,'post-hoc',[I,D],dict(method='独立于入选。仅对事后全窗等风险最高、全窗原倍率双档收益和回撤不退中的最低Calmar最高项（若无则取双档最小年化增量最高）做原倍率正常、延后压力补核。相同入选项直接复用。不回填训练排名。另核实原型、赢家和简化版 V7 基础与最终目标间的差。对已实现路径事后每段挑一条最高净收益作空间诊断，原制度、资金库存并不可以跨路径随时切换。'),__file__)
    done(HEAD,selection=False)
def one(job):
    k,c=job;res=[]
    for sc in ['normal','single']:
        b,mb=compare(c,sc)
        if k in reps():
            y=load(pf(T,c,k+'-'+sc));mm=load(pf(T,c,k+'-'+sc+'-minute'))
        else:
            f=pf(O,c,k+'-'+sc);fn=pf(O,c,k+'-'+sc+'-minute')
            if f.exists() and fn.exists():y=load(f);mm=load(fn)
            else:
                y,mm=replay(c,intent(c,k),1.,sc,True)
                z.store(f,**part(y));z.store(fn,**mm)
        if sc=='normal':
            ref=retrieve(c,k)[0]
            for name in ['nav','cal','turn','goal','rows','rights','book','order']:
                np.testing.assert_allclose(ref[name],y[name],atol=1.e-10,rtol=1.e-11)
        info,u,v=checks.stress(y,mm);rb0,v0,q0=checks.stress(b,mb);st=a.metric(y,b,0,N)
        res.append(dict(cost=c,key=k,case=sc,returnDiff=st['relative'],calmar=st['calmar'],CMdiff=st['excessCM'],refHits=rb0['hits'],refPeak=rb0['peak'],**info))
    return res
def run():
    if (O/'results.json').exists():return check(O)
    check(M0);check(HEAD)
    rows0=table(M0,'ranking');best=max(rows0,key=lambda r:float(r['risk_full']))['key']
    others=[r for r in rows0 if min(float(r['raw_fullpoints']),float(r['raw_fullsaved']))>=-1.e-10]
    second=max(others,key=lambda r:float(r['raw_full']))['key']if others else max(rows0,key=lambda r:float(r['raw_fullpoints']))['key']
    keys=list(dict.fromkeys([best,second]))
    add=[k for k in keys if k not in reps()]
    writestage(O,'postmortem',[HEAD,M0,E],dict(best=best,second=second,additional=add,why='补核不用于重选。事后收益空间不作为证据。'),__file__)
    q=load(M0/'returns.npz')
    ix=[list(q['keys']).index(k)for k in [B,*fixed]]
    ranges=[]
    for c in costs:
        r=np.log1p(q[c][:,ix])
        for step in (1,5,21,63,126,252):
            total=np.add.reduceat(r,np.arange(0,N,step),axis=0).max(1).sum()
            ranges.append(dict(cost=c,length=step,wealth=np.exp(total),cagr=np.expm1(total*365.25/days[-1])))
    csvout(O,'space',ranges)
    jobs=[(k,c)for k in keys for c in costs]
    with ProcessPoolExecutor(2)as pool:
        out=sum(pool.map(one,jobs),[])
    csvout(O,'checks',out);done(O,keys=keys)
if __name__=='__main__':
    try:
        policy()
        if 'plan'not in sys.argv:run()
    except Exception:fail(O if (O/'protocol.json').exists()else HEAD);raise
