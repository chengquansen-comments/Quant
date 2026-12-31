"""No-selection mechanism check. Restore original gear only within the known drawdown."""
from .z8_mtk_proof_r1 import *
probeDir=home/'08-attribution'
dates0=['2026-05-12','2026-05-15']
def probe(c):
    k=lead();rule=keyrule(k)
    assert k=='157E' and rule.attack=='two'
    x=series(c,k);records=[]
    scale,benchside=scales(c,k)
    assert scale==benchside==1.075
    def describe(x,flag,label):
        b=full(c,'129E')
        for ph in ('full','post','late'):
            l,r=segments[ph];q=metric(x,b,l,r)
            records.append(dict(cost=c,key=flag,revert=label,phase=ph,**q))
    describe(x,k,'none')
    for tag,items in [('157D1',dates0[:1]),('157D2',dates0[1:]),('157D12',dates0)]:
        seq=[rule]*1300
        for day in items:seq[dates.index(day)-cut]=replace(rule,attack='keep')
        u=innerpass(probeDir,c,tag,seq)
        source0=sleeve(locator[k],c,k)
        for name in ['executed','short']:
            assert table(probeDir,c+'-'+tag+'-'+name)==table(locator[k],c+'-'+k+'-'+name)
        changed=np.flatnonzero(abs(u['gear'][:,0]-source0['gear'][:,0])>1.e-12)
        assert [dates[cut+i]for i in changed]==items
        v=execute_book(c,k,rule,u)[0]
        i=dates.index(items[0])
        np.testing.assert_allclose(v['nav'][:i+1],x['nav'][:i+1],rtol=1.e-10)
        storepath(probeDir,c+'-'+tag,v)
        describe(v,tag,','.join(items))
    save(probeDir,'probe-'+c,records)
def run():
    if check(probeDir):return
    assert check(proofDir) and check(pressureDir)
    freeze(probeDir,'157-probe',[plan,*dirs,proofDir,pressureDir],dict(controls={k:diag(k)for k in ('157D1','157D2','157D12')},days=dates0,posthoc='复核后487期母版最大回撤中两次首次增强。在对应收盘单独或一起恢复1.4，其他模块及后续状态连续重演。不是候选，不回选，不构造日期交易规则。'))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(probe,costs))
        end(probeDir,'已见事件反事实，只解释来源，不改变排名。',selected=lead())
    except Exception as e:failed(probeDir,e);raise
if __name__=='__main__':run()
