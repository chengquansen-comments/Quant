"""Post-comparison risk matching. Fit the higher-volatility side downward only."""
from .z8_mtc_reverse import *
V=Y/'06-volatility'
def realized(x,l=0,r=N):
    nav=x['nav'][l:r+1]
    return float(np.std(nav[1:]/nav[:-1]-1,ddof=1)*np.sqrt(252))
def workerV(c):
    steps=[];out=[]
    for k,b in pairs.items():
        x=view(c,k);y=view(c,b)
        active,ref=(k,b)if realized(x)>=realized(y)else (b,k)
        target=realized(view(c,ref));high=view(c,active)
        factor=1.075;best=(abs(realized(high)-target),factor,high)
        for n in range(1,5):
            if best[0]<=.0015:break
            factor=min(1.075,factor*target/realized(high))
            assert 0<factor<=1.075
            high=rebuild(c,active,scale=factor)[0]
            achieved=realized(high)
            steps.append(dict(cost=c,key=k,ref=b,shrunk=active,step=n,scale=factor,target=target,achieved=achieved,gap=abs(achieved-target)))
            if abs(achieved-target)<best[0]:best=(abs(achieved-target),factor,high)
        gap,scale0,high=best
        if active==k:x=high
        else:y=high
        h.store(V/f'match-{c}-{k}.npz',nav=x['nav'],ref=y['nav'],cal=x['cal'],refcal=y['cal'],rows=x['rows'],other=y['rows'])
        for ph in ('full','pre','post'):
            l,r=spans[ph]
            s0,s1=a.stat(x,y,l,r),a.stat(y,y,l,r)
            vx,vy=realized(x,l,r),realized(y,l,r)
            out.append(dict(key=k,cost=c,ref=b,factor=scale0,shrunk=active,vol=vx,otherVol=vy,gap=abs(vx-vy),matched=int(abs(vx-vy)<=.0015),
                draw=s0['dd'],baseDraw=s1['dd'],sortino=s0['sortino'],baseSortino=s1['sortino'],**compare(x,y,ph)))
        print(c,k,'volatility',factor,gap,flush=True)
    tab(V/f'match-{c}.csv',out);tab(V/f'steps-{c}.csv',steps)
def runV():
    valid(P);valid(U)
    seal(V,'MS119-120-realized-vol',[P,U],dict(method='见到名义匹配与实现波动并不一致后追加的归因。仅缩小年化波动较高的一侧，用共同期净收益样本标准差乘根号252，按目标波动比率乘当前双核基础倍率，最多四次，容许偏差0.15个百分点。按成交及全部成本重算。只取最接近的比例，不以收益选参数。全窗同一倍率分段揭示，非事前可知。'),names)
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(workerV,COST))
        done(V,posthoc=True)
    except Exception as exc:fail(V,exc);raise
if __name__=='__main__':runV()
