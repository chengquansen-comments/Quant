"""JF30-32. Shared daily samples and strictly chronological paired forecasts."""
from .z8_jf29_forces_r2 import *
from collections import defaultdict
def open_data():
    with np.load(panel/'features.npz')as z:return dict(z)
def score(y,p,w):
    w=w/w.sum();err=np.sum(w*(p-y)**2)
    order=np.argsort(p);pred=p[order];target=y[order];weight=w[order]
    starts=np.r_[0,np.flatnonzero(np.diff(pred))+1]
    pos=np.add.reduceat(weight*target,starts);neg=np.add.reduceat(weight*(1.-target),starts)
    auc=(pos@(np.cumsum(neg)-.5*neg))/(pos.sum()*neg.sum()) if min(pos.sum(),neg.sum())>0 else None
    return dict(brier=err,auc=auc,hit=w@((p>=.5)==y),rate=w@y,forecast=w@p)
def balance(t):
    return 1./np.bincount(t)[t]
def sample(z,n,g,task,h):
    f=lambda name:z[f'{n}_{g}_'+name]
    raw=f(task);flag=raw==1
    j,t=np.where(flag)
    valid=(t+h<z['log'].shape[1])&~((t<982)&(t+h>982))
    j,t=j[valid],t[valid]
    sel=lambda name:f(name)[j,t]
    X=np.column_stack([sel(s)for s in ('momentum','recent','moving','rv','vol','breadth','bias','du','dd','E','de','rebound','draw','prior_fire','push','impulse')]+[sel('state')==s for s in states])
    extra=np.column_stack([sel(s)for s in ('fresh','removed','driver')]+[sel('fresh')*sel('driver'),sel('de')*sel('driver')])
    base=np.column_stack([X,extra])
    flow=np.column_stack([sel(s)for s in ('flow','flow_change','resist')])
    pack={'base':X,'update':base,'flow':np.column_stack([base,flow])}
    for q in ('','q'):
        part=np.column_stack([np.log(sel(q+'ratio')),sel(q+'progress'),sel(q+'turn'),sel(q+'load')])
        pack[q+'effort']=np.column_stack([base,part])
        pack[q+'full']=np.column_stack([base,part,flow])
    price=z['log'];ret=np.expm1(price[j,t+h]-price[j,t])
    low=np.zeros(len(t));high=low.copy();fail=low.copy()
    for k,(asset,i)in enumerate(zip(j,t)):
        name=coins[asset];v=z['daily'+name];idx=z['pos'+name]
        start,stop=idx[i],idx[i+h];path=v[start:stop+1]
        assert abs(path[0]-price[asset,i])<1.e-10 and abs(path[-1]-price[asset,i+h])<1.e-10
        low[k],high[k]=np.expm1([min(path)-path[0],max(path)-path[0]])
        fail[k]=int(min(path)<min(v[start-g:start+1]))
    target=(ret>0) if task=='fire' else (ret<0) if task=='fade' else ((ret>0)&(fail==0))
    first=np.zeros(len(t),bool);last=np.full(4,-1)
    for k,(a,i) in enumerate(zip(j,t)):
        if (i==0 or not flag[a,i-1]) and i>=last[a]:
            first[k]=True;last[a]=i+h
    assert all(np.isfinite(v).all()for v in pack.values())
    return dict(j=j,t=t,first=first,y=target.astype(float),ret=ret,low=low,high=high,fail=fail,**{x:sel(x)for x in ('state','driver','fresh','removed','ratio','progress','flow','recent','impulse','E','de')}),pack
def predict(a,pack,h,train,pen,used):
    t,y=a['t'],a['y'];out={k:np.full(len(t),np.nan)for k in used};folds=[]
    for k in range(504,1300,126):
        fit=(t+h<k)&(t>=max(0,k-h-train)if train else t>=0)
        test=(t>=k)&(t<k+126)
        if not test.any():continue
        assert t[fit].max()+h<t[test].min()and fit.sum()>30
        w=balance(t[fit]);w/=w.sum();mean=w@y[fit]
        folds.append(dict(start=k,through=int(t[fit].max()+h),first=int(t[fit].min()),last=int(t[test].max()),samples=int(fit.sum()),days=len(set(t[fit]))))
        for name in used:
            if name=='rate':
                out[name][test]=mean;continue
            x=pack[name][fit]
            center=w@x;scale=np.sqrt(w@((x-center)**2))
            scale[scale<1e-9]=1.
            x=(x-center)/scale
            coef=np.linalg.solve((x.T*w)@x+np.eye(x.shape[1])*pen,x.T@(w*(y[fit]-mean)))
            out[name][test]=np.clip(mean+((pack[name][test]-center)/scale)@coef,0.,1.)
    assert all(np.array_equal(np.isfinite(v),t>=504) for v in out.values())
    return out,folds
def run():
    trial.mkdir(exist_ok=True)
    p=read_json(panel/'protocol.json')
    p.update(strategy_id='Z8.JF30-32-validation',data_visibility=dict(parent=verified(panel),code=digest(Path(__file__)),labels=verified(f21.study)),
        predictors=dict(base='近期及窗口涨幅、均线差、波动、涨跌日比例、上下行偏向及变化、E与变化、反弹高度、距峰值、先前强势、标准化近期动量和效率及原四状态',update='加入新增与移出、主导标志及交互',effort='在update上加对数相对量、单位相对量的标准化净涨幅、单位量推进效率、量与E交互',flow='在update上加主动方向、主动方向变化、主动与价格效率偏差',full='合并effort与flow。q为近似名义成交额对照。'))
    freeze(trial,p);print('frozen',flush=True)
    z=open_data();ds=z['dates'].tolist();rr=[];sample_rows=[];folds=[];metadata=[];bank={}
    for (n,g),task in product(grids,tasks):
        primary=(n,g)==grids[0]
        for h in ([5,10,21]if primary else [tasks[task]]):
            a,pack=sample(z,n,g,task,h);t=a['t'];j=a['j']
            key=f'{task}_{n}_{g}_{h}'
            for col,v in a.items():bank[key+'_'+col]=v
            if primary and h==tasks[task]:
                for i in range(len(t)):
                    sample_rows.append(dict(task=task,asset=coins[j[i]],date=ds[t[i]],cut=z['cut'][j[i],t[i]],end=ds[t[i]+h],**{k:v[i]for k,v in a.items()}))
            configs=[(0,.05),(504,.05),(0,.02),(0,.10)]if primary and h==tasks[task]else [(0,.05)]
            for train,pen in configs:
                used=models+(['qeffort','qfull']if primary and h==tasks[task]and train==0 and pen==.05 else [])
                forecasts,trace=predict(a,pack,h,train,pen,used)
                label=key+'_'+str(train)+'_'+str(int(100*pen))
                folds.extend(dict(series=label,**r)for r in trace)
                for k,v in forecasts.items():bank[label+'_'+k]=v
                metadata.append(dict(series=label,task=task,n=n,g=g,h=h,train=train,pen=pen,models=','.join(used)))
                for ph,l,r in spans:
                    ok=(t>=max(504,l))&(t+h<=r)
                    subsets={'all':ok,'onset':ok&a['first']}
                    if task=='fire':subsets['typed']=ok&(a['state']>0)
                    if task=='bottom':subsets['resolved']=ok&((a['fail']>0)|(a['y']>0))
                    for subset,mask in subsets.items():
                        if not mask.any():continue
                        w=balance(t[mask])
                        for name,v in forecasts.items():
                            rr.append(dict(task=task,n=n,g=g,h=h,train=train,pen=pen,phase=ph,subset=subset,model=name,
                                rows=sum(mask),days=len(set(t[mask])),**score(a['y'][mask],v[mask],w)))
    for n,q in [('results',rr),('samples',sample_rows),('folds',folds),('design',metadata)]:rowsave(trial,n+'.csv',q)
    store(trial/'forecasts.npz',dates=ds,**bank);finish(trial,dict(folds=len(folds),count=len(rr),forward=0));print(verified(trial))
if __name__=='__main__':run()
