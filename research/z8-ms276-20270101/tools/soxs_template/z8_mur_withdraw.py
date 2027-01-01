"""Revoke only the new mechanism in selected historical intervals. Continue actual positions and all obligations."""
from .z8_mur_fit import *
out=home/'14-mother'
def plan():
    tasks=[];catalog=[]
    for k in variants:
        seen={}
        for c in costs:
            d=np.diff(np.log(raw(c,k)['nav']/raw(c,G)['nav']))
            pos=sorted([(l,h)for l,h in breaks if l>=cut and sum(d[l:h])>1.e-10],key=lambda v:-sum(d[slice(*v)]))
            for n in (1,3):
                if len(pos)<n:continue
                off=tuple(sorted(pos[:n]));case=c+str(n)
                if off not in seen:
                    seen[off]=k+'-'+case
                    for cost in costs:tasks.append((k,cost,seen[off],off))
                catalog.append(dict(key=k,case=case,source=seen[off],off=off,id='Z8.MS279-off-'+seen[off]+'@0.1.0'))
    return tasks,catalog
def worker(job):
    k,c,suffix,off=job
    seq=[k]*(N+1)
    for l,h in off:seq[l:h]=[G]*(h-l)
    seq[-1]=seq[-2]
    x,_=sim(c,k,minute=False,route=seq)
    first=min(l for l,h in off)
    np.testing.assert_allclose(x['nav'][:first+1],raw(c,k)['nav'][:first+1],atol=1.e-9,rtol=1.e-10)
    for l,h in off:
        assert not np.any(x['intervention'][l-cut:h-cut][:,[3,4,8]])
    z.store(fp(out,c,suffix),**{k:x[k]for k in ('nav','cal','rows','goal','turn')})
    print('off',suffix,c,flush=True)
def run():
    if sealed(out):return
    assert sealed(fitC)
    tasks,catalog=plan()
    freeze(out,[fitC,planC],dict(cases=catalog,scope='按主压原倍率分别选出对275E贡献最强的1段和3段，切回修订的原母版规则，重演连续账本。相同区间只重放一次。正段不足不视为通过。'))
    try:
        list(serial(worker,tasks));rows=[]
        for r in catalog:
            for c in costs:
                x=load(fp(out,c,r['source']));y=raw(c,G)
                for ph in ('actual','dual','post','late'):
                    l,h=phases[ph]
                    rows.append(dict(key=r['key'],ref=G,case=r['case'],cost=c,phase=ph,source=r['source'],**a.metric(x,y,l,h)))
        csvout(out,'checks',rows);end(out,paths=len(tasks),unique=len(tasks)//2)
    except Exception:fail(out);raise
if __name__=='__main__':run()
