"""Fixed-event diagnostic after the four trial families. No new simulation, tuning or selection."""
from .z8_muf_fit_r1 import *
bridgeC=home/'17-bridge'
def run():
    if sealed(bridgeC):return
    assert sealed(metricsC) and sealed(attrC)
    freeze(bridgeC,[metricsC,fitC,attrC],dict(scope='事后按原事件边界核对配平与原倍率的差异。将逐日对数差按当日三仓净收益差等比例归因。对手分别为相同倍率口径的正式和MS226W，另做候选配平减本版原倍率。不是信号。'))
    try:
        rr=[]
        for c in costs:
            data={(k,m):book(c,k,m)for k in subjects for m in modes}
            for k in variants:
                for m in modes:
                    for g,o in [(B,m),(G,m)]+([(k,'raw')]if m=='risk'else[]):
                        x=data[k,m];y=data[g,o]
                        a=x['rows'][:,:3];b=y['rows'][:,:3]
                        ra=a.sum(1);rb0=b.sum(1)
                        t=np.log1p(ra)-np.log1p(rb0)
                        scale0=np.divide(t,ra-rb0,out=1/(1+rb0),where=abs(ra-rb0)>1.e-12)
                        w=(a-b)*scale0[:,None]
                        np.testing.assert_allclose(t,w.sum(1),atol=1.e-12)
                        for ph in ['actual','dual','post','native94','late']:
                            l,r=phases[ph]
                            whole=sum(t[l:r])
                            intervals=[('period',l,r)]+[('event',max(l,i),min(r,j))for i,j in breaks if j>l and i<r]
                            assert sum(j-i for typ,i,j in intervals if typ=='event')==r-l
                            for typ,i,jj in intervals:
                                s=slice(i,jj);h=slice(i-cut,jj-cut)
                                share=w[s].sum(0);cash=(a[s]-b[s]).sum(0)*S
                                rel=x['nav'][jj]/x['nav'][i]*y['nav'][i]/y['nav'][jj]-1
                                assert abs(np.log1p(rel)-sum(share))<1.e-10
                                rr.append(dict(key=k,ref=g,mode=m,refmode=o,cost=c,phase=ph,block=typ,start=dates[i],end=dates[jj],n=jj-i,relative=rel,crypto=share[0],semi=share[1],third=share[2],cU=cash[0],sU=cash[1],tU=cash[2],netU=sum(cash),reserve=(x['book'][h,4]-y['book'][h,4]).mean()/S,thirdUse=(x['rows'][s,6]-y['rows'][s,6]).mean(),oldExtra=sum(x['prior'][h]>x['third'][h]+1.e-9)-sum(y['prior'][h]>y['third'][h]+1.e-9)))
        csvout(bridgeC,'attribution',rr);end(bridgeC,rows=len(rr))
    except Exception:fail(bridgeC);raise
if __name__=='__main__':run()