"""Post-selection mechanism attribution. No new settings, no new decisions or ranking."""
from .z8_muh_fit import *
attribution=home/'15-scale'
def replayMatched(task):
    c,k=task
    s=scale(c,G,'risk');g=book(c,G,'risk');u=book(c,k,'risk')
    x,_=sim(c,k,scale=s,minute=False)
    np.testing.assert_allclose(x['nav'][:1],g['nav'][:1],atol=1.e-10)
    np.testing.assert_allclose(x['nav'],x['cal'][days],atol=1.e-8,rtol=1.e-10)
    np.testing.assert_allclose(x['nativeBTC'],g['nativeBTC'],rtol=1.e-10,atol=1.e-12)
    np.testing.assert_allclose(x['rows'][:,:3].sum(1),np.diff(x['nav'])/x['nav'][:-1],atol=1.e-10)
    z.store(fp(attribution,c,k),**{f:x[f]for f in ('nav','cal','rows','goal','turn','restriction')})
    rows=[]
    for ph in ['actual','dual','post','late','native94']:
        l,r=phases[ph]
        v=a.metric(x,g,l,r);delta=a.metric(u,x,l,r);all0=a.metric(u,g,l,r)
        assert abs((1.+v['relative'])*(1.+delta['relative'])-1.-all0['relative'])<1.e-10
        rows.append(dict(key=k,cost=c,phase=ph,fixed=s,own=scale(c,k,'risk'),gap=vol(x,cut)/targetVol(c)-1.,control=v['relative'],rescale=delta['relative'],net=all0['relative'],controlCM=v['excessCM'],rescaleCM=delta['excessCM'],netCM=all0['excessCM']))
    return rows
def run():
    if sealed(attribution):return
    assert sealed(metricsC)
    freeze(attribution,[metricsC,fitC],dict(versions={k:'Z8.MS240-'+k+'-same234@0.1.0'for k in variants},scope='观察到部分方案在原倍率下落后、配平后领先。把五个现有策略的加密倍率都固定为母版开发期已锁定的倍率，完整重走三仓。仅分解相同倍率的机制效应与各自配平尺度差异，不能用于补选或替代等风险验收。'))
    try:
        with ProcessPoolExecutor(int(os.getenv('MUH_N','3')))as pool:rows=sum(pool.map(replayMatched,[(c,k)for k in variants for c in costs]),[])
        csvout(attribution,'decomposition',rows);end(attribution,diagnostic=True)
    except Exception:fail(attribution);raise
if __name__=='__main__':run()