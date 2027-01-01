"""Re-use the exact archived search families and audit reference numbers before joining."""
from .z8_jms108_design import *
from . import z8_jms108_test as tests
L=home/'01b-history-r1'
def oldms():
    code=inspect.getsource(a.scores)
    body=code.split("        for ph in ['full','pre','post','late']:")[0]
    assert body!=code and "scope,x,labels,num" in body
    # Stop the old reader before its report-writing part and copy only paired daily returns.
    ctx=dict(vars(a));exec(compile(body+"        if scope=='union':return labels,x\n",'<MS187 read only>', 'exec'),ctx)
    return ctx['scores']({})
def unique(x):
    keep={}
    for j in range(x['main'].shape[1]):
        h=tuple(np.rint(x[c][:,j]*1e10).astype('i8').tobytes()for c in costs)
        keep.setdefault(h,j)
    return list(keep.values())
def run():
    if (L/'results.json').exists():return check(L)
    check(I)
    freeze(L,'history-r1',[I,a.auditN,JA,M],dict(failed=digest(home/'01b-history/failed_run.json'),repair='原MS累计次数748，逐列清单729，校验原列名和去重后698列及PBO，DSR沿用较大的尝试数。',basis='继承MS185EM所在完整可复核历史和JMS103所在119条历史，另保留2条未完成尝试的计数。主压逐期收益四舍五入1e-10联合去重。复核八块旧值。'),__file__)
    keys,kmat=oldms()
    assert keys==[r['key']for r in table(a.auditN,'family') if r['scope']=='union'and r['phase']=='full'] and all(kmat[c].shape==(N,len(keys))for c in costs)
    for c in costs:
        ms=tests.host(c)
        np.testing.assert_allclose(kmat[c][:,keys.index(B)],np.diff(ms['nav'])/ms['nav'][:-1],atol=1e-10)
        pair=tests.baseline(c);tests.invariant(pair[0]);tests.trade(pair[0]);tests.stress(*pair)
        tests.validate(c)
    ix=unique(kmat)
    p=a.rb.audit.pbo({c:kmat[c][:,ix]for c in costs},8,[keys[i]for i in ix])
    expected=next(r for r in table(a.auditN,'pbo')if r['scope']=='union'and r['phase']=='full'and r['blocks']=='8')
    assert abs(p['pbo']-float(expected['pbo']))<1.e-12 and len(ix)==int(expected['unique'])
    old=load(JA/'combined.npz')
    assert len(old['keys'])==119 and old['main'].shape==(N,119)
    for c in costs:
        j0=old[c][:,list(old['keys']).index(controls[J])]
        arr=np.array([float(r[J])for r in table(JA,'returns')if r['cost']==c])
        np.testing.assert_allclose(j0,arr,atol=1.e-11,rtol=0)
    joined={c:np.column_stack([kmat[c],old[c]])for c in costs}
    names=['MS/'+str(q)for q in keys]+['JMS/'+str(q)for q in old['keys']]
    z.store(L/'families.npz',keys=np.array(names),**joined)
    done(L,ms=len(keys),jms=len(old['keys']),msUnique=len(ix),unionUnique=len(unique(joined)),msPBO=float(p['pbo']))
if __name__=='__main__':
    try:run()
    except Exception:fail(L);raise
