"""Post-hoc rank uncertainty diagnostic, not a selection or admission criterion."""
from .z8_mth_run import *
uncertainty=home/'03b-sampling'
def run():
    if check(uncertainty):return
    assert check(fit)
    seal(uncertainty,'sampling',[plan,fit],dict(reason='三个版本留后低Calmar接近，附加同步循环块估计相对排名对行情组合的敏感性。每次两档按同一日期抽取，固定原净收益，不能当作独立样本或重走成交，不进入晋升。',samples=3000,periods=[63,126],seed=139000))
    try:
        rows=[];scores=[]
        keys=CAND+['E']
        l,r=train,N;n=r-l
        inputs=np.asarray([[returns(load(fit/f'{c}-{k}-E.npz') if k!='E'else full(c,'E'))[l:r] for k in keys]for c in costs])
        annual=365.25/(date.fromisoformat(dates[r])-date.fromisoformat(dates[l])).days
        def stats_sample(ix):
            v=np.log1p(inputs[:,:,ix]).cumsum(axis=-1)
            peak=np.maximum(np.maximum.accumulate(v,axis=-1),0.)
            loss=-np.expm1((v-peak).min(axis=-1))
            return (np.expm1(v[:,:,:,-1]*annual)/loss).min(0).T
        true=stats_sample(np.arange(n)[None,:])[0]
        for i,k in enumerate(CAND):
            assert abs(true[i]-min(float(t['calmar'])for t in pick(both(fit,'results'),ref='E',key=k,phase='late')))<1.e-7
        for width in (63,126):
            rng=np.random.default_rng(139000+width);parts=[]
            for _ in range(30):
                starts=rng.integers(0,n,size=(100,(n+width-1)//width))
                ix=((starts[:,:,None]+np.arange(width))%n).reshape(100,-1)[:,:n]
                parts.append(stats_sample(ix))
            x=np.vstack(parts);assert np.isfinite(x).all()
            eq=np.isclose(x[:,:3],x[:,:3].max(1)[:,None],rtol=0,atol=1.e-9)
            weights=eq/eq.sum(1)[:,None]
            for i,k in enumerate(CAND):
                scores.append(dict(key=k,width=width,winner=weights[:,i].mean(),betterThanFormal=(x[:,i]>x[:,3]+1.e-9).mean()))
                for j,b in enumerate(keys):
                    if i==j:continue
                    gap=x[:,i]-x[:,j]
                    lo,mid,hi=np.quantile(gap,[.025,.5,.975])
                    rows.append(dict(key=k,ref=b,width=width,trueGap=true[i]-true[j],better=(gap>1.e-9).mean(),low=lo,mid=mid,high=hi))
        save(uncertainty,'comparison',rows);save(uncertainty,'ranks',scores)
        finish(uncertainty,usedForPromotion=False)
    except Exception as err:failed(uncertainty,err);raise
if __name__=='__main__':run()
