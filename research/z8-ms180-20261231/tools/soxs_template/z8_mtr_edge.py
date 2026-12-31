"""Prioritize diagnosis of the first two rungs before looking at the winner. No reselection."""
from .z8_mtr_risk import *
stepcheck=home/'00b-delay'
def run_cost(c):
    data=[];inner=officialM(c)
    for n in range(3):
        for k in (anchors[n],tag(n,30),tag(n,35)):
            # The 25% starting paths already have archived matched tests. Use the original scale for this sweep.
            if k=='179X':
                old=priorQ.pressureN
                x=load(file(old,c,k,'single'));m=load(old/f'{c}-{k}-single-minutes.npz')
            else:
                x,j,m=replayN(c,k,spec(k),inner,sc='single')
                persist(stepcheck,c,k,'single',x,j,m)
            base=basic(c,B,'single')[0]
            assert sum(m['minutes'])==2723100
            vals=metric(x,base,0,N)
            groups,overall=downside(x,m)
            index=int(overall.argmax())
            mx=max(groups,key=lambda v:groups[v][index])
            seq=pair.sheet(dict(x,nav=x['nav'][cut:]),1.5)['fixed']
            data.append(dict(key=k,cost=c,stage=mx,day=dates[cut+index],hits=sum(overall>=1.),pressure=max(overall),heavy=sum(seq>=1.),**vals))
    save(stepcheck,'delay-'+c,data)
def run():
    if check(stepcheck):return
    refs=[pathN(tag(n,j))for n in range(3)for j in (30,35)]
    assert all(check(p) for p in refs)
    freeze(stepcheck,'183-delay',[*refs,priorQ.pressureN],dict(tag='初始两档预警',details='补充原倍率同延迟一期压力定位，三母版与30%、35%两档，不参与锁定。',controls=anchors,ids={j:diag(j)for j in [tag(n,l)for n in range(3)for l in (30,35)]}))
    try:
        with ProcessPoolExecutor(2) as pool:list(pool.map(run_cost,costs))
        end(stepcheck,'压力峰值与日历回撤分开。',selected='none')
    except Exception as e:failed(stepcheck,e);raise
if __name__=='__main__':run()
