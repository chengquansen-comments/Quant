"""MS90 supplemental evidence. The six primary tests and selection remain frozen."""
from .z8_msx_minute import *
from . import z8_msx_run as run0x,z8_msx_carry as fix,z8_msx_controls as test
V=H/'07-carry'
versions={k:Test(policy='together',ceiling=v)for k,v in [('90',.90),('90a',.85),('90b',.95)]}
registry=names|{k:'Z8.MS'+k+'@0.1.0'for k in versions}
@lru_cache(None)
def drivers():
    return m.d.locally(run0x.endpoints.__wrapped__,approve=fix.approve,trials=trials|versions)()
runLate=m.d.locally(run0x.late,endpoints=drivers)
runFull=m.d.locally(run0x.full,endpoints=drivers,late=runLate)
@lru_cache(10)
def nav(c,k):
    if k in versions:return eng.load(V/f'{c}-{k}.npz')
    return get(c,k)
def workerA(c):
    for k in versions:
        x,y,b=runFull(c,k)
        h.store(V/f'{c}-{k}.npz',**x)
        if k=='90':h.store(V/f'normal-{c}.npz',**y,**b)
    for s in ('normal','half','half3','stuck','single','exOil','native'):
        capture=[];originalfn=quote.flowdetail
        def tap(y):
            out=originalfn(y)
            capture.append(intra.capture(y))
            return out
        if s in ('normal','half','half3','stuck'):
            with patch.object(quote,'flowdetail',tap):x,b=runLate(c,'90',s)
            if s=='normal':
                frozen=eng.load(V/f'normal-{c}.npz')
                for n,v in x.items():np.testing.assert_array_equal(v,frozen[n])
            assert len(capture)==1
            v=intra.finish(c,x,capture[0])
            np.testing.assert_allclose(guard.pressures(x['core'],x['decision'][:,22],1.3,.45,.15),v['end_stress'],atol=1.e-8)
            h.store(V/f'intra-{c}-{s}.npz',**v)
        else:x,b=runLate(c,'90',s)
        if s!='normal':h.store(V/f'{s}-{c}.npz',**x,**b)
        print(c,s,flush=True)
def workerB(c):
    matched=m.d.locally(counter.match,U=V,get=nav,resized=lambda c,k,f:runFull(c,'81'if k=='69L'else k,scale=f)[0])
    tab(V/f'equal-{c}.csv',[matched(c,'90','69L',ph)for ph in ('full','post')])
    masks=m.d.locally(test.masks,get=nav)('90')
    out=[];cache={}
    for label,parts in masks.items():
        token=tuple(map(tuple,parts))
        if token not in cache:
            route=[versions['90']]*N
            for i,j0 in parts:route[i:j0]=[trials['81']]*(j0-i)
            x=runFull(c,'90',route=route)[0]
            np.testing.assert_allclose(x['nav'][:parts[0][0]+1],nav(c,'90')['nav'][:parts[0][0]+1],rtol=1.e-10)
            name=f'omit-{c}-{label}.npz'
            h.store(V/name,**x);cache[token]=name,x
        name,x=cache[token]
        out.append(dict(key='90',cost=c,case=label,file=name,**compare(x,get(c,'69L'),'full')))
    tab(V/f'restore-{c}.csv',out)
def runV():
    valid(M);valid(A)
    lock(V,'MS90-obligation',[P,M,U,A],dict(rules={k:asdict(t)for k,t in versions.items()},posthoc='观察到MS85半量分钟旧义务缺口后追加，原筛选不动，不能作为独立验证。原V7权限缩减时，将当日可知的净结转义务与实际目标取严，再对双核新增同批按比例求解，原门槛不变。重跑主压、早段、延迟、阻塞、两类半量、去布油、原生、同名义和撤段，85与95邻档。分钟再查同一批区间。',intraday=digest(Path(intra.__file__))),registry)
    with ProcessPoolExecutor(2)as pool:
        list(pool.map(workerA,COST))
        list(pool.map(workerB,COST))
    done(V,posthoc=True)
if __name__=='__main__':
    try:runV()
    except Exception as e:fail(V,e);raise
