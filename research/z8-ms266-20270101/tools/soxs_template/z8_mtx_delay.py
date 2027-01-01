"""All nine models. Additional execution diagnostics after the ordinary runs, no reselection."""
from .z8_mtx_fit import *
lag=home/'10-delay'
def onepath(task):
    c,k=task
    x,m=sim(c,k,sc='single')
    v,press,h=j.checks.stress(x,m)
    df=j.checks.invariant(x)
    z.store(fp(lag,c,k),**{q:x[q]for q in ('nav','cal','core','book','order','goal','allocationX','rights','rows')},pressure=press,heavy=h)
    b,_=j.compare(c,'single')
    rec=[]
    for ph in ('actual','dual','late','post'):
        l,r=phases[ph];s=slice(l-cut,r-cut)
        rec.append(dict(key=k,cost=c,phase=ph,max13=max(press[s]),hits=sum(press[s]>=1.),heavy=sum(h[s]>=1.),**df,**a.metric(x,b,l,r)))
    print(c,k,flush=True)
    return rec
def run():
    if sealed(lag):return
    assert all(sealed(q)for q in stages)
    freeze(lag,[plan,*stages],dict(scope='看到常规结果后，对九项无差别追加原倍率单期延迟。核实价格、接替资格和下行风险和资金缺口时点，不用留后换候选。'))
    try:
        with ProcessPoolExecutor(2)as pool:rows=sum(pool.map(onepath,[(c,k)for k in active for c in costs]),[])
        csvout(lag,'delay',rows)
        peaks=[];pnl=[]
        for c in costs:
            for k in [*controls,*active]:
                x=path(c,k);m=path(c,k,True)
                info,s0,h0=j.checks.stress(x,m)
                for i in np.unique(np.r_[np.flatnonzero(s0>=1),s0.argmax()]):
                    peaks.append(dict(key=k,cost=c,day=dates[cut+i],peak=s0[i],held=m['peak_equity'][i],pending=m['peak_pending'][i],buy=m['peak_buy_first'][i],tie=m['peak_tie_first'][i],third=x['prior'][i],coinNom=sum(abs(x['core'][i,:4])),semiNom=sum(abs(x['core'][i,4:])),increase=sum(x['allocationX'][i,:,1]-x['allocationX'][i,:,0])if k in active else 0.))
                if k in active:
                    f=x['allocationX']
                    for ph in ['actual','dual','post','late']:
                        l,r=phases[ph];v=f[l-cut:r-cut]
                        diff=v[:,:,1]-v[:,:,0]
                        n=sum(np.any(diff>1.e-10,axis=1))
                        pnl.append(dict(key=k,cost=c,phase=ph,donate=v[:,:,5].sum(),available=v[:,:,6].sum(),want=v[:,:,7].sum(),grant=v[:,:,8].sum(),trim=v[:,:,9].sum(),accepted=np.maximum(0.,diff).sum(),netCash=-diff.sum(),positive=n,changed=sum(np.any(abs(diff)>1.e-10,axis=1))))
        csvout(lag,'peaks',peaks);csvout(lag,'flow',pnl);end(lag,diagnostic=True)
    except Exception:fail(lag);raise
if __name__=='__main__':run()