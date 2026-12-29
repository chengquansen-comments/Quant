"""未新增交易。比较直接增仓的扣费差与原年度滚动目标风险。"""
import numpy as np,pandas as pd
from pathlib import Path
import argparse
def stats(main,extra,dst):
    d=pd.read_csv(main/'nav.csv',float_precision='round_trip')
    add=pd.read_csv(extra/'nav.csv',float_precision='round_trip')
    panel=pd.read_csv(Path(__file__).resolve().parent/'parent/engine/data/etf_prices.csv',float_precision='round_trip')
    assert (d.date==add.date).all()
    close=panel.close_BIL.values[-len(d)-1:]
    rf=close[1:]/close[:-1]-1.
    n=len(d)
    tm=((pd.Timestamp(d.date.iloc[-1])-pd.Timestamp(d.date.iloc[0])).days+1)/365.2425
    weights=[];growth=[]
    def r(v):return v.values/np.r_[1.e5,v.values[:-1]]-1.
    def compound(v):return np.expm1(np.log1p(v).sum()/tm)
    def scale(v,s):
        if v.std()<=s:return v,1.
        lo=0.;hi=1.
        for j in range(55):
            u=.5*(lo+hi)
            if (rf+u*(v-rf)).std()>s:hi=u
            else:lo=u
        return rf+lo*(v-rf),lo
    def bootstrap(arr):
        rng=np.random.default_rng(3103)
        ln=np.minimum(63,n-np.arange(0,n,63))
        index=rng.integers(n,size=(10000,len(ln)))
        c=np.r_[0.,np.log1p(np.tile(arr,2)).cumsum()]
        return np.expm1((c[index+ln]-c[index]).sum(axis=1)/tm)
    for k,ref in [('H','H-ROLL'),('M','M-ROLL'),('OLD','WALK')]:
        for m in ['FILL','GATE']:
            name=k+'-'+m
            test=r(add[name])
            for b in dict.fromkeys([ref,'WALK']):
                v=r(d[b])
                common=min(v.std(),test.std());h,f1=scale(test,common);u,f2=scale(v,common)
                dist=bootstrap(test)-bootstrap(v);lo,hi=np.quantile(dist,[.025,.975])
                weights.append(dict(key=name,ref=b,cagr=compound(test),ref_cagr=compound(v),delta=compound(test)-compound(v),lo=lo,hi=hi,positive=(dist>0).mean(),
                    vol_matched=common*np.sqrt(252*n/(n-1)),scale=f1,ref_scale=f2,scaled_delta=compound(h)-compound(u)))
                for yr in d.date.str[:4].unique():
                    mask=(d.date.str[:4]==yr).values
                    q=np.log1p(test)-np.log1p(v)
                    growth.append(dict(key=name,ref=b,year=yr,log_gain=q[mask].sum(),ex_wealth=np.expm1(q[~mask].sum())))
    pd.DataFrame(weights).to_csv(dst/'direct_pairs.csv',index=False)
    pd.DataFrame(growth).to_csv(dst/'direct_years.csv',index=False)
if __name__=='__main__':
    root=Path(__file__).resolve().parent
    c=argparse.ArgumentParser()
    c.add_argument('--out',type=Path,default=root/'evidence')
    c.add_argument('--direct',type=Path,default=root/'direct')
    q=c.parse_args()
    stats(q.out,q.direct,q.direct)

