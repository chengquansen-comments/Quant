"""Confirm net-buy quantities above the pause-only target, and mark fills at the next and fifth closes."""
from .z8_muj_fit import *
buysC=home/'20-buys'
def run():
    if sealed(buysC):return
    assert sealed(attrC)
    freeze(buysC,[attrC,*stages],dict(scope='独立恢复加仓许可的兑现检查。只认相邻收盘同向净增数量超过仅暂停已有买量的部分，以信号价计。用同币只有买无卖区间的成交总额除以净增数量得到模拟均价，按比例归到新增许可。第1和第5次后续共同收盘只作计价，不生成交易。'))
    try:
        rr=[];totals=[]
        for c in costs:
            for k in variants:
                x=raw(c,k);f=load(attrC/(c+'-'+k+'.npz'))['data'][:,1:4]
                t=x['inventoryTest'];q=t[:,0,1:4];px=t[:,1,1:4]
                v=x['permits'];u=x['stockTest']
                new=v[:,:,10]
                baseline=np.maximum(0.,v[:,:,1]-u[:,:,4])
                increase=q[1:]-q[:-1]
                covered=np.minimum(new[:-1],np.maximum(0.,increase*px[:-1]/S-baseline[:-1]))
                assert np.all(covered<=new[:-1]+1.e-10)
                valid=(covered>1.e-10)&(f[:-1,:,1]>1.e-10)&(f[:-1,:,2]<1.e-10)
                for i,j0 in np.argwhere(valid):
                    units=covered[i,j0]*S/px[i,j0]
                    assert 0.<units<=increase[i,j0]+1.e-8
                    paid=f[i,j0,1]*units/increase[i,j0];fee=f[i,j0,3]*units/increase[i,j0]
                    for h in (1,5):
                        if i+h>=len(q):continue
                        profit=units*px[i+h,j0]-paid
                        rr.append(dict(key=k,cost=c,idx=i,leg=['ETH','SOL','HYPE'][j0],horizon=h,close=dates[cut+i],end=dates[cut+i+h],qty=units,mass=covered[i,j0]*S,paid=paid,fee=fee,price=paid/units,exitPrice=px[i+h,j0],gross=profit,afterFee=profit-fee))
                for ph in ['actual','dual','post','late','native94']:
                    l,r=phases[ph];l-=cut;r-=cut
                    for h in (1,5):
                        stop=min(len(q)-h,r-h+1)
                        current=[a0 for a0 in rr if a0['key']==k and a0['cost']==c and a0['horizon']==h and l<=a0['idx']<stop]
                        need=new[l:stop].sum()*S
                        got=covered[l:stop].sum()*S
                        totals.append(dict(key=k,cost=c,phase=ph,horizon=h,n=len(current),asked=need,received=got,coverage=got/need if need>1.e-9 else None,scope=sum(q0['mass']for q0 in current)/got if got>1.e-8 else None,notional=sum(q0['paid']for q0 in current),up=sum(max(q0['gross'],0.)for q0 in current),down=-sum(min(q0['gross'],0.)for q0 in current),net=sum(q0['afterFee']for q0 in current),wins=sum(q0['afterFee']>0. for q0 in current)/len(current)if current else None))
        csvout(buysC,'fills',rr)
        csvout(buysC,'windows',totals)
        end(buysC,diagnostic=True)
    except Exception:fail(buysC);raise
if __name__=='__main__':run()