"""WX-JX attribution. Exact reserve and V7 multiplier identity; paired time blocks."""
from .z8_jy_challenge import *
from .z8_wx35_decision import holm,signprob
Q=dest('jy-attribution')
def run():
    stage(Q,'attribution',dict(parents={s.name:verified(s)for s in [U,T,N,Y,Z]},test='事后归因。相同核心规则下把V7损益变化精确分成可用份额、有效倍率、调拨费三项，交叉项对半。加密使用完整成交损益。先对各自核心做差，再扣第三仓单独影响。对双成本同一天的交互对数差取均值，按两段分别首端非重叠63期一次符号检验，五项Holm校正。分段内21和63期循环块重采样4000次，报告95%区间。两成本不是独立样本。'))
    rng=np.random.default_rng(452046);flows=[];daily=[];ci=[];tests=[];ds=np.load(study/'clock.npz')['dates'].tolist()
    for k,(a,t)in pairs0.items():
        paths=[]
        for c in cost:
            x,y,z,j=[loadp(c,h)for h in [k,a,t,'J01']]
            def split(v,b):
                r=1-v['trace'][:,0];s=1-b['trace'][:,0]
                m=v['trace'][:,10];n=b['trace'][:,10];value=v['book'][:,2]/(r*m)
                np.testing.assert_allclose(value,b['book'][:,2]/(s*n),atol=1.e-6)
                gap=v['book']-b['book']
                parts=np.c_[gap[:,1],value*(r-s)*(m+n)/2,value*(m-n)*(r+s)/2,-gap[:,16],gap[:,3]+gap[:,16]]
                np.testing.assert_allclose(parts.sum(1),gap[:,0],atol=1.e-6)
                return parts
            q=split(x,y);w=split(z,j);e=np.diff(np.log(x['nav']/y['nav']*j['nav']/z['nav']));paths.append(e)
            for ph,l,h in spans:
                for label0,r in [('marginal',q),('standalone',w),('interaction',q-w)]:
                    val=r[l:h].sum(0)
                    flows.append(dict(key=k,cost=c,phase=ph,kind=label0,crypto=val[0],available=val[1],multiplier=val[2],resize=val[3],third=val[4],total=val.sum()))
            for i,v in enumerate(q):
                daily.append(dict(key=k,cost=c,decision=ds[i],end=ds[i+1],release=(y['trace'][i,0]-x['trace'][i,0])*size,crypto=v[0],available=v[1],multiplier=v[2],resize=v[3],third=v[4],increment=v.sum(),standalone=w[i].sum(),interaction=e[i]))
        e=np.mean(paths,0);fold=[]
        for ph,l,h in spans[1:]:
            fold.extend(e[i:i+63].sum()for i in range(l,h-62,63))
        u=np.array(fold);u=u[abs(u)>1.e-10];n=len(u);pos=int(sum(u>0));tests.append(dict(key=k,n=n,wins=pos,p=signprob(n,pos)))
        for width in [21,63]:
            samples=[]
            for ph,l,h in spans[1:]:
                count=h-l
                idx=(rng.integers(count,size=(4000,(count+width-1)//width,1))+np.arange(width))%count
                vals=e[l:h][idx.reshape(4000,-1)[:,:count]].sum(1);samples.append(vals)
            for ph,w in zip(['pre','post','all'],[*samples,sum(samples)]):
                lo,hi=np.expm1(np.quantile(w,[.025,.975]));ci.append(dict(key=k,phase=ph,width=width,low=lo,high=hi))
    holm(tests)
    for name,rr in [('split',flows),('daily',daily),('ci',ci),('sign',tests)]:rowsave(Q,name+'.csv',rr)
    finish(Q,dict(orders=False,forward=0));print(verified(Q))
if __name__=='__main__':run()
