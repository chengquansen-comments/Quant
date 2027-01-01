"""Post-hoc: isolate the protection cost in the three observed extremes of the 100-trial search."""
from .z8_jms117_run import *
from .z8_jms117_verify import checks
F0=root/'03b-explain'
picks=['R008','R060','R081']
def task(job):
    c,k=job;w=bank(c)[k];y=load(pf(P,c,k));b=host(c)
    if k=='R008':cases=['plain','shield','normal','single']
    else:cases=['plain','normal','single']
    out=[]
    for label in cases:
        tag=k+'-'+label
        scene='single' if label=='single'else 'normal'
        signal=bank(c)[B]if label=='shield'else w
        x,mm=replay(c,signal,1.,scene,True,label!='plain')
        if label=='normal':
            for n in y:np.testing.assert_allclose(x[n],y[n],rtol=1e-11,atol=1e-10,err_msg=n)
        z.store(pf(F0,c,tag),**part(x));z.store(pf(F0,c,tag+'-min'),**mm)
        if scene=='normal':ref=b
        else:ref=attach(c,available(c,scene)[0],bank(c)[B],True,False)
        a0,_,_=checks.stress(x,mm)
        for ph in ['full','design','late','post']:
            l,r=clock[ph];stats=a.metric(x,ref,l,r)
            out.append(dict(cost=c,key=k,arm=label,phase=ph,cm=stats['calmar'],cagr=stats['cagr'],dd=stats['dd'],relative=stats['relative'],turn=stats['turn'],peak=a0['peak'],hits=a0['hits'],actualHits=sum(mm['peak_equity']>=1.),unfilled=sum(mm['peak_pending']>=1.),buyFirst=sum(mm['peak_buy_first']>=1.)))
        print(c,k,label,flush=True)
    return out
def run():
    if (F0/'results.json').exists():return check(F0)
    check(P)
    writestage(F0,'guards',[P,I,M],dict(why='见100轮后追加，R008原倍率低Calmar最高，R060原始两成本较弱一侧回撤降幅最高，R081原始较小年化增量最高。检查不加保护及仅加保护的终值和分钟压力，另查正常和延迟。未加入原开发期候选或选择。',keys=picks),__file__)
    with ProcessPoolExecutor(int(os.getenv('JMS117_WORKERS','2')))as pool:
        results=sum(pool.map(task,[(c,k) for k in picks for c in costs]),[])
    csvout(F0,'diagnostics',results);done(F0,posthoc=True)
if __name__=='__main__':
    try:run()
    except Exception:fail(F0);raise