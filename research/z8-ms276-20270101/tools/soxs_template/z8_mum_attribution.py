"""Descriptive split on the same parent dates after lock. No order changes or selection."""
from .z8_mum_fit import *
at=home/'16-sign'
def run():
    if sealed(at):return
    assert sealed(metricsC)
    freeze(at,[metricsC,fitC],dict(role='已见历史诊断。先固定母版每日收益正负，分解同日相对对数净值和收益平方和变化。另按各自正负分解二阶矩，不能用作当日信号或参数选择。'))
    try:
        tab=defaultdict(list)
        for c in costs:
            for mode in modes:
                paths={k:book(c,k,mode)for k in subjects}
                for ref,keys in [(G,variants),(B,[G,T,*variants]),('259J',['260L'])]:
                    x=paths[ref]
                    for k in keys:
                        y=paths[k]
                        for ph in ['actual','earlyClean','dual','post','late','native94']:
                            l,h=phases[ph]
                            r,s=[v['nav'][l+1:h+1]/v['nav'][l:h]-1. for v in (x,y)]
                            z0=np.log1p(s)-np.log1p(r)
                            up=r>0.;dn=r<0.;flat=r==0.
                            pu=z0[up].sum();pd=z0[dn].sum();pz=z0[flat].sum()
                            diff=s*s-r*r
                            power=lambda q:252*np.mean(q)
                            u=power(np.maximum(s,0.)**2-np.maximum(r,0.)**2)
                            d=power(np.minimum(s,0.)**2-np.minimum(r,0.)**2)
                            assert abs(power(diff)-u-d)<1.e-10
                            rel=(y['nav'][h]/y['nav'][l])/(x['nav'][h]/x['nav'][l])-1.
                            assert abs(np.expm1(pu+pd+pz)-rel)<1.e-9
                            tab['signed'].append(dict(key=k,ref=ref,cost=c,mode=mode,phase=ph,up=int(up.sum()),down=int(dn.sum()),flat=int(flat.sum()),onWin=pu,onLoss=pd,onFlat=pz,relative=rel,sameUpPower=power(up*diff),sameDownPower=power(dn*diff),upPower=u,downPower=d,upShare=u/(u+d)if u*d>0. else None))
        csvout(at,'signed',tab['signed'])
        end(at,records=len(tab['signed']))
    except Exception:fail(at);raise
if __name__=='__main__':run()
