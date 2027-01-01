"""Eight execution environments for the alternate development leader. No changes to trading rules."""
from .z8_mua_line150 import *
firstAttempt=extra150
extra150=home/'16b-peak150'
def worker(job):
    c,sc,k=job
    metrics0=[];data=[]
    for mode in ['raw','risk']:
        level=scale(c,k,mode)
        if sc=='normal':
            x,m=book(c,k,mode),book(c,k,mode,True)
        else:
            x,m=sim(c,k,level,sc,True)
        info,p,h=j.checks.stress(x,m);j.checks.invariant(x)
        if sc=='single' and mode=='raw':
            alt=load(fp(home/'10-delay',c,k))
            np.testing.assert_allclose(alt['pressure'],p,atol=1.e-10,rtol=1.e-10)
            np.testing.assert_allclose(alt['nav'],x['nav'],atol=1.e-10,rtol=1.e-10)
        z.store(fp(extra150,c,k,sc+'-'+mode),nav=x['nav'],cal=x['cal'],rows=x['rows'],pressure=p,heavy=h,goal=x['goal'],core=x['core'],order=x['order'])
        for i,day in enumerate(dates[cut:-1]):
            data.append(dict(key=k,cost=c,case=sc,mode=mode,day=day,peak=p[i],heavy=h[i],equity=m['peak_equity'][i],pending=m['peak_pending'][i],first=m['peak_buy_first'][i],tie=m['peak_tie_first'][i]))
        for ph in ['actual','earlyClean','late','dual','post','native94','lateTwo']:
            l,r=phases[ph];v=slice(l-cut,r-cut)
            metrics0.append(dict(key=k,cost=c,case=sc,mode=mode,phase=ph,scale=level,maxPressure=max(p[v]),alert=sum(p[v]>=1.),exceed=sum(p[v]>line),heavy=max(h[v]),heavyAlert=sum(h[v]>=1.),heavyExceed=sum(h[v]>line),**a.metric(x,x,l,r)))
    csvout(extra150,c+'-'+sc+'-'+k,data)
    print('150',c,k,sc,flush=True)
    return metrics0
def run():
    if sealed(extra150):return
    assert sealed(rev) and sealed(home/'10-delay')
    k=primary()
    freeze(extra150,[rev,matched,home/'10-delay'],dict(retry='第一版峰值字段与净值前高日期同名，压力字段改为maxPressure。保留原路径设计和输入，输出与失败版独立保存。',original=digest(firstAttempt/'protocol.json'),review=version,scope=scope,selected=k,scenarios=scenes,costs=costs))
    try:
        with ProcessPoolExecutor(int(os.getenv('MUA_N','4')))as pool:
            rows=sum(pool.map(worker,[(c,sc,k)for sc in scenes for c in costs]),[])
        csvout(extra150,'comparison',rows);end(extra150,review=version,winner=k)
    except Exception:fail(extra150);raise
if __name__=='__main__':run()