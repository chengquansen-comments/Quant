"""Switch only MS272C's removed confirmation back to MS271L within previously fixed events."""
from .z8_mup_fit import *
out=home/'14-parent'
def worker(job):
    c,name,off=job
    active=np.ones(N-cut,dtype=bool)
    for l,h in off:active[l-cut:h-cut]=False
    stock=funds.stock.Inventory;mark=SimpleNamespace();oldClose=stock.close;oldSell=slim.sell
    eff=features(c)[1]
    def close(self,*a,**kw):
        v=oldClose(self,*a,**kw);mark.i=len(self.data)-1;return v
    def sell(want,held,protected,fast,mid,last,amp):
        i=mark.i
        if not active[i]:last=eff[i-1,:,0]if i else np.zeros_like(fast)
        return oldSell(want,held,protected,fast,mid,last,amp)
    with patch.object(stock,'close',close),patch.object(slim,'sell',sell):
        x,_=sim(c,C,minute=False)
    ix=int(min(a0 for a0,b0 in off));ref=raw(c,C)
    np.testing.assert_allclose(x['nav'][:ix+1],ref['nav'][:ix+1],atol=1.e-10)
    z.store(fp(out,c,name),**{k:x[k]for k in ('nav','cal','goal','turn','rows','sales')})
    print(name,c,flush=True)
def run():
    if sealed(out):return
    assert sealed(fitC)
    jobs=[];choices=[];seen={}
    for c in costs:
        r=np.diff(np.log(raw(c,C)['nav']/raw(c,L2)['nav']))
        positive=sorted([(l,h) for l,h in breaks if l>=cut and r[l:h].sum()>1e-12],key=lambda q:-r[slice(*q)].sum())
        for n in (1,3):
            if len(positive)<n:continue
            key=tuple(sorted(positive[:n]))
            if key not in seen:
                name='272C-'+c+str(n);seen[key]=name
                for trial in costs:jobs.append((trial,name,key))
            choices.append(dict(source=seen[key],case=c+str(n),off=key,version='Z8.MS272-control-'+seen[key]+'@0.1.0'))
    freeze(out,[fitC,metricsC],dict(choices=choices,goal='开发期锁定代表的直接母版反证。恢复上一日短效率判断，仅在所选正贡献段切回271L，整本账从头连续运行。主压选段分别在双成本下检验。'))
    try:
        list(serial(worker,jobs));res=[]
        for job in choices:
            for c in costs:
                x=load(fp(out,c,job['source']))
                for ph in ('actual','dual','post'):
                    l,h=phases[ph]
                    res.append(dict(case=job['case'],key=C,ref=L2,cost=c,phase=ph,source=job['source'],**a.metric(x,raw(c,L2),l,h)))
        csvout(out,'checks',res);end(out,paths=len(jobs))
    except Exception:fail(out);raise
if __name__=='__main__':run()
