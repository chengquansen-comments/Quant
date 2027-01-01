"""Post-hoc execution attribution for observed, settled, one-way reductions."""
from .z8_mui_fit import *
salesC=home/'19b-sales'
def run():
    if sealed(salesC):return
    assert sealed(attrC) and all(sealed(p)for p in stages)
    freeze(salesC,[attrC,*stages],dict(failure=digest(home/'19-sales/failed_run.json'),retry='修正局部变量与封存函数同名，确认三张表逐字节相同。',scope='主倍率保护额的成交后路径归因。只纳入同币从决策到下一收盘有净卖出、没有任何买入成交的区间。先冲抵原本应卖数量，再以该期间全部已成交卖量均价按比例分配额外保护部分。未来第1和5个共同收盘只计价，不用于信号。不假设可以按未来价格卖出。未分摊资金费和机会成本，不能替代组合净损益。'))
    try:
        rr=[];totals=[];runs=[]
        for c in costs:
            for k in variants:
                x=raw(c,k);f=load(attrC/(c+'-'+k+'.npz'))['data'][:,1:4,:]
                v=x['stockTest'];t=x['inventoryTest'];px=t[:,1,1:4];qty=t[:,0,1:4]
                added=v[:,:,25]
                plain=np.maximum(v[:,:,4]-v[:,:,8],0.)
                np.testing.assert_allclose(added[:-1]+plain[:-1],v[1:,:,0],atol=1.e-9)
                covered=np.maximum(v[1:,:,1]-plain[:-1],0.)
                assert np.all(covered<=added[:-1]+1.e-9)
                valid=(f[:-1,:,1]<1.e-9)&(f[:-1,:,2]>1.e-9)&(covered>1.e-10)
                q=qty[:-1]-qty[1:]
                assert np.all(q[valid]>0.)
                price=np.divide(f[:-1,:,2],q,out=np.zeros_like(q),where=valid)
                for i,j0 in np.argwhere(valid):
                    units=covered[i,j0]*S/px[i,j0]
                    assert units<=q[i,j0]+1.e-8
                    proceeds=price[i,j0]*units
                    charge=f[i,j0,3]*units/q[i,j0]
                    for h in [1,5]:
                        if i+h>=len(px):continue
                        difference=proceeds-units*px[i+h,j0]
                        rr.append(dict(key=k,cost=c,leg=['ETH','SOL','HYPE'][j0],idx=i,close=dates[cut+i],end=dates[cut+i+h],horizon=h,qty=units,price=price[i,j0],refPrice=px[i,j0],exitPrice=px[i+h,j0],signalMass=covered[i,j0]*S,proceeds=proceeds,fee=charge,priceEffect=difference,afterFee=difference-charge))
                for ix in range(3):
                    on=v[:,ix,23]>1.e-10
                    for first in np.flatnonzero(on&~np.r_[False,on[:-1]]):
                        last=int(first)
                        while last+1<len(on)and on[last+1]:last+=1
                        sample=v[first:last+1,ix]
                        reason='open'if last+1==len(on)else 'reset'if v[last+1,ix,7]<=1.e-10 or v[last+1,ix,4]<=1.e-10 or v[last+1,ix,19]<=1.e-10 else 'release'
                        runs.append(dict(key=k,cost=c,leg=['ETH','SOL','HYPE'][ix],first=dates[cut+first],last=dates[cut+last],duration=last-first+1,end=reason,peakBlocked=sample[:,23].max(),peakRequest=sample[:,25].max(),saleDays=sum(sample[:,25]>1.e-10)))
                for ph in ['actual','dual','post','late','native94']:
                    l,r=phases[ph];l-=cut;r-=cut
                    for h in [1,5]:
                        end0=min(len(px)-h,r-h+1)
                        panel=[q0 for q0 in rr if q0['key']==k and q0['cost']==c and q0['horizon']==h and l<=q0['idx']<end0]
                        saved=sum(max(0.,v0['priceEffect'])for v0 in panel)
                        missed=-sum(min(0.,v0['priceEffect'])for v0 in panel)
                        fee=sum(v0['fee']for v0 in panel)
                        denom=sum(v0['signalMass']for v0 in panel)
                        amount=float(covered[l:end0].sum())*S
                        totals.append(dict(key=k,cost=c,phase=ph,horizon=h,n=len(panel),scope=denom/amount if amount>1.e-9 else None,proceeds=sum(v0['proceeds']for v0 in panel),saved=saved,missed=missed,fee=fee,net=saved-missed-fee,win=sum(v0['afterFee']>0 for v0 in panel)/len(panel)if panel else None))
        csvout(salesC,'fills',rr);csvout(salesC,'windows',totals);csvout(salesC,'episodes',runs)
        for name in ('fills','windows','episodes'):assert digest(salesC/(name+'.csv'))==digest(home/'19-sales'/(name+'.csv'))
        end(salesC,diagnostic=True)
    except Exception:fail(salesC);raise
if __name__=='__main__':run()