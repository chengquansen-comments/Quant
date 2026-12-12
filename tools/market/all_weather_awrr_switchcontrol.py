"""Post-hoc exposure-matched, Euler-constrained attribution controls."""
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd
from tools.market import all_weather_awrr_switchmix as a
from tools.market.all_weather_awrr_switchmix import O,h,dr,save,metrics,KEYS,W

def run(key):
    book,st=a.build(key)
    def project(t,desired):
        w=book[t].copy()
        left=w[5]/w[dr.EQ].sum()
        right=desired
        for i in range(36):
            q=right if i==0 else (left+right)/2
            w[dr.EQ]=book[t][dr.EQ].sum()*np.array([1.-q,q])
            if h.rc(t,w)[0]<=h.limit[t]+1.99e-9:
                if i==0:return q
                left=q
            else:right=q
        return left
    bounds={t:[project(t,0.),project(t,1.)] for t in book}
    goal=pd.read_csv(O/'replay.csv').query("key==@key and mode=='regular' and fee==10").iloc[0]
    lo,hi=0.,1.
    best=2.
    for i in range(12):
        q=(lo+hi)/2
        out={}
        changed=0
        for t,v in book.items():
            z=float(np.clip(q,*bounds[t]))
            w=v.copy()
            w[dr.EQ]=v[dr.EQ].sum()*np.array([1-z,z])
            assert h.rc(t,w)[0]<=h.limit[t]+2e-9
            changed+=int(abs(z-q)>1e-8)
            out[t]=w
        f,o,_,_=a.ledger(key,out,a.guard)
        stock=(f.w_SPY+f.w_QQQ).mean()
        err=f.w_QQQ.mean()/stock-goal.split
        if abs(err)<best:
            best=abs(err)
            result=dict(key=key,version='CAP-'+key+'@1.0.0',constant_request=q,clipped=changed,stock_gap=stock-goal.stock,
                qqq_gap=f.w_QQQ.mean()-goal.qqq,ratio_gap=err,fees=f.cost.sum(),
                **metrics.risk_metrics(metrics.returns(f),a.rf,a.span))
            path=f[['date','nav','w_SPY','w_QQQ']].assign(key=key)
        if abs(err)<1e-7:break
        if err>0:hi=q
        else:lo=q
    result['active_minus_control']=goal.cagr-result['cagr']
    return result,path
if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=4,initializer=a.init) as pool:
        rows,nav=zip(*pool.map(run,KEYS))
    save(O/'cap_controls.csv',pd.DataFrame(rows))
    save(O/'cap_daily.csv.gz',pd.concat(nav,ignore_index=True))
