"""WX19: does the state of a second sleeve improve true out-of-time *historical* prediction?"""
from .z8_wx19_relay import *
from . import z8_wx19_relay as paired
from .z8_wx14_lead_r2 import auc
from itertools import permutations
names19=['mean','own','prices','activity','all']
aims=['growth','earn','credit','upside','downside']
def past(x,h):return np.r_[np.zeros(h),x[h:]-x[:-h]]
def features(z,k,alt=False):
    n=len(z['ds'])
    proxy=(4 if k==0 else 3 if k==2 else 1)if alt else k
    x=pathmarket(z,proxy);dx=np.diff(x)
    vol=lambda h:np.r_[np.zeros(h),np.lib.stride_tricks.sliding_window_view(dx,h).std(1,ddof=1)]
    state=np.column_stack([market(z,proxy,tf)for tf in periods])
    high=np.r_[np.zeros(63),np.lib.stride_tricks.sliding_window_view(x,64).max(1)]
    market0=np.c_[past(x,5),past(x,21),past(x,63),vol(21),vol(63),x-high,state]
    s=z['power'][:,k];v=z['gross'][:,k];r=z['net'][:,k]/size
    faded=conditions(z,'D',k)['fade'][0].astype(float)
    # Water is measured as the amount actually released (V7 long-window proxy), not the saturated binary marker.
    water=z['Dv'][:,k,0]/size
    activity=np.c_[v,past(v,5),past(r,5),water,past(s,5),past(s,21),faded,z['D'][:,k,3],z['D'][:,k,4]]
    return market0,activity
def outcome(z,k):
    n=len(z['ds']);x=pathmarket(z,k)
    f=tuples(z['power'],21)[:,k]
    prices=np.lib.stride_tricks.sliding_window_view(x,22)
    step=np.expm1(prices-prices[:,0,None])
    return np.c_[(tuples(z['net'],5)[:,k]>1.e-8).astype(float),f>1.e-10,f,np.r_[step.max(1),np.zeros(21)],np.r_[-step.min(1),np.zeros(21)]]
def estimate0(A,Y,train,test):
    target=Y[train]
    mu=target.mean(0)
    if A.shape[1]==0:return np.tile(mu,(len(test),1))
    center=A[train].mean(0);sd=A[train].std(0,ddof=1)
    non=sd>1.e-8
    g=(A[:,non]-center[non])/sd[non]
    x=g[train]
    beta=np.linalg.solve(x.T@x+len(x)*.1*np.eye(x.shape[1]),x.T@(target-mu))
    pred=g[test]@beta+mu;pred[:,:2]=pred[:,:2].clip(0.,1.);pred[:,3:]=pred[:,3:].clip(min=0)
    return pred
def resample(diff,valid,w):
    # Keep dates and all cross-sleeve columns synchronized, including all gaps.
    N=len(diff);d=(N+w-1)//w
    rng=np.random.default_rng(1819)
    i=rng.integers(0,N-w+1,(3000,d));width=np.full(d,w);width[-1]=N-w*(d-1)
    def boot(x):
        c=np.r_[0.,np.cumsum(x)]
        return (c[i+width]-c[i]).sum(1)
    count=boot(valid)
    value=boot(np.where(valid,diff,0.))/count.clip(min=1)
    return np.quantile(value[count>0],[.025,.975])
def run():
    forecast.mkdir(exist_ok=True)
    p=read_json(relay/'protocol.json')
    p.update(strategy_id='Z8.WX19-power',variants={f'Z8.WX19P-{m}@1.0.0':m for m in names19},data_visibility=dict(parent=verified(relay),source=digest(Path(__file__)),states=verified(rolesdir)))
    p['parameters'].update(plan='首126期预热，504期开始，每126期以当时已结束21期结果更新。扩展与滚动最近504期；主压独立。实际篮子为主，改用始终三币及固定四资产的市场特征作敏感性，不改实际J01账户。时间不跨982。固定0.1样本量岭惩罚，概率限制0至1。冻结每个有向配对和模型，模型间不做收益择优。',
      inputs='已知均值、接收仓自身、加入来源仓市场价格状态、加入来源仓账户活动、全部。自身含5/21/63动量、21/63波动、距63高位和日周月方向；期末名义与5期变化、近5期净增和净回收金额、近5/21期贡献、火退土金状态。共同条件含当前压力、已用增强预留和可承接空间。对照含相同自身和共同信息。不把V7饱和的水布尔标志当作独立预测因子。',
      targets='未来5期是否净新增、21期是否正贡献及贡献大小，接收仓市场21期最大上行和下行。核对逐日、按目标跨度不重叠、两阶段、单个模型的二次误差、AUC与历史63/126期时间块。')
    p['scoring']='完整模型相对自身，增仓与贡献方向均须在主压、两阶段及两种训练下Brier改善且AUC上升，未来双向价格空间合计误差也不升。全窗主检验按时间块的改善下限大于零。不通过不转为配置规则。研究仅用历史外推，独立前瞻0。'
    freeze(forecast,p)
    checks0=[];history=[];folds=[];block=[];allp=[]
    for c in cost:
        z=dict(np.load(rolesdir/(c+'.npz')));z.update(dict(np.load(cycle/'states.npz')));z.update(dict(np.load(panel/'third.npz')))
        ds=z['ds'];n=len(ds);idx=np.arange(n)
        eligible=(idx>=126)&(idx+21<n)&~((idx<982)&(idx+21>982))
        for alt in [False,True]:
            mats=[features(z,k,alt)for k in range(3)]
            for j,k in pairs:
                fx,fy=mats[j];ox,oy=mats[k];Y=outcome(z,k)
                A=np.c_[ox,oy,z['pressure'],z['reserved'],z['room']]
                bank=[A[:,:0],A,np.c_[A,fx],np.c_[A,fy],np.c_[A,fx,fy]]
                for X in bank:assert np.isfinite(X[126:]).all()
                for win in [0,504]:
                    meta=dict(cost=c,source=sleeves[j],receiver=sleeves[k],train=win,alt=int(alt))
                    pred=np.zeros((5,len(ds),len(aims)))
                    for t in range(504,n-21,126):
                        sel=np.flatnonzero(eligible&(idx+21<t))
                        if win:sel=sel[-win:]
                        test=np.arange(t,min(n-21,t+126));assert sel[-1]+21<t
                        folds.append(dict(**meta,n=len(sel),first=ds[sel[0]],known=ds[sel[-1]+21],test=ds[t],end=ds[test[-1]]))
                        for m,x in enumerate(bank):pred[m,test]=estimate0(x,Y,sel,test)
                    use=eligible&(idx>=504)
                    err=(pred-Y)**2
                    if not alt and not win:
                        for i in np.flatnonzero(use):
                            allp.append(dict(**meta,i=i,day=ds[i],last=ds[i+21],**{t:Y[i,z0]for z0,t in enumerate(aims)},
                              **{model+'_'+t:pred[m,i,z0]for m,model in [(1,'own'),(4,'all')]for z0,t in enumerate(aims)}))
                        for q,tag in enumerate(['growth','earn','credit','space']):
                            diff=err[1,:,q]-err[4,:,q]if q!=3 else (err[1,:,3:]-err[4,:,3:]).sum(1)
                            for w in [63,126]:
                                lo,hi=resample(diff[504:-21],use[504:-21],w)
                                block.append(dict(**meta,metric=tag,n=use.sum(),block=w,lo=lo,hi=hi,delta=diff[use].mean()))
                    for ph,l,r in spans:
                        obs=np.flatnonzero(use&(idx>=l)&(idx+21<=r))
                        for non in [0,1]:
                            if alt and non:continue
                            section=disjoint(obs,21)if non else obs
                            for m,name in enumerate(names19):
                                if alt and m not in (1,4):continue
                                mse=err[m,section].mean(0);prior=err[1,section].mean(0)
                                record=dict(**meta,phase=ph,apart=non,model=name,n=len(section))
                                for q,tag in enumerate(aims):
                                    record[tag]=mse[q];record[tag+'_skill']=1-mse[q]/max(1.e-14,prior[q])
                                    if q<2:
                                        record[tag+'_auc']=auc(Y[section,q],pred[m,section,q])
                                record['space']=mse[3:].sum();record['space_skill']=1-mse[3:].sum()/prior[3:].sum()
                                history.append(record)
    for j,k in pairs:
        match=lambda v:v['source']==sleeves[j]and v['receiver']==sleeves[k]
        pool=[q for q in history if match(q)and not q['apart']and not q['alt']and q['model']=='all']
        def gated(label):
            for item in pool:
                ref=next(q for q in history if match(q)and q['model']=='own'and all(q[n]==item[n]for n in ['cost','phase','apart','alt','train']))
                if item[label+'_skill']<=0:return False
                if label in ['growth','earn']and (item[label+'_auc']is None or ref[label+'_auc']is None or item[label+'_auc']<=ref[label+'_auc']):return False
            return True
        booleans={name:int(gated(name))for name in ['growth','earn','space']}
        booleans['block']=int(all(q['lo']>0 for q in block if match(q)))
        checks0.append(dict(source=sleeves[j],receiver=sleeves[k],passed=int(all(booleans.values())),**booleans))
    for tag,seq in [('scores',history),('folds',folds),('blocks',block),('trace',allp),('verdict',checks0)]:
        rowsave(forecast,tag+'.csv',seq)
    finish(forecast,dict(count=len(history),forward=0));print(verified(forecast))
if __name__=='__main__':run()
