"""Post hoc: remove the dominant episodes for resuming additions. No change to candidate selection."""
from .z8_muj_fit import *
from .z8_muj_buys import buysC
extraC=home/'21-resume'
def experiment(item):
    c,key,spans=item
    route=['247J']*(N+1)
    for l,r in spans:route[cut+l:cut+r]=['246S']*(r-l)
    x,_=sim(c,'247J',route=route,minute=False)
    idx=cut+spans[0][0]
    np.testing.assert_allclose(x['nav'][:idx+1],raw(c,'247J')['nav'][:idx+1],atol=1.e-8,rtol=1.e-10)
    for l,r in spans:assert not np.any(x['permits'][l:r,:,10])
    z.store(fp(extraC,c,key),**{f:x[f] for f in ('nav','cal','turn','rows','permits')})
    print(c,key,flush=True)
def run():
    if sealed(extraC):return
    assert sealed(buysC) and sealed(metricsC)
    rows=table(buysC,'fills')
    all1=pick(rows,key='247J',horizon=5)
    times=sorted(set(int(r['idx'])for r in all1));groups0=[]
    for i in times:
        if groups0 and i-groups0[-1][-1]<=21:groups0[-1].append(i)
        else:groups0.append([i])
    names={};jobs=[];cfg={};episodes=[]
    for c in costs:
        vals=[]
        for g in groups0:
            value=sum(float(r['afterFee'])for r in all1 if r['cost']==c and int(r['idx'])in g)
            first,last=g[0],min(g[-1]+1,N-cut)
            episodes.append(dict(cost=c,first=dates[cut+first],end=dates[cut+last],net=value,decisions=len(g)))
            if value>0:vals.append((value,first,last))
        vals.sort(reverse=True)
        for n in [1,3]:
            if len(vals)<n:continue
            spans=tuple(sorted((l,r)for _,l,r in vals[:n]))
            tag=c+str(n)
            if spans not in names:
                names[spans]=tag
                for cc in costs:jobs.append((cc,tag,spans))
            cfg[tag]=dict(spans=spans,source=names[spans],version='Z8.MS248-resume-'+tag+'@0.1.0')
    freeze(extraC,[metricsC,buysC],dict(cases=cfg,scope='看到MS247J恢复买入集中后，以两成本发生净增的决策日并集，相隔21期以内合段。按五期已成交净价差各成本选正贡献最大及前三段，只在这些段从247J切至246S，取消恢复买入、保留主动减仓，两成本原倍率重走组合。事后反证不参与选型。'))
    try:
        csvout(extraC,'episodes',episodes)
        with ProcessPoolExecutor(int(os.environ.get('MUJ_N','2')))as pool:list(pool.map(experiment,jobs))
        checks=[]
        for tag,q in cfg.items():
            for c in costs:
                x=load(fp(extraC,c,q['source']))
                for ref in ['246S','247J',B]:
                    for ph in ['actual','dual','late','post']:
                        l,r=phases[ph]
                        checks.append(dict(case=tag,cost=c,phase=ph,ref=ref,source=q['source'],**a.metric(x,raw(c,ref),l,r)))
        csvout(extraC,'checks',checks);end(extraC,diagnostic=True,paths=len(jobs))
    except Exception:fail(extraC);raise
if __name__=='__main__':run()