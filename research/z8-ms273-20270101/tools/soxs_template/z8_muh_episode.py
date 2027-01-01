"""Post-hoc explanatory accounting. Fixed common-close spans, no path splicing."""
from .z8_muh_fit import *
at=home/'16-episode'
def run():
    if sealed(at):return
    assert sealed(attrC) and sealed(metricsC)
    freeze(at,[metricsC,attrC],dict(scope='MS234A入篮后共同收盘回撤与日历回撤方向相反。按已观察到的高点和低点进行逐腿相对对数增长分解，另作全期、前后段对照。只解释已见路径，不用于定参数。'))
    try:
        rr=[];days0=[]
        for c in costs:
            paths={k:raw(c,k) for k in subjects}
            cash={k:load(attrC/(c+'-'+k+'.npz'))['data'][:,:,0] for k in subjects}
            for base in (B,T,G):
                y=paths[base]
                for k,x in paths.items():
                    a0=x['rows'][:,:3].sum(1);a1=y['rows'][:,:3].sum(1)
                    total=np.log1p(a0)-np.log1p(a1)
                    v=np.divide(total,a0-a1,out=1/(1+a1),where=abs(a0-a1)>1.e-12)
                    contrib=np.c_[(cash[k]-cash[base])/S,(x['rows']-y['rows'])[cut:,1:3]]
                    shares=v[cut:,None]*contrib
                    np.testing.assert_allclose(shares.sum(1),total[cut:],atol=1.e-9)
                    for ph in ['actual','dual','late','post','native94','may']:
                        l,r=phases[ph] if ph!='may' else (dates.index('2026-05-11'),dates.index('2026-05-18'))
                        delta=x['nav'][r]/x['nav'][l]*y['nav'][l]/y['nav'][r]-1.
                        cols=['btc','eth','sol','hype','semi','third'];part=shares[l-cut:r-cut].sum(0)
                        assert abs(np.expm1(part.sum())-delta)<1.e-8
                        rr.append(dict(key=k,cost=c,ref=base,phase=ph,first=dates[l],end=dates[r],relative=delta,log=part.sum(),**dict(zip(cols,part))))
                        if ph=='may'and k in variants:
                            for i in range(l,r):
                                days0.append(dict(key=k,ref=base,cost=c,close=dates[i],nextClose=dates[i+1],daily=a0[i],refDaily=a1[i],factor=x['overlay'][i-cut,11]*x['restriction'][i-cut,14],charge=x['restriction'][i-cut,7],discount=x['restriction'][i-cut,13],**dict(zip(cols,shares[i-cut]))))
        csvout(at,'legs',rr);csvout(at,'daily',days0);end(at,diagnostic=True)
    except Exception:fail(at);raise
if __name__=='__main__':run()