"""Exploratory: constant SOL multiplier chosen ex post for each comparison interval. Never trade the boundary."""
from .z8_j24_match import *
solcom=root.with_name('z8-j22-25-solcheck_20261225')
def run():
    solcom.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    a=data(root,'metrics');z=dict(np.load(root/'paths.npz'));ds=z['dates'].tolist()
    idx={(q['cost'],q['key']):i for i,q in enumerate(a)if q['scenario']=='normal'}
    k=primary[-1];plans={}
    for c in cost:
        i,j=idx[c,k],idx[c,j1]
        for tag,l,r in [('pre',0,982),('post',982,1300)]:
            ratio=z['intent'][i,l:r,2].mean()/z['intent'][j,l:r,2].mean()
            plans[c+'-'+tag]=float(ratio)
    p.update(strategy_id='Z8.J25-period-matched',variants={t:'Z8.J25-diagnostic-'+t+'@0.1.0'for t in ['pre','post']},
        scoring='观察后段SOL改善后追加归因，全年恒定乘同一系数，只在指定区间评价。两条完整路径均不在入篮日改变参数。用途仅为同仓位比较，不能选优或晋升。',parameters=plans,data_visibility=dict(source=verified(root),code=digest(Path(__file__))))
    freeze(solcom,p);boot(cached());rows=[];path=[]
    for c in cost:
        for tag,l,r in [('pre',0,982),('post',982,1300)]:
            coef=plans[c+'-'+tag];i=idx[c,k]
            old=du.control[c][k];raw=du.control[c]['dyn25'].copy();raw[:,2]*=coef
            du.control[c][k]=raw
            try:y=engine(c,k)
            finally:du.control[c][k]=old
            actual=np.array([(1-q['reserve'])*q['cratio']*w[2]for q,w in zip(y.trace,raw)])
            x=y.nav[l:r+1];v=z['nav'][i,l:r+1]
            ix=du.ctx[c,'funded'].ix
            t=y.calendar[ix[l]:ix[r]+1]
            rows.append(dict(cost=c,phase=tag,coef=coef,avg_fixed=actual[l:r].mean(),avg_j25=z['intent'][i,l:r,2].mean(),end=v[-1]/v[0]/(x[-1]/x[0])-1,fixed_dd=max(1.-t/np.maximum.accumulate(t)),fixed_cagr=gate.engine.nav_stats(x,ds[l:r+1])['cagr']))
            path.append(y.nav)
    rowsave(solcom,'matched.csv',rows);store(solcom/'nav.npz',nav=np.stack(path),dates=ds)
    finish(solcom,dict(paths=len(path),forward=0));print(verified(solcom))
if __name__=='__main__':run()
