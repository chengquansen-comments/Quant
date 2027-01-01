"""Follow up the only historical pressure-linked HYPE survivor. Baseline and gates stay fixed."""
from .z8_mub_base import *
from . import z8_mtq_train as oldq
from .z8_mub_audit_r1 import auditB
out=home/'08-179X'
k0='179X'
def job(task):
    c,sc=task
    trace0=one(table(walkB,'metrics'),key=k0,phase='actual',mode='risk',cost=c)
    alpha=float(trace0['scale'])
    if sc=='normal':raw=oldq.normal(c,k0)
    else:
        p=oldq.pathN(k0)if sc=='slow'else oldq.pressureN
        raw=(load(oldq.file(p,c,k0,sc)),load(p/(c+'-'+k0+'-'+sc+'-minutes.npz')))
    x0,_,m0=oldq.replayN(c,k0,oldq.spec(k0),oldq.officialM(c),alpha,sc)
    rows=[]
    for mode,(x,m)in [('raw',raw),('risk',(x0,m0))]:
        assert sum(m['minutes'])==2723100
        p=oldq.downside(x,m)[1]
        heavy=oldq.pair.sheet(dict(x,nav=x['nav'][cut:]),1.5)['fixed']
        if sc=='normal':
            saved=load(fp(walkB,c,k0,mode))
            for field in ('nav','cal','goal','core'):np.testing.assert_allclose(x[field],saved[field],atol=1.e-9,rtol=1.e-10)
        z.store(fp(out,c,k0,sc+'-'+mode),nav=x['nav'],cal=x['cal'],pressure=p,heavy=heavy,rows=x['rows'])
        for ph in ['actual','dual','post','late','native94']:
            l,h=phases[ph];sl=slice(l-cut,h-cut)
            base0=one(table(pressB,'scenarios'),phase=ph,cost=c,mode=mode,case=sc,key=B)
            own=a.metric(x,x,l,h)
            rows.append(dict(cost=c,mode=mode,case=sc,phase=ph,peak=max(p[sl]),heavy=max(heavy[sl]),alerts=sum(p[sl]>=warn),exceed=sum(p[sl]>upper),cm=own['calmar'],cmDelta=own['calmar']-float(base0['calmar']),dd=own['dd'],ddDelta=own['dd']-float(base0['dd']),relative=own['multiple']/float(base0['multiple'])-1.))
    print(c,sc,flush=True)
    return rows
def run():
    if sealed(out):return
    assert sealed(auditB)
    assert read(auditB/'results.json')['results']['hype']==['Z8.MS179X@0.1.0']
    assert verify(oldq.pressureN)
    freeze(out,[walkB,auditB,oldq.pressureN,oldq.pathN(k0),pressB],dict(key='Z8.MS179X@0.1.0',ref=refs[B],scope='压力池唯一四格通过者，事后独立反证。原倍率用核验原账，统一训练配平重新走相同八环境。原版本退出规则保留。与正式MS185EM同情景、同成本比较。历史入选后验证，不算新策略。'))
    try:
        with ProcessPoolExecutor(int(os.getenv('MUB_N','5')))as pool:rr=sum(pool.map(job,[(c,sc)for c in costs for sc in scenes]),[])
        csvout(out,'scenarios',rr)
        tab=defaultdict(list)
        for mode in modes:
            for c in costs:
                x=load(fp(walkB,c,k0,mode));b=normal(c,B,mode)
                for ph in ('actual','dual','post','late'):
                    l,h=phases[ph]
                    for n in (126,252):
                        if h-l<n:continue
                        for tail in (False,True):
                            v=rb.windows(dates[l:h+1],x['nav'][l:h+1],b['nav'][l:h+1],n,tail)
                            tab['windows'].append(dict(mode=mode,cost=c,phase=ph,width=n,tail=int(tail),wins=v['wins'],n=v['count']))
                    gain=np.diff(np.log(x['nav']/b['nav']))
                    events={dates[max(u,l)]:float(sum(gain[max(u,l):min(r,h)]))for u,r in breaks if max(u,l)<min(r,h)}
                    tab['events'].append(dict(mode=mode,cost=c,phase=ph,**rb.concentration(events)))
                for test in ('pressure','heavy'):
                    data=np.stack([load(fp(out,c,k0,sc+'-'+mode))[test]for sc in scenes])
                    s,t=np.unravel_index(data.argmax(),data.shape)
                    tab['union'].append(dict(mode=mode,cost=c,test=test,peak=data.max(),day=dates[cut+t],case=scenes[s],alerts=sum(data.max(0)>=warn),over=sum(data.max(0)>upper)))
        for name,rows in tab.items():csvout(out,name,rows)
        end(out,extra=k0)
    except Exception:fail(out);raise
if __name__=='__main__':run()