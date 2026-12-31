"""Sixth round: joint sign-flips and paired moving-block resampling."""
from .z8_mtj_periods import *
previousBlocks=blocksdir
blocksdir=home/'06-block-r1'
def run():
    if check(blocksdir):return
    assert check(periods)
    pairs=[(k,b,how)for k in trialsJ for b in ('E','129E','124E','134C')for how in ('raw','risk')]
    freeze(blocksdir,'149',[plan,periods],dict(round=6,first=digest(previousBlocks/'failed_run.json'),fix='局部重采样下标与封存入口重名，修改下标名并逐表逐字节核对。',tests=pairs,seed=[149063,149126],method='两成本按相同日期和事件抽取，联合取较弱累计对数差，全部24项单侧检验作Holm修正。仅归因，重采样不重新走成交。'))
    try:
        t=defaultdict(list)
        signs=np.array(list(product((-1.,1.),repeat=len(breaks))))
        for k,b,how in pairs:
            parts0=[]
            for c in costs:
                x,y,_,_=pairpaths(c,k,how)
                if b!='E':y=source(c,b,how)
                parts0.append(np.diff(np.log(x['nav']/y['nav'])))
            both=np.stack(parts0,1)
            both[np.abs(both)<1.e-12]=0.
            events=np.stack([both[l:r].sum(0)for l,r in breaks])
            score=events.sum(0)
            null=signs@events
            prob=np.mean(null.min(1)>=min(score)-1.e-12)
            t['paired'].append(dict(key=k,ref=b,series=how,main=np.expm1(score[0]),stress=np.expm1(score[1]),p=prob,pMain=np.mean(null[:,0]>=score[0]-1.e-12),pStress=np.mean(null[:,1]>=score[1]-1.e-12),jointSigns=len(signs)))
            yrs=np.array([v[:4] for v in dates[1:]])
            for j,c in enumerate(costs):
                for basis,parts in [('event',[(dates[l]+'_'+dates[r],slice(l,r))for l,r in breaks]),('year',[(y,yrs==y)for y in sorted(set(yrs))]),('fixed63',[(dates[i],slice(i,min(i+63,N)))for i in range(cut,N,63)])]:
                    contrib={name:float(both[ix,j].sum())for name,ix in parts}
                    s=rb.concentration(contrib);pos=sorted([q for q in contrib.values()if q>0],reverse=True)
                    t['concentration'].append(dict(key=k,ref=b,series=how,cost=c,basis=basis,**s,remove1=np.expm1(score[j]-sum(pos[:1])),remove3=np.expm1(score[j]-sum(pos[:3])),residual=score[j]-sum(contrib.values())))
                    for label,val in contrib.items():
                        t['contributions'].append(dict(key=k,ref=b,series=how,cost=c,basis=basis,group=label,net=val,relative=np.expm1(val),remove=np.expm1(score[j]-val)))
            for ph in ('full','pre','post','late'):
                l,r=segments[ph];n=r-l;arr=both[l:r]
                for w in [63,126]:
                    rng=np.random.default_rng(149000+w)
                    q,rem=divmod(n,w)
                    origin=rng.integers(0,n,size=(5000,q));tail0=rng.integers(0,n,size=5000)
                    cs=np.vstack([np.zeros(2),np.tile(arr,(2,1)).cumsum(0)])
                    draw=np.expm1((cs[origin+w]-cs[origin]).sum(1)+cs[tail0+rem]-cs[tail0])
                    for j,c in enumerate(costs):
                        lo,med,hi=np.quantile(draw[:,j],[.025,.5,.975])
                        t['intervals'].append(dict(key=k,ref=b,series=how,cost=c,phase=ph,width=w,fullBlocks=q,low=lo,median=med,high=hi,positive=np.mean(draw[:,j]>1.e-12),joint=np.mean(np.min(draw,axis=1)>1.e-12)))
        previous=0.
        for j,row in enumerate(sorted(t['paired'],key=lambda v:v['p'])):
            previous=max(previous,min(1.,row['p']*(len(pairs)-j)))
            row['holm']=previous
        for name,rows in t.items():save(blocksdir,name,rows)
        for p in blocksdir.glob('*.csv'):assert p.read_bytes()==(previousBlocks/p.name).read_bytes()
        end(blocksdir,'重采样与年度撤回只反映已见数据的不确定性，事件有依赖时不作显著性承诺。',selected=lead())
    except Exception as err:failed(blocksdir,err);raise
if __name__=='__main__':run()
