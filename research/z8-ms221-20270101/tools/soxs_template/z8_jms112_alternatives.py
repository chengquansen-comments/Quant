"""Diagnostic only. No new policies, and no substitution for the development winners."""
from .z8_jms112_metrics_r1 import *
O=root/'05c-retention'
def test(job):
    c,k=job
    y=replay(c,intent(c,k),minute=True)
    x,m=y;ref=retrieve(c,k)[0]
    for tag in ref:np.testing.assert_allclose(ref[tag],x[tag],rtol=1e-11,atol=1e-10)
    out=[]
    for sc in ['normal','single']:
        if sc=='single':x,m=replay(c,intent(c,k),sc=sc,minute=True)
        b,bm=compare(c,sc)
        v,_,_=checks.stress(x,m);u,_,_=checks.stress(b,bm)
        z.store(pf(O,c,k+'-'+sc),**part(x));z.store(pf(O,c,k+'-'+sc+'-minute'),**m)
        stats=a.metric(x,b,0,N)
        out.append(dict(cost=c,key=k,scene=sc,calmar=stats['calmar'],delta=stats['excessCM'],relative=stats['relative'],cagr=stats['cagr'],dd=stats['dd'],refPeak=u['peak'],refHits=u['hits'],**v))
        print(c,k,sc,v['hits'],flush=True)
    return out
def run():
    if (O/'results.json').exists():return check(O)
    check(M0)
    data0=table(M0,'ranking')
    choice=[r for r in data0 if min(float(r[q])for q in ['risk_fullCM','risk_fullpoints','risk_fullsaved','raw_fullCM','raw_fullpoints','raw_fullsaved'])>=-1.e-10]
    best=max(choice,key=lambda r:float(r['risk_full']))['key']
    dd=max(data0,key=lambda r:float(r['raw_fullsaved']))['key']
    raw=max((r for r in data0 if r['key'].startswith('Q')),key=lambda r:float(r['raw_full']))['key']
    keys=list(dict.fromkeys([best,dd,raw]))
    writestage(O,'post',[M0,P],dict(keys=keys,best=best,draw=dd,raw=raw,why='完成全窗后，独立复核原倍率与配平下收益回撤都改善者中的最高低Calmar、原始回撤改善最大者及原始最高低Calmar。原倍率正常和延迟的分钟压力归因，不重选、不取代开发期排名。'),__file__)
    with ProcessPoolExecutor(2)as pool:
        res=sum(pool.map(test,[(c,k) for k in keys for c in costs]),[])
    csvout(O,'delayed',res);done(O,keys=keys)
if __name__=='__main__':
    try:run()
    except Exception:fail(O);raise
