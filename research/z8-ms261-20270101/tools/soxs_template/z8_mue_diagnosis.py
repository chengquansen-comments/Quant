"""Post-hoc explanation of geometric growth versus constant-size net cash. No strategy selection."""
from .z8_mue_fit import *
diag=home/'14-growth'
def run():
    if sealed(diag):return
    assert sealed(metricsC)and sealed(attrC)
    freeze(diag,[metricsC,attrC,fitC],dict(scope='观察原倍率年化与累计净现金差异后，逐日分解各腿的净现金和对数增量。对数相对终值 = 净现金差除以固定本金 + 两版 r−log(1+r) 累计差。后项包含高阶收益分布影响，不直接等于波动率变化。未新增或重选候选。'))
    try:
        rows=[];events=[];stats=[];logs=[]
        for c in costs:
            books={k:raw(c,k)for k in subjects}
            coins={k:load(attrC/(c+'-'+k+'.npz'))['data']for k in subjects}
            for k in variants:
                f=books[k]['mixture'];b,d,w,wish,target=[f[:,:,i]for i in range(5)]
                signal=books[k]['softflow']
                np.testing.assert_allclose(signal[:,3],signal[:,1 if k=='226N' else 2 if k=='226W' else 0],atol=1.e-10,rtol=1.e-10)
                assert np.min(signal[:,:4])>=-1.e-12
                if k in ('226N','226W'):
                    assert np.min(target-np.minimum(w,f[:,:,6]))>=-1.e-10
                    assert np.max(target-w)<1.e-10
                if k=='225GT':np.testing.assert_allclose(target.sum(1),f[:,:,12].sum(1),atol=1.e-10,rtol=0.)
                for ref in (B,W,D,T,G):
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
                if k in ('226N','226W'):
                    x=books[k];y=books[G]
                    z0=x['softflow']
                    np.testing.assert_allclose(x['mixture'][:,:,0],y['mixture'][:,:,0],atol=1.e-10,rtol=1.e-10)
                    for i,v in enumerate(z0):
                        logs.append(dict(key=k,cost=c,day=dates[cut+i],original=v[0],net=v[1],priorToGate=v[2],effective=v[3],old=x['prior'][i],target=x['third'][i],allocated=x['book'][i,4]/S,refOld=y['prior'][i],refTarget=y['third'][i],refAllocated=y['book'][i,4]/S,asset=x['assets'][i],refAsset=y['assets'][i]))
                    for ph in ['actual','late','dual','post','native94']:
                        l,r=phases[ph];sl=slice(l-cut,r-cut)
                        raw0=z0[sl,0];eff=z0[sl,3];pri=x['prior'][sl];ask=x['third'][sl]
                        d0=(x['rows'][l:r,:3]-y['rows'][l:r,:3]).sum(0)*S
                        stats.append(dict(key=k,cost=c,phase=ph,up=sum(eff>raw0+1.e-10),down=sum(eff<raw0-1.e-10),netDelta=(eff-raw0).mean(),different=sum(abs(ask-y['third'][sl])>1.e-9),holdChanged=sum(abs(pri-y['prior'][sl])>1.e-9),avgReserve=x['book'][sl,4].mean()/S,refReserve=y['book'][sl,4].mean()/S,avgUse=x['rows'][l:r,6].mean(),refUse=y['rows'][l:r,6].mean(),pending=sum(pri>ask+1.e-9),oldPending=sum(y['prior'][sl]>y['third'][sl]+1.e-9),crypto=d0[0],semi=d0[1],third=d0[2],net=d0.sum()))
        csvout(diag,'refund',stats);csvout(diag,'changes',logs)
        csvout(diag,'growth',rows);csvout(diag,'responses',events);end(diag,diagnostic=True)
    except Exception:fail(diag);raise
if __name__=='__main__':run()