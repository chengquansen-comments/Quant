"""WX23B. Forecast unconditioned downside, upside and book losses. Historical outer walks only."""
from .z8_wx23_energy_r2 import *
def protoB23():
    p=read_json(pre23/'protocol.json')
    p.update(strategy_id='Z8.WX23B-walk',strategy_version='1.0.0',data_visibility=dict(source=verified(pre23),code=digest(Path(__file__))))
    p['parameters'].update(inference='主窗每个起点的四组增量对短基准及训练均值比较。误差为预测分仓净对数贡献和真实结果之差的平方，按一万倍放大前的原单位保存。非负量预测截零，二元结果截至0至1。对误差改善量分阶段按连续63、126起点移动块抽样，不跨断点；剔除年度与不重叠贡献块中的最大1或3块。块按每段首个可见日起每63个起点成组，尾块保留。126和252对齐只评价有足够完整起点的连续区间。')
    return p
def forecast23(X,Y,ts,tr,cols):
    target=Y[tr];u=target.mean(0)
    if not cols:return np.broadcast_to(u,(len(ts),len(u))).copy()
    a=X[tr][:,cols];b=X[ts][:,cols]
    m=a.mean(0);s=a.std(0).clip(min=1.e-9)
    a=((a-m)/s).clip(-4,4);b=((b-m)/s).clip(-4,4)
    b-=a.mean(0);a-=a.mean(0)
    beta=np.linalg.solve(a.T@a+.2*len(tr)*np.eye(len(cols)),a.T@(target-u))
    out=b@beta+u
    out[:,[0,1,2,5]]=out[:,[0,1,2,5]].clip(min=0)
    out[:,6:]=out[:,6:].clip(0,1)
    return out
def walk23(z,q,c,folds):
    L,H,d,asset,mode=specs23[q];a=z['x'+str(q)];y=z['y'+str(q)]
    out=np.full((len(sets23),*y.shape),np.nan);ix=np.arange(len(y))
    valid=(ix>=126)&~((ix<982)&(ix+H+d>982))
    for t in range(504,len(y),126):
        tr=ix[valid&(ix+H+d<t)&(ix>=t-504 if mode=='rolling'else True)]
        ts=ix[valid&(ix>=t)&(ix<t+126)]
        if not len(ts):continue
        assert tr[-1]+H+d<ts[0] and np.isfinite(y[tr]).all()
        folds.append(dict(cost=c,q=q,start=tr[0],last=tr[-1],mature=tr[-1]+H+d,cut=t,test=ts[0],end=ts[-1],train=len(tr),n=len(ts)))
        for m,cols in enumerate(sets23.values()):out[m,ts]=forecast23(a,y,ts,tr,cols)
    return out
def block23(t):
    return np.cumsum(np.r_[0,np.diff(t)>1])
def ci23(t,delt,B):
    groups=block23(t);rng=np.random.default_rng(230126)
    sims=np.zeros((4000,delt.shape[1]))
    for u in np.unique(groups):
        v=delt[groups==u];n=len(v)
        if n<B:return None
        full,tail=divmod(n,B);prefix0=np.cumsum(np.vstack([np.zeros((1,v.shape[1])),v]),0)
        ix=rng.integers(0,n-B+1,size=(4000,full))
        sims+=(prefix0[ix+B]-prefix0[ix]).sum(1)
        if tail:
            ids=rng.integers(0,n-tail+1,size=4000)
            sims+=prefix0[ids+tail]-prefix0[ids]
    return np.quantile(sims/len(t),[.025,.975],axis=0)
def run():
    test23.mkdir(exist_ok=True);freeze(test23,protoB23());print('sealed',flush=True)
    scores=[];folds=[];interval=[];roll=[];withdraw=[];paths=[];groups=[]
    for c in cost:
        z=dict(np.load(pre23/(c+'.npz')));ds=np.load(base22/(c+'.npz'))['dates'];save={}
        for q,(L,H,d,asset,mode)in enumerate(specs23):
            pred=walk23(z,q,c,folds);save['p'+str(q)]=pred;y=z['y'+str(q)]
            eligible=np.flatnonzero(np.isfinite(pred[0,:,0]))
            for ph,l,r in spans:
                ix=eligible[(eligible>=l)&(eligible+H+d<=r)]
                for apart in [0,1]:
                    t=disjoint(ix,H) if apart else ix
                    obs=y[t];a=pred[:,t];loss=(a-obs)**2;mse=loss.mean(1)
                    for k,nm in enumerate(sets23):
                        tag=dict(cost=c,q=q,phase=ph,apart=apart,model=nm,n=len(t),start=ds[t[0]],last=ds[t[-1]])
                        scores.append(dict(**tag,**dict(zip(ynames23,mse[k])),avgLoss=obs[:,0].mean(),avgUp=obs[:,2].mean(),
                            improvement=1-mse[k,0]/mse[1,0],bookBetter=1-mse[k,1]/mse[1,1],betterMean=1-mse[k,0]/mse[0,0],
                            upBetter=1-mse[k,2]/mse[1,2],endBetter=1-mse[k,3]/mse[1,3],
                            auc=auc(obs[:,6],a[k,:,6]),accountAuc=auc(obs[:,7],a[k,:,7])))
                        if apart or q!=0 or k<2:continue
                        delta=loss[1]-loss[k]
                        for h in [63,126]:
                            bounds=ci23(t,delta,h)
                            if bounds is None:continue
                            for j,nv in enumerate(ynames23):
                                interval.append(dict(**tag,metric=nv,block=h,delta=delta[:,j].mean(),lo=bounds[0,j],hi=bounds[1,j],
                                  relLo=bounds[0,j]/mse[1,j],relHi=bounds[1,j]/mse[1,j]))
                        if nm!='joint':continue
                        seg=block23(t)
                        for h in [126,252]:
                            for anchor in ['start','end']:
                                blocks=[]
                                for u in np.unique(seg):
                                    it=np.flatnonzero(seg==u);n=len(it)//h
                                    if n:blocks.extend((it[:n*h]if anchor=='start'else it[-n*h:]).reshape(n,h))
                                v=np.array([delta[j].mean(0)for j in blocks])
                                if len(v):roll.append(dict(**tag,window=h,anchor=anchor,count=len(v),wins=sum(v[:,0]>0),book=sum(v[:,1]>0),fraction=mean(v[:,0]>0)))
                        years=np.array([d0[:4]for d0 in ds[t]]);clusters=np.zeros(len(t),int)
                        for u in np.unique(seg):
                            ids=np.flatnonzero(seg==u);clusters[ids]=u*1000+np.arange(len(ids))//63
                        a0=np.unique(clusters);tot=np.array([delta[clusters==u,0].sum()for u in a0]);order=a0[np.argsort(-tot,kind='stable')]
                        for u in a0:
                            it=t[clusters==u]
                            groups.append(dict(**tag,group=u,startDate=ds[it[0]],endDate=ds[it[-1]],days=len(it),impact=delta[clusters==u,0].sum()))
                        for name,mask in [('year'+yr,years!=yr)for yr in np.unique(years)]+[('best'+str(v0),~np.isin(clusters,order[:v0]))for v0 in [1,3]]:
                            if not mask.any():continue
                            changes=delta[mask].mean(0)/loss[1,mask].mean(0)
                            withdraw.append(dict(**tag,omit=name,left=mask.sum(),relative=changes[0],book=changes[1],up=changes[2]))
                        if ph=='all':
                            for j,i in enumerate(t):
                                paths.append(dict(cost=c,i=i,signal=ds[i],origin=ds[i+d],endDate=ds[i+d+H],phase=phase_name(i),observed=obs[j,0],base=a[1,j,0],full=a[k,j,0],up=obs[j,2],jointEnd=obs[j,4],delta=delta[j,0]))
        store(test23/(c+'.npz'),**save)
    for n,b in [('scores',scores),('folds',folds),('bounds',interval),('rolling',roll),('omit',withdraw),('daily',paths),('groups',groups)]:rowsave(test23,n+'.csv',b)
    finish(test23,dict(scores=len(scores),folds=len(folds),forward=0));print(verified(test23))
if __name__=='__main__':run()
