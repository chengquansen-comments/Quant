"""Constant-scale exposure matches and same-size withdrawal of age defense."""
from .z8_jy_recombine_stress import *
M28=loc28('equal')
pairlist=[(k,'J01')for k in focus28]+[('JY31','JY16'),('JY31D','JY16D'),('JY29','JY16D'),('JY28','JY16')]
def run():
    start(M28,'equal',dict(source=verified(P),pairs=pairlist,details='看到主表后补做反证。平均总名义较高一侧同比缩小基础双核目标和V7信用，其他约束与成交连续重算；名义误差小于等于0.10个百分点，按误差最多修正四次，不以收益拟合。另对31与31D同倍数只撤仓龄。按两成本合计较低的相对未减仓版本净对数差排出最佳及前三原阶段，撤去期间仅保留原倍率和其他机制，从头复算。'))
    boot();pairs=[];log=[];omit=[];cache={}
    avg=lambda x:x['book'][:,8].mean()/size
    for c in cost:
        for k,ref in pairlist:
            a,b=read28(c,k),read28(c,ref)
            left=avg(a)>avg(b);big,small,which=(a,b,k)if left else(b,a,ref)
            goal=avg(small);mult=cfg28[which][4];ratio=mult
            for step in range(4):
                pool=[(abs(avg(q)-goal),s,q)for (cc,id0,s),q in cache.items()if cc==c and id0==which]
                if pool and min(pool)[0]<=.001:
                    _,ratio,z=min(pool);break
                prior=big if not step else z
                ratio=float(min(mult,ratio*(1.-(avg(prior)-goal)/(prior['book'][:,6:8].sum(1).mean()/size))))
                z=build(c,which,scale=ratio)
                cache[c,which,ratio]=z
                log.append(dict(cost=c,key=k,ref=ref,which=which,step=step,ratio=ratio,error=avg(z)-goal))
                if abs(avg(z)-goal)<=.001:break
            x,y=(z,b)if left else(a,z)
            store(M28/f'{c}-{k}-{ref}.npz',nav=z['nav'],cal=z['cal'],book=z['book'])
            for ph,l,h in spans:
                r=funds.core.stats(x,y,l,h);v=funds.core.stats(y,y,l,h)
                pairs.append(dict(key=k,cost=c,ref=ref,phase=ph,which=which,mult=ratio,ok=int(abs(avg(z)-goal)<=.001),err=avg(z)-goal,relative=r['relative'],ddChange=r['dd']-v['dd'],cmChange=r['calmar']-v['calmar']))
            print(c,k,ref,avg(z)-goal,flush=True)
    for k in ['JY31','JY31D']:
        b={}
        for c in cost:
            b[c]=build(c,k,omit=[(0,1300)])
            store(M28/f'{c}-{k}-none.npz',**b[c])
            if k=='JY31':np.testing.assert_allclose(b[c]['nav'],read28(c,'size16')['nav'],rtol=1.e-9)
        x={c:read28(c,k)for c in cost}
        gain={c:np.diff(np.log(x[c]['nav']/b[c]['nav']))for c in cost}
        rank=sorted(old.blocks,key=lambda v:-min(a[v[0]:v[1]].sum()for a in gain.values()))
        for n in [1,3]:
            off=[(l,h)for l,h in rank[:n]if min(a[l:h].sum()for a in gain.values())>0]
            for c in cost:
                z=build(c,k,omit=off);store(M28/f'{c}-{k}-omit{n}.npz',nav=z['nav'],cal=z['cal'],book=z['book'])
                a=funds.core.stats(z,read28(c,'J01'),0,1300)
                omit.append(dict(key=k,cost=c,n=n,off=off,**a,vsNoAge=z['nav'][-1]/b[c]['nav'][-1]-1))
                print(c,k,n,flush=True)
    for n,v in [('matched',pairs),('fit',log),('omit',omit)]:rowsave(M28,n+'.csv',v)
    finish(M28,dict(orders=False,forward=0));print(verified(M28))
if __name__=='__main__':run()
