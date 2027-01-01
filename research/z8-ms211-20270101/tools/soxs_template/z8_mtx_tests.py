"""Daily policy switches and rolling selection under two execution-cost paths."""
from .z8_mtx_fit import *
def routes():
    paths={(c,k):path(c,k)for c in costs for k in keys}
    scores={};flows={};folds=[]
    for c in costs:
        for k in keys:
            x=paths[c,k]
            scores[c,k]=j.checks.stress(x,path(c,k,True))[1:]
    for method in ('expand','roll','expandSafe','rollSafe'):
        seq=[B]*(N+1)
        for i in range(train,N,126):
            l=cut if method.startswith('expand') else i-525
            r=i-21;end=min(i+126,N)
            def cm(c,k):
                y=paths[c,k]['nav'][l:r+1]
                return ((y[-1]/y[0])**(365.25/(days[r]-days[l]))-1)/max(1.e-10,max(1.-y/np.maximum.accumulate(y)))
            def risk(c,k,j0):
                return sum(scores[c,k][j0][l-cut:r-cut]>=1.)
            def rank0(k):
                vals=(min(cm(c,k)for c in costs),)
                if not method.endswith('Safe'):return vals
                return (-sum(risk(c,k,0)for c in costs),-sum(max(0,risk(c,k,1)-risk(c,B,1))for c in costs),*vals)
            chosen=max([kk for kk in keys if kk!='199D'],key=rank0)
            seq[i:end]=[chosen]*(end-i)
            folds.append(dict(case=method,start=dates[l],lock=dates[r],signal=dates[i],last=dates[end],choice=chosen,low=rank0(chosen)[-1],n=end-i,**{k:str(rank0(k))for k in keys}))
        seq[-1]=seq[-2];flows[method]=seq
    return flows,folds
def define():
    win=selected();ref0={};scheduled={}
    for p0 in [B,D]:
        for c in costs:
            ld=np.diff(np.log(path(c,win)['nav']/path(c,p0)['nav']))
            ranked=sorted([(l,r)for l,r in breaks if l>=cut and sum(ld[l:r])>1.e-10],key=lambda pair:-ld[slice(*pair)].sum())
            for n in (1,3):
                if len(ranked)>=n:scheduled['remove-'+p0+'-'+c+str(n)]=dict(ref=p0,segments=ranked[:n])
    for i,pair in enumerate(breaks):
        for p0 in [B,D]:scheduled['E%02d-'%i+p0]=dict(ref=p0,segments=[pair])
    return scheduled
def work(job):
    c,label,seq,amp=job
    win=selected()
    xx,m=sim(c,win,minute=False,route=seq,strength=amp)
    parent=seq[cut];first=next((i for i in range(cut,N)if seq[i]!=parent),N)
    if amp==1.:
        q=path(c,parent);np.testing.assert_allclose(xx['nav'][cut:first+1]/xx['nav'][cut],q['nav'][cut:first+1]/q['nav'][cut],atol=1.e-10,rtol=1.e-10)
    z.store(fp(tests,c,label),**{v:xx[v]for v in ('nav','cal','book','third','order','core','goal','turn','rights','rows','allocationX')})
    print(c,label,flush=True)
def run():
    if sealed(tests):return
    assert sealed(matched)
    paths,folds=routes();groups0=define();k=selected()
    scenarios={q:(s,1.)for q,s in paths.items()}
    for label,v in groups0.items():
        seq=[k]*(N+1)
        for i,r in v['segments']:seq[i:r]=[v['ref']]*(r-i)
        scenarios[label]=(seq,1.)
    for ref0 in (B,D):
        scenarios['handover-'+ref0]=([ref0]*train+[k]*(N+1-train),1.)
    scenarios['low']=([k]*(N+1),.8);scenarios['high']=([k]*(N+1),1.2)
    scenarios['may']=([B if d0 in ('2026-05-12','2026-05-15')else k for d0 in dates],1.)
    scheduled={};lookup={}
    for label,(lst,amp)in scenarios.items():
        code=tuple(lst),amp
        if code not in scheduled:scheduled[code]=label
        lookup[label]=scheduled[code]
    freeze(tests,[plan,matched],dict(winner=k,withdraw=groups0,folds=folds,paths=lookup,ids={v:'Z8.MS202-'+v+'@0.1.0'for v in scenarios},meaning='去代理段逐段重演，持有状态不重置。E00只换代理，主窗后续一致。按813训练后时点，前21期隔离，原倍率扩展与滚动504期重选，带Safe为先比较已见1.3缺口、1.5比正式多出成本日。原策略与母版各自切入的后487期另列。'))
    try:
        csvout(tests,'walk',folds)
        jobs=[(c,key,list(seq),factor)for (seq,factor),key in scheduled.items()for c in costs]
        with ProcessPoolExecutor(int(os.getenv('MTX_N','3')))as pool:list(pool.map(work,jobs))
        rr=[]
        for c in costs:
            refs={k0:path(c,k0)for k0 in controls}
            for label,v in lookup.items():
                x=load(fp(tests,c,v))
                for ph in ('actual','late','post','dual','lateTwo'):
                    l,h=phases[ph]
                    for k0 in (B,D):
                        b=refs[k0];refm=a.metric(b,b,l,h)
                        rr.append(dict(key=k,case=label,source=v,cost=c,ref=k0,phase=ph,refCM=refm['calmar'],refDD=refm['dd'],**a.metric(x,b,l,h)))
        csvout(tests,'replay',rr);end(tests,winner=k,simulations=len(jobs))
    except Exception:fail(tests);raise
if __name__=='__main__':run()