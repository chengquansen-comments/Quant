"""MS137, paired episode and dependence tests using only the frozen paths."""
from .z8_mtg_run_r1 import *
from .z8_mtg_time import matches,stats,rb
tests=home/'02b-blocks'
def run():
    if check(tests):return
    assert check(stats) and check(plan)
    sealrun(tests,'137-paired',[plan,stats],dict(comparisons=matches,statistic='14段相对净对数终值，两个成本同时整段翻转，统计量取较小者，单侧。对预设13个配对做Holm调整。事件组不保证独立，敏感性估算。自助法同一成本对同步抽块，分段各自归一。'))
    try:
        t=defaultdict(list)
        signs=np.array(list(product((-1.,1.),repeat=len(breaks))))
        # Identical circular indices across methods and fee tiers.
        for k,b in matches:
            both=np.stack([np.diff(np.log(full(c,k)['nav']/full(c,b)['nav']))for c in costs],axis=1)
            both[np.abs(both)<1.e-12]=0.
            events=np.stack([both[l:r].sum(0)for l,r in breaks])
            score=events.sum(0)
            null=signs@events
            prob=np.mean(null.min(1)>=min(score)-1.e-12)
            t['paired'].append(dict(key=k,ref=b,main=np.expm1(score[0]),stress=np.expm1(score[1]),p=prob,pMain=np.mean(null[:,0]>=score[0]-1.e-12),pStress=np.mean(null[:,1]>=score[1]-1.e-12),jointSigns=len(signs)))
            yrs=np.array([v[:4] for v in dates[1:]])
            for j,c in enumerate(costs):
                for basis,parts in [('event',[(dates[l]+'_'+dates[r],slice(l,r))for l,r in breaks]),('year',[(y,yrs==y)for y in sorted(set(yrs))]),('fixed63',[(dates[i],slice(i,min(i+63,N)))for i in range(cut,N,63)])]:
                    contrib={name:float(both[ix,j].sum())for name,ix in parts}
                    s=rb.concentration(contrib);pos=sorted([q for q in contrib.values()if q>0],reverse=True)
                    t['concentration'].append(dict(key=k,ref=b,cost=c,basis=basis,**s,remove1=np.expm1(score[j]-sum(pos[:1])),remove3=np.expm1(score[j]-sum(pos[:3])),residual=score[j]-sum(contrib.values())))
                    for label,val in contrib.items():
                        t['contributions'].append(dict(key=k,ref=b,cost=c,basis=basis,group=label,net=val,relative=np.expm1(val),remove=np.expm1(score[j]-val)))
            for ph in ('full','pre','post','late'):
                l,r=segments[ph];n=r-l;arr=both[l:r]
                for w in [63,126]:
                    rng=np.random.default_rng(136000+w)
                    q,rem=divmod(n,w)
                    origin=rng.integers(0,n,size=(5000,q));end=rng.integers(0,n,size=5000)
                    cs=np.vstack([np.zeros(2),np.tile(arr,(2,1)).cumsum(0)])
                    draw=np.expm1((cs[origin+w]-cs[origin]).sum(1)+cs[end+rem]-cs[end])
                    for j,c in enumerate(costs):
                        lo,med,hi=np.quantile(draw[:,j],[.025,.5,.975])
                        t['intervals'].append(dict(key=k,ref=b,cost=c,phase=ph,width=w,fullBlocks=q,low=lo,median=med,high=hi,positive=np.mean(draw[:,j]>1.e-12),joint=np.mean(np.min(draw,axis=1)>1.e-12)))
        previous=0.
        for j,row in enumerate(sorted(t['paired'],key=lambda v:v['p'])):
            previous=max(previous,min(1.,row['p']*(len(matches)-j)))
            row['holm']=previous
        for name,rows in t.items():save(tests,name,rows)
        finish(tests,selected='129E')
    except Exception as err:failed(tests,err);raise
if __name__=='__main__':run()
