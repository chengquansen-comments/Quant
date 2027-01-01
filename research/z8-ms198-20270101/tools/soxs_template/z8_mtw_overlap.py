"""Post-hoc exposure and co-loss measures. These do not change strategy inputs."""
from .z8_mtw_base import *
diag=home/'03-overlap'
def run():
    if sealed(diag):return
    assert sealed(design)
    freeze(diag,[design,prior.raw],dict(scope='事后诊断。按决策收盘前的模拟库存静置至下一共同收盘，用对应价格变化计算加密同跌风险代理。原申请不受影响，不拟合新信号。不含区间交易、资金费和交易成本，不能作为逐腿实收损益。'))
    try:
        rows=[];details=[]
        for c in costs:
            b=load(fp(prior.raw,c,B))
            for ph,l,h in [('dual',0,982),('post',982,1299)]:
                snap=b['snapshots'][l:h+1,:,:4]
                w=snap[:-1,0]*snap[:-1,1]
                price=snap[:,1]
                delta=price[1:]/price[:-1]-1.
                mask=w>1.e-10
                q=w*delta
                for i,y in enumerate(q):
                    details.append(dict(cost=c,phase=ph,day=dates[cut+l+i],end=dates[cut+l+i+1],**{k:float(x)for k,x in zip(instruments,y)}))
                risk=q.T@q
                negative=np.minimum(0.,q);down=negative.T@negative
                for j0,name in enumerate(instruments):
                    held=w[:,j0]
                    rows.append(dict(phase=ph,cost=c,key=name,n=len(w),traded=int(sum(mask[:,j0])),avgWeight=held.mean(),weightShare=sum(held)/w.sum(),
                         allShare=risk[j0].sum()/risk.sum(),lossShare=down[j0].sum()/down.sum(),markOnly=sum(q[:,j0])*S))
        csvout(diag,'overlap',rows);csvout(diag,'held',details);end(diag,observations=317)
    except Exception:fail(diag);raise
if __name__=='__main__':run()