"""Post-hoc same-training-period control for round 3. No changes to official gates."""
from .z8_mth_run import *
from .z8_mtg_gross import diagnostic as oldnom
diagnostic=home/'03-attribution'
def work_match(c):
    rows=pick(table(oldnom,'gross-'+c),ref='E');b='E'
    for k in ('124E','134C'):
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
            q=model(c,k,s)[0]
            gap=avg(q)-goal;steps.append([s,gap])
            if abs(gap)<best[0]:best=abs(gap),s,q
        err,scale,value=best
        storepath(diagnostic,c+'-gross-'+k,value)
        for ph,(l,r) in segments.items():
            sd=lambda v:np.std(np.diff(v['nav'][l:r+1])/v['nav'][l:r],ddof=1)*np.sqrt(252)
            other=metric(y,y,l,r)
            rows.append(dict(cost=c,key=k,ref=b,phase=ph,scale=scale,error=err,matched=int(err<=.00010),trials=steps,vol=sd(value),refVol=sd(y),refGross=other['gross'],otherCM=other['calmar'],otherDD=other['dd'],**metric(value,y,l,r)))
    save(diagnostic,'gross-'+c,rows)
def main():
    if check(diagnostic):return
    assert check(plan)
    seal(diagnostic,'attribution',[plan,oldnom],dict(tests={k:diag('139-nominal-'+k)for k in CAND},rule='按 MS138 训练期名义匹配算法补齐两项，129E 复用原结果。对正式 MS109b，训练前922期，锁定后487期。只用于归因，不传入晋升函数或排名。',steps=5,slope=[.2,.9],bounds=[.85,1.075],tol=.0001))
    try:
        for c in costs:work_match(c)
        finish(diagnostic,usedForPromotion=False)
    except Exception as err:failed(diagnostic,err);raise
if __name__=='__main__':main()
