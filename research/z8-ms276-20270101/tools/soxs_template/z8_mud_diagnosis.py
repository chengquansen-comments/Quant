"""Post-hoc explanation of geometric growth versus constant-size net cash. No strategy selection."""
from .z8_mud_fit import *
diag=home/'14-growth'
def run():
    if sealed(diag):return
    assert sealed(metricsC)and sealed(attrC)
    freeze(diag,[metricsC,attrC,fitC],dict(scope='观察原倍率年化与累计净现金差异后，逐日分解各腿的净现金和对数增量。对数相对终值 = 净现金差除以固定本金 + 两版 r−log(1+r) 累计差。后项包含高阶收益分布影响，不直接等于波动率变化。未新增或重选候选。'))
    try:
        rows=[];events=[]
        for c in costs:
            books={k:raw(c,k)for k in subjects}
            coins={k:load(attrC/(c+'-'+k+'.npz'))['data']for k in subjects}
            for k in variants:
                f=books[k]['mixture'];b,d,w,wish,target=[f[:,:,i]for i in range(5)]
                if k=='223G':
                    mask=(d<b)&(w>f[:,:,6])
                    assert not np.any((abs(target-w)>1.e-10)&~mask)
                    assert np.min(target-np.minimum(w,f[:,:,6]))>=-1.e-10
                if k=='223C':
                    assert np.max(target-w)<1.e-10
                for ref in (B,W,D):
                    x=books[k];y=books[ref]
                    contribution=np.c_[coins[k][:,:,0]-coins[ref][:,:,0],(x['rows'][cut:,1:3]-y['rows'][cut:,1:3])*S]/S
                    a0=x['rows'][cut:,:3].sum(1);a1=y['rows'][cut:,:3].sum(1)
                    q=np.log1p(a0)-np.log1p(a1)
                    multiplier=np.divide(q,a0-a1,out=1/(1+a1),where=abs(a0-a1)>1.e-12)
                    for ph in ('actual','dual','post','late','native94'):
                        l,r=phases[ph];sl=slice(l-cut,r-cut)
                        growth=q[sl].sum();delta=(a0[sl]-a1[sl]).sum()
                        drag=((a1[sl]-np.log1p(a1[sl]))-(a0[sl]-np.log1p(a0[sl]))).sum()
                        legs=multiplier[sl]@contribution[sl]
                        assert abs(growth-delta-drag)<1.e-10 and abs(sum(legs)-growth)<1.e-8
                        assert abs(np.log(x['nav'][r]/x['nav'][l]*y['nav'][l]/y['nav'][r])-growth)<1.e-9
                        rows.append(dict(key=k,cost=c,ref=ref,phase=ph,cash=delta*S,simple=delta,drag=drag,log=growth,relative=np.expm1(growth),btc=legs[0],eth=legs[1],sol=legs[2],hype=legs[3],semi=legs[4],third=legs[5]))
                        idx=np.flatnonzero(np.max(abs(target[sl]-w[sl]),1)>1.e-10)
                        events.append(dict(key=k,cost=c,phase=ph,ref=ref,n=len(idx),episodes=int(len(idx)>0)+int(sum(np.diff(idx)>21)),positive=int(sum(q[sl]>1.e-10)),negative=int(sum(q[sl]<-1.e-10)),up=q[sl][a1[sl]>0].sum(),down=q[sl][a1[sl]<0].sum(),worst=q[sl].min(),best=q[sl].max()))
        csvout(diag,'growth',rows);csvout(diag,'responses',events);end(diag,diagnostic=True)
    except Exception:fail(diag);raise
if __name__=='__main__':run()