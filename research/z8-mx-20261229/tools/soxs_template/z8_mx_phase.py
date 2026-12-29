"""Post hoc mean notional replay for each segment, never an executable tuning rule."""
from .z8_mx_challenge import *
from .z8_mx_audit import tab,Q
BANDS=HOME/'08-phase'
def one_cost(c):
    boot()
    paths={};rows=[]
    for ph in ['post','pre']:
        l,h=spans[ph]
        def gross(z):return z['rows'][l:h,3].mean()
        for b in ['R','B']:
            for k in mains:
                a=joint(c,k);y=joint(c,b)
                high,low,key=(a,y,k) if gross(a)>gross(y)else(y,a,b)
                factor=1.075;orig=high
                best=(abs(gross(high)-gross(low)),factor,high)
                attempts=[]
                for n in range(4):
                    if best[0]<=.001:break
                    gap=gross(high)-gross(low)
                    factor=float(min(1.075,factor*(1-gap/high['rows'][l:h,4:6].sum(1).mean())))
                    high=scaled(c,key,factor)
                    error=abs(gross(high)-gross(low))
                    attempts.append([factor,float(error)])
                    if error<best[0]:best=error,factor,high
                error,factor,z=best
                x,y=(z,low) if key==k else (low,z)
                sx,sy=metric(x,l,h),metric(y,l,h)
                name=f'{c}-{ph}-{k}-{b}'
                store(BANDS/(name+'.npz'),nav=x['nav'],ref=y['nav'],cal=x['cal'],refcal=y['cal'],rows=x['rows'],refrows=y['rows'])
                rows.append(dict(cost=c,phase=ph,key=k,ref=b,shrunk=key,factor=factor,gross=sx['gross'],other=sy['gross'],gap=error,
                         ok=int(error<=.001),relative=sx['multiple']/sy['multiple']-1,cm=sx['calmar'],refcm=sy['calmar'],diffCM=sx['calmar']-sy['calmar'],
                         dd=sx['dd'],refdd=sy['dd'],attempts=attempts))
                print(name,factor,error,flush=True)
    tab(BANDS/(c+'.csv'),rows)
def execute():
    checkcodes(Q)
    seal(BANDS,'split-match',dict(note='已见全窗和分段名义方向反转，补做07、10各自对R和JLR96分段重新成交。只缩高一侧，按目标分段校准常数，保留前序路径。分别回放不拼接。误差不超过账户0.1点，迭代上限4次，保留未达标项。仅归因。'),[P,Q,Y])
    with ProcessPoolExecutor(2)as pool:list(pool.map(one_cost,COST))
    sealend(BANDS,n=16)
if __name__=='__main__':
    try:execute()
    except Exception as e:fail(BANDS,e);raise
