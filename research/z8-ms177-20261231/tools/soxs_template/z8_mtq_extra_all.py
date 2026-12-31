"""Execution cross-check. Diagnostic only, all models without using them for another search."""
from .z8_mtq_risk import *
extra=home/'04c-diagnostics'
def task(c,keys):
    u=officialM(c);rows=[]
    for k in keys:
        amp=float(fit(c,k)['scale'])
        for mode in ['single','half3']:
            x,t,mm=replayN(c,k,spec(k),u,amp,mode)
            persist(extra,c,k,mode,x,t,mm)
            assert sum(mm['minutes'])==2723100
            p=oldcase(c,mode,'risk')[0]
            b=basic(c,B,mode)[0]
            if float(fit(c,k)['base'])!=1.075:
                b=replayN(c,B,spec(B),u,float(fit(c,k)['base']),mode,False)[0]
                storepath(extra,c+'-'+k+'-ref-'+mode,b)
            _,v=downside(x,mm)
            heavy=pair.sheet(dict(x,nav=x['nav'][cut:]),1.5)['fixed']
            for ph in ['full','pre','post','late']:
                l,r=segments[ph];q=slice(max(0,l-cut),r-cut)
                data=metric(x,b,l,r);m=metric(p,p,l,r)
                rows.append(dict(cost=c,key=k,case=mode,phase=ph,vsParent=data['multiple']/m['multiple']-1,parentCM=m['calmar'],refCM=metric(b,b,l,r)['calmar'],pressure=max(v[q]),hits=sum(v[q]>=1.),heavy=sum(heavy[q]>=1.),**data))
    return rows
def run():
    if check(extra):return
    assert all(check(d)for d in rounds)
    keys=[q for q in trials if q!=subject()]
    freeze(extra,'179-additional',[*rounds,refdir],dict(selected=subject(),controls=keys,desc='补充比较其余所有候选的等风险延迟一期、第三仓半量，无重新入选。正式对照使用各组相同训练校准。'))
    try:
        with ProcessPoolExecutor(2)as pool:
            for c,v in zip(costs,pool.map(task,costs,[keys,keys])):save(extra,'extra-'+c,v)
        end(extra,'保留扩展诊断，任何事后排名无效。',selected=subject())
    except Exception as err:failed(extra,err);raise
if __name__=='__main__':run()
