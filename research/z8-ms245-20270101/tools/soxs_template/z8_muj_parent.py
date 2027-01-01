"""Evaluate event dependence of the incremental control using a continuous MS234A counterfactual."""
from .z8_muj_fit import *
parentC=home/'14-withdraw'
def plan0(ref):
    cfg={};jobs=[]
    for k in variants:
        unique={};tests0={}
        for c in costs:
            v=np.diff(np.log(raw(c,k)['nav']/raw(c,ref)['nav']))
            ev=sorted([(l,r)for l,r in breaks if l>=cut and sum(v[l:r])>1.e-10],key=lambda span:-sum(v[slice(*span)]))
            for n in [1,3]:
                if len(ev)<n:continue
                spans=tuple(sorted(ev[:n]))
                tag=c+str(n);source=ref+'-'+k+'-'+tag
                if spans not in unique:
                    unique[spans]=source
                    for cc in costs:jobs.append((cc,k,source,spans,ref))
                tests0[tag]=dict(spans=spans,source=unique[spans],version='Z8.MS248-parent-'+source+'@0.1.0')
        cfg[k]=tests0
    return cfg,jobs
def worker(job):
    c,k,tag,spans,ref=job
    seq=[k]*(N+1)
    for l,r in spans:seq[l:r]=[ref]*(r-l)
    seq[-1]=seq[-2]
    x,_=sim(c,k,minute=False,route=seq)
    head=spans[0][0]
    np.testing.assert_allclose(x['nav'][:head+1],raw(c,k)['nav'][:head+1],atol=1.e-8,rtol=1.e-10)
    for l,r in spans:
        if ref==G:np.testing.assert_array_equal(x['stockTest'][l-cut:r-cut,:,23],0.)
        else:np.testing.assert_allclose(x['stockTest'][l-cut:r-cut,:,24],x['safety'][l-cut:r-cut,:,1],atol=1.e-9)
    z.store(fp(parentC,c,tag),**{f:x[f]for f in ('nav','cal','rows','turn','stockTest')})
    print(c,tag,flush=True)
def run():
    if sealed(parentC):return
    assert all(sealed(q)for q in stages)
    cfg1,jobs1=plan0(G);cfg2,jobs2=plan0(T)
    cfg={G:cfg1,T:cfg2};jobs=jobs1+jobs2
    freeze(parentC,[*stages,planC],dict(cases=cfg,scope='按主压各选相对MS234A及MS242F最有利的前一和前三个正段。切回母版原始逻辑，真实账本不断档。不足三段不做。相同区间只跑一次，不增选型。'))
    try:
        with ProcessPoolExecutor(int(os.getenv('MUJ_N','3')))as pool:list(pool.map(worker,jobs))
        rows=[]
        for ref in [G,T]:
          for k,tags in cfg[ref].items():
            for tag,r0 in tags.items():
                for c in costs:
                    x=load(fp(parentC,c,r0['source']))
                    for ph in ('actual','dual','post','late'):
                        l,r=phases[ph]
                        rows.append(dict(key=k,cost=c,phase=ph,case=tag,ref=ref,source=r0['source'],**a.metric(x,raw(c,ref),l,r)))
        csvout(parentC,'checks',rows);end(parentC,paths=len(jobs))
    except Exception:fail(parentC);raise
if __name__=='__main__':run()