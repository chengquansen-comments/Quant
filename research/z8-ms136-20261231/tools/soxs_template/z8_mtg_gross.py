"""Post-hoc same-training-period control for round 3. No changes to official gates."""
from .z8_mtg_run_r1 import *
diagnostic=home/'03b-same-window'
def work_match(c):
    rows=[];k='129E'
    for b in ('E','39S'):
        x,y=full(c,k),full(c,b)
        goal=y['rows'][:train,3].mean()
        avg=lambda v:float(v['rows'][:train,3].mean())
        assert avg(x)>goal
        s=1.075;gap=avg(x)-goal
        steps=[[s,gap]];best=(gap,s,x)
        for i in range(5):
            if best[0]<=.0001:break
            slope=x['rows'][cut:train,4:6].sum()/train/1.075
            if i>0:
                last,old=steps[-2];slope=np.clip((gap-old)/(s-last),.20,.90)
            s=float(np.clip(s-gap/slope,.85,1.075))
            if min(abs(v[0]-s)for v in steps)<1.e-9:break
            q=parentRun.simulate(c,k,parentRun.cfg(k),scale=s)[0]
            gap=avg(q)-goal;steps.append([s,gap])
            if abs(gap)<best[0]:best=abs(gap),s,q
        err,scale,value=best
        storepath(diagnostic,c+'-gross-'+b,value)
        for ph,(l,r) in segments.items():
            sd=lambda v:np.std(np.diff(v['nav'][l:r+1])/v['nav'][l:r],ddof=1)*np.sqrt(252)
            other=metric(y,y,l,r)
            rows.append(dict(cost=c,key=k,ref=b,phase=ph,scale=scale,error=err,matched=int(err<=.00010),trials=steps,vol=sd(value),refVol=sd(y),refGross=other['gross'],otherCM=other['calmar'],otherDD=other['dd'],**metric(value,y,l,r)))
    save(diagnostic,'gross-'+c,rows)
def main():
    if check(diagnostic):return
    assert check(three)
    sealrun(diagnostic,'138-gross',[plan,three],dict(tests={b:diag('138-gross-'+b)for b in ['E','39S']},posthoc='因训练波动与全窗平均名义方向不同，用相同的前922期平均名义配平，后487期锁定，区分配平方法与时间影响。只作辅助。取名义差最小，不参考收益。原验收不变。',steps=5,slope=[.2,.9],bounds=[.85,1.075],tol=.0001))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(work_match,costs))
        finish(diagnostic,selected='129E')
    except Exception as err:failed(diagnostic,err);raise
if __name__=='__main__':main()
