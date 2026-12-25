"""Fixed affected-sleeve exposure controls and counterfactual on the same historical intervals, not trade candidates."""
from .z8_j24_checks import cached
from .z8_j24_run import *
match=root.with_name('z8-j22-25-match_20261225')
def run():
    match.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    ids={k:k.split('@')[0]+'-fixed-risk@0.1.0'for k in primary}
    a=data(root,'metrics');z=dict(np.load(root/'paths.npz'));ds=z['dates'].tolist()
    idx={(q['cost'],q['key']):i for i,q in enumerate(a)if q['scenario']=='normal'}
    ratios={};want={}
    for c in cost:
        w=readw(home,c,'dyn25')[:-1]
        for k in primary:
            i,j=idx[c,k],idx[c,j1]
            def load(j):
                if k==primary[-1]:return z['intent'][j,:,2].mean()
                return ((1-z['reserve'][j,1:])*z['vratio'][j]*abs(w[:,4:]).sum(1)).mean()
            want[c,k]=load(i);ratios[c+'#'+k]=load(i)/load(j)
    p.update(strategy_id='Z8.J22-J25-fixed',variants=ids,scoring='原协议等V7敞口归因，按正常主压各自全窗名义匹配，含储备及351倍率。J25仅匹配SOL目标均值。恒定比例为事后对照，不纳入信号选优，复用成交与手续费。',parameters=dict(factors=ratios),data_visibility=dict(parent=verified(root),code=digest(Path(__file__))))
    freeze(match,p)
    boot(cached());r=[];paths=[]
    for c,k in product(cost,primary):
        i=idx[c,k];factor=ratios[c+'#'+k];t=du.control[c]['dyn25'][:-1]
        if k==primary[-1]:
            old=du.control[c][k]
            u=du.control[c]['dyn25'].copy();u[:,2]*=factor
            du.control[c][k]=u
            try:y=engine(c,k)
            finally:du.control[c][k]=old
            observed=np.mean([(1-m['reserve'])*m['cratio']*v[2]for m,v in zip(y.trace,u)])
        else:
            replay=locally(model.engine,realized_schedule=lambda *args:np.full(len(ds),factor))
            y=replay(c,j1)
            observed=np.mean([(1-m['reserve'])*m['vratio']*abs(v[4:]).sum()for m,v in zip(y.trace,t)])
        nav=y.nav;ca=y.calendar;u=gate.engine.nav_stats(nav,ds);v=gate.engine.nav_stats(z['nav'][i],ds)
        r.append(dict(key=k,cost=c,control=ids[k],factor=factor,target=want[c,k],actual=observed,gap=observed-want[c,k],constant_cagr=u['cagr'],constant_mdd=max(1-ca/np.maximum.accumulate(ca)),constant_calmar=u['calmar'],relative=z['nav'][i,-1]/nav[-1]-1,calmar_diff=v['calmar']-u['calmar']))
        paths.append(nav)
        print(c,k,factor,observed-want[c,k],flush=True)
    rowsave(match,'matched.csv',r);store(match/'nav.npz',nav=np.stack(paths),dates=ds)
    finish(match,dict(paths=len(r),forward=0));print(verified(match))
if __name__=='__main__':run()
