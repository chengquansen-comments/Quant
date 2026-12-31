"""Secondary diagnostic. Same training mean multiplier, no re-ranking."""
from .z8_mti_proof_r1 import *
constant=home/'04c-constant'
def run():
    if check(constant):return
    assert check(fitdir)
    k=lead();p=parentkey(k)
    freeze(constant,'143-fixed',[plan,rawdir,fitdir],dict(selected=k,against=p,reason='已见动态策略的半导体收益受损，后验区分倍率降低与改变倍率的时机。仅取前922期中实际执行的813期倍率算术均值，固定该倍率从头重放直接母版，保持首109期代理。与原倍率动态路径配对，收益归因不参与筛选。'))
    try:
        rows=[];steps=[]
        for c in costs:
            x=regular(c,k)
            series=x['budget'][:,3]*1.075
            scale=float(series[:train-cut].mean())
            fixed=simulate(c,p,base_model(p),scale=scale)[0]
            storepath(constant,c+'-fixed',fixed)
            delta=np.diff(series,prepend=1.075)
            tests={'cut':delta< -1.e-10,'low':(abs(delta)<=1.e-10)&(series<1.075-1.e-10),'restore':delta>1.e-10,'full':(abs(delta)<=1.e-10)&(series>=1.075-1.e-10)}
            assert (sum(v.astype(int)for v in tests.values())==1).all()
            for label,y in [('constant',fixed),('parent',full(c,p))]:
                cash=(x['rows'][cut:,:3]-y['rows'][cut:,:3])*S
                diff=np.diff(np.log(x['nav'][cut:]/y['nav'][cut:]))
                for phase,(l,r)in segments.items():
                    section=slice(max(l-cut,0),r-cut)
                    other=metric(y,y,l,r)
                    rows.append(dict(cost=c,key=k,phase=phase,ref=label,controlScale=scale if label=='constant'else 1.075,avgBase=series[section].mean(),vol=vol(x,l,r),refVol=vol(y,l,r),refGross=other['gross'],refCM=other['calmar'],refDD=other['dd'],refCAGR=other['cagr'],**metric(x,y,l,r)))
                    for part,ix in tests.items():
                        mask=ix[section]
                        v=cash[section][mask].sum(0)
                        steps.append(dict(cost=c,phase=phase,ref=label,stage=part,n=sum(mask),COIN=v[0],SV44=v[1],third=v[2],net=sum(v),log=sum(diff[section][mask])))
        save(constant,'profile',rows);save(constant,'steps',steps);finish(constant,selected=k)
    except Exception as err:failed(constant,err);raise
if __name__=='__main__':run()
