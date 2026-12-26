"""JF22–23. Paired calendar blocks, omitted years & coins, expanding and rolling forecasts."""
from .z8_jf22_outcomes import *
from . import z8_jf22_outcomes as ev
pairs={'fire':(1,2),'metal':(-2,-1)}
def gap(a,b):
    return np.mean([r[0]for r in a.values()])-np.mean([r[0]for r in b.values()])if a and b else None
def omit(z,ds):
    res=[]
    for n,g in sizes0:
        cases=group(z,n,g,'strict',5)
        for ph,l,h in spans:
            for label,(a,b) in pairs.items():
                for kind,unit in [('full','')]+[('asset',v)for v in coins]+[('year',y)for y in sorted(set(d[:4]for d in ds[l:h]))]:
                    sel=[j for j in range(4)if kind!='asset' or assets[j]!=unit]
                    q=[r for r in cases if kind!='year'or (ds[r[1]][:4]!=unit and ds[r[1]+5][:4]!=unit)]
                    u,v=[bydate(q,t,l,h,sel)for t in (a,b)]
                    res.append(dict(test=label,phase=ph,n=n,g=g,drop=kind,unit=unit,left=len(u),right=len(v),gap=gap(u,v)))
    return res
def uncertainty(z):
    rng=np.random.default_rng(212223);rows=[]
    for n,g in [(21,5),(16,5),(26,5),(21,3),(21,7)]:
        cases=group(z,n,g,'strict',5)
        for ph,l,h in spans:
            for test,(a,b)in pairs.items():
                u,v=[bydate(cases,t,l,h,range(4))for t in (a,b)]
                vals=np.zeros((h-l,4))
                for j,q in enumerate((u,v)):
                    for i,x in q.items():vals[i-l,j]=x[0];vals[i-l,j+2]=1.
                for length in [63,126]:
                    N=h-l
                    pre=np.vstack((np.zeros(4),np.cumsum(np.concatenate([vals,vals[:length]]),axis=0)))
                    starts=rng.integers(0,N,(5000,int(np.ceil(N/length))))
                    ends=starts+length;ends[:,-1]-=starts.shape[1]*length-N
                    w=np.sum(pre[ends]-pre[starts],axis=1)
                    w=w[(w[:,2]>0)&(w[:,3]>0)]
                    d=w[:,0]/w[:,2]-w[:,1]/w[:,3]
                    rows.append(dict(test=test,phase=ph,n=n,g=g,block=length,valid=len(d),gap=gap(u,v),p025=np.quantile(d,.025),median=np.median(d),p975=np.quantile(d,.975),positive=(d>0).mean()))
    return rows
def forecasts(z,ds):
    log=z['log'];pred=[];summary=[];folds=[]
    F=lambda k:z[k+'_21_5']
    s=F('strict')
    base=np.stack([np.ones_like(log),F('mom'),F('breadth'),F('ma'),F('vol'),F('X'),F('dx'),F('du'),F('dd')],axis=2)
    plus=np.concatenate([base,F('E')[:,:,None],F('de')[:,:,None]],axis=2)
    full=np.concatenate([plus,*[(s==k)[:,:,None] for k in states]],axis=2)
    for prefix,ids in [('basket',np.arange(4)),('proxy',np.array([4]))]:
        for step in horizons:
            ix,t=np.where(np.isfinite(log[ids,:-step]))
            coin=ids[ix]
            keep=~((t<982)&(t+step>982))
            t,coin=t[keep],coin[keep]
            x=full[coin,t];y=log[coin,t+step]-log[coin,t];labels=s[coin,t].astype(int)
            weight=1./np.bincount(t)[t]
            assert np.isfinite(x).all()and np.isfinite(y).all()
            for train in [0,504]:
                allpred=np.full((len(t),3),np.nan)
                for k in range(504,len(ds)-step,126):
                    past=(t+step<k)&(t>=max(0,k-step-train) if train else t>=0)
                    nxt=(t>=k)&(t<k+126)
                    if not nxt.any():continue
                    assert t[past].max()+step<t[nxt].min()
                    w=np.sqrt(weight[past])
                    for j,width in enumerate([base.shape[2],plus.shape[2],full.shape[2]]):
                        a=x[past,:width]*w[:,None]
                        m,_,rank,_=np.linalg.lstsq(a,y[past]*w,rcond=None)
                        allpred[nxt,j]=x[nxt,:width]@m
                        folds.append(dict(scope=prefix,period=step,train=train,columns=width,rank=rank,first=ds[min(t[past])],observed=ds[max(t[past])+step],start=ds[min(t[nxt])],end=ds[max(t[nxt])],rows=int(past.sum())))
                ok=np.isfinite(allpred).all(1)
                assert np.array_equal(ok,t>=504)
                for ph,l,h in spans:
                    for flag,mask in [('all',ok),('signal',labels!=0),('fire',labels>0),('metal',labels<0)]:
                        u=ok&(t>=l)&(t+step<=h)&mask
                        if not u.any():continue
                        w=1./np.bincount(t[u])[t[u]]
                        mse=np.average((allpred[u]-y[u,None])**2,axis=0,weights=w)
                        summary.append(dict(scope=prefix,period=step,train=train,phase=ph,subset=flag,days=len(np.unique(t[u])),count=sum(u),base=mse[0],plus=mse[1],full=mse[2],
                            gain_eff=1-mse[1]/mse[0],gain_state=1-mse[2]/mse[1],gain=1-mse[2]/mse[0]))
                if step==5:
                    for i in np.flatnonzero(ok):
                        pred.append(dict(scope=prefix,train=train,asset=assets[coin[i]],day=ds[t[i]],end=ds[t[i]+step],state=labels[i],target=y[i],base=allpred[i,0],plus=allpred[i,1],full=allpred[i,2]))
    return summary,pred,folds
def run():
    proof.mkdir(exist_ok=True)
    p=read_json(study/'protocol.json')
    p.update(strategy_id='Z8.JF23-evidence',data_visibility=dict(parent=verified(study),events=verified(events),code=digest(Path(__file__))),
        inference='按共同日期重采样，同块内同时保留两种状态收益、计数和空日；循环块63与126期，5000次。逐年撤回去掉起点或终点在该年的样本。线性模型以同日标的总权重1拟合，重新按同日等权评分，主预测目标为5期对数价格变化。全样本、入选状态日与两类方向分列。V7代理单独拟合。')
    freeze(proof,p)
    z=arrays();ds=z['dates'].tolist()
    remove=omit(z,ds);bounds=uncertainty(z);summary,pred,folds=forecasts(z,ds)
    gates=[]
    records=jd.data(events,'summary')
    def get(ph,q):
        return next(r for r in records if r['scope']=='basket'and r['phase']==ph and r['state']==str(q)and r['n']=='21'and r['g']=='5'and r['mode']=='strict' and r['horizon']=='5')
    for test,(a,b)in pairs.items():
        def add(name,values):
            vals=list(values)
            gates.append(dict(test=test,gate=name,count=len(vals),wins=sum(v>0 for v in vals),min=min(vals),passed=all(v>0 for v in vals)))
        add('mean_median',(float(get('all',a)[k])-float(get('all',b)[k])for k in ['mean','median']))
        add('phases',(float(get(ph,a)['mean'])-float(get(ph,b)['mean']) for ph in ('pre','post')))
        base=[q for q in remove if q['test']==test and q['phase']=='all']
        add('neighbors',(q['gap']for q in base if q['drop']=='full'and(q['n'],q['g'])in [(16,5),(26,5),(21,3),(21,7)]))
        for kind in ['asset','year']:add(kind,(q['gap']for q in base if q['drop']==kind and q['n']==21 and q['g']==5))
        add('lower95',(q['p025']for q in bounds if q['test']==test and q['phase']=='all'and q['n']==21 and q['g']==5))
        add('incremental',(q['gain']for q in summary if q['scope']=='basket'and q['subset']==test and q['period']==5 and q['phase']!='all'))
    for name,rows in [('omissions',remove),('bootstrap',bounds),('walk',summary),('predictions',pred),('folds',folds),('gates',gates)]:rowsave(proof,name+'.csv',rows)
    finish(proof,dict(gates={test:bool(all(q['passed']for q in gates if q['test']==test))for test in pairs},forward=0));print(verified(proof))
if __name__=='__main__':run()
