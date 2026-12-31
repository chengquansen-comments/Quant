"""MS130 fixed precision check only. No reselection or changes to tolerance in main audit."""
from .z8_mte_proof import *
fine=home/'05b-precision'
def precision(c):
    rows=[]
    for k,b in [(lead(),'124E'),(lead(),'39S'),('124E','39S'),(lead(),'E')]:
        x,y=data(c,k),data(c,b)
        avg=lambda v:v['rows'][:,3].mean()
        high,low,tag=(x,y,k)if avg(x)>avg(y)else(y,x,b)
        src=high;scale=1.075;gap=avg(high)-avg(low);trials=[[scale,gap]]
        best=(gap,scale,high)
        for i in range(5):
            if best[0]<=.00010:break
            deriv=src['rows'][cut:,4:6].sum()/N/1.075
            if len(trials)>1:
                last,old=trials[-2]
                if abs(scale-last)>1.e-9:deriv=np.clip((gap-old)/(scale-last),.20,.90)
            scale=float(np.clip(scale-gap/deriv,.85,1.075))
            if any(abs(scale-t[0])<1.e-9 for t in trials):break
            if tag=='E':
                late=a.entry(a.settings())[1](c,'109b','normal',scale=scale)[0]
                high=z.engine9.splice(late,c)
            else:
                high=simulate(c,tag,cfg(tag),scale=scale)[0]
            gap=avg(high)-avg(low)
            trials.append([scale,gap])
            if abs(gap)<best[0]:best=(abs(gap),scale,high)
        err,q,v=best
        left,right=(v,low) if tag==k else (low,v)
        store_nav(fine,c,'fine-'+k+'-'+b,v)
        for ph in ('full','pre','post'):
            rows.append(compare(c,k,b,'fine',left,right,ph)|dict(scale=q,side=tag,attempts=trials,gap=err,matched=int(err<=.00010)))
        print(c,k,b,q,err,flush=True)
    save(fine,'fine-'+c,rows)
def main():
    if check(fine):return
    assert check(d4)and lead()=='129E'
    seal(fine,'130-precision',[plan,d4],dict(purpose='第五轮附加诊断。初始主档名义差为0.0932个百分点，已落入原0.10点容差。将容差收紧至0.01个百分点检查口径，不改变主检验、名次或门槛。按差值最小选倍率，不参考收益。',controls=['129E/124E','129E/39S','124E/39S','129E/正式MS109b'],max_updates=5,scale_bounds=[.85,1.075],slope_bounds=[.2,.9]),{lead():cfg(lead()),'124E':cfg('124E')})
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(precision,costs))
        finish(fine,selected=lead())
    except Exception as err:failed(fine,err);raise
if __name__=='__main__':main()
