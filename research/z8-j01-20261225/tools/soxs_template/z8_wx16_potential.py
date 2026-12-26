"""WX16. Bilateral opportunity, adverse excursion, and repair outcomes. No trading rules."""
from .z8_wx15_cycles import *
from .z8_wx14_lead_r2 import auc
from . import z8_wx15_cycles as turns
models=['mean','trend','cycle','potential','full']
windows=[5,21,63]
def features(z,m,n,k):
    x=z[m+'D'][:n]
    q=np.zeros((n,15))
    for i in range(126,n):
        r=np.diff(x[i-126:i+1]);p=x[i-125:i+1]
        s5,s21,s63=[max(r[-w:].std(ddof=1),1.e-9)for w in [5,21,63]]
        amp=lambda w:r[-w:].sum()/max(abs(r[-w:]).sum(),1.e-9)
        polarity=lambda v:(np.linalg.norm(v.clip(min=0))-np.linalg.norm(v.clip(max=0)))/max(np.linalg.norm(v),1.e-9)
        # Previous extrema are descriptive capacity proxies, not known future barriers.
        q[i]=[r[-5:].sum(),r[-21:].sum(),r[-63:].sum(),s21,s63,
            (p[-63:].max()-p[-1])/(s63*np.sqrt(63)),(p[-1]-p[-63:].min())/(s63*np.sqrt(63)),
            (p.max()-p[-1])/(s63*np.sqrt(126)),(p[-1]-p.min())/(s63*np.sqrt(126)),
            np.log(s63/s5),np.log(s63/s21),amp(5),amp(21),polarity(r[-21:]),polarity(r[-5:])-polarity(r[-10:-5])]
    b=q[:,:5]
    state=np.column_stack([np.c_[a[:,0],np.log1p(a[:,1]),a[:,2],a[:,3]]for a in [z[m+t+str(k)][:n]for t in periods]])
    return dict(mean=b[:,:0],trend=b,cycle=np.c_[b,state],potential=q,full=np.c_[q,state]),q
def response(y,h):
    scale=np.lib.stride_tricks.sliding_window_view(y,h+1)
    r=np.expm1(scale-scale[:,0,None])
    return np.column_stack((r.max(1),-r.min(1),r[:,-1],(r[:,-1]>0).astype(float)))
def forecast(x,y,train,ts):
    mu=x[train].mean(0);sd=np.maximum(x[train].std(0),1.e-8)
    a=(x[train]-mu)/sd;b=(x[ts]-mu)/sd
    m=y[train].mean(0)
    if a.shape[1]:
        w=np.linalg.solve(a.T@a+len(a)*.1*np.eye(a.shape[1]),a.T@(y[train]-m))
        out=m+b@w
    else:out=np.tile(m,(len(ts),1))
    out[:,:2]=out[:,:2].clip(min=0.);out[:,3]=out[:,3].clip(0,1)
    return out
def evaluate(t,y,estimate,bench):
    if not len(t):return dict(n=0)
    target=y[t];pred=estimate[t];ref=bench[t]
    loss=(pred-target)**2;old=(ref-target)**2
    result=dict(n=len(t),nup=int(sum(target[:,3])),positive=target[:,3].mean(),actual=target[:,2].mean(),auc=auc(target[:,3],pred[:,3]),brier=loss[:,3].mean(),
        mse=loss[:,:2].sum(1).mean(),combined=1-loss[:,:2].sum()/old[:,:2].sum(),better_prob=old[:,3].mean()-loss[:,3].mean())
    for j,l in enumerate(['up','down','end','prob']):
        result.update({l+'_est':pred[:,j].mean(),l+'_obs':target[:,j].mean(),l+'_mae':abs(pred[:,j]-target[:,j]).mean(),l+'_improve':1-loss[:,j].sum()/max(old[:,j].sum(),1.e-12)})
    return result
def disjoint(t,h):
    held=[]
    for i in t:
        if not held or i-held[-1]>=h:held.append(i)
    return np.asarray(held,int)
def run():
    power.mkdir(exist_ok=True)
    p=read_json(cycle/'protocol.json')
    p.update(strategy_id='Z8.WX16-potential',variants={f'Z8.WX16-{q}@1.0.0':q for q in models},controls=['mean','trend'],data_visibility=dict(parent=verified(cycle),code=digest(Path(__file__)),legacy=verified(study)))
    p['parameters'].update(horizons=windows,primary='双核心合成21期，分仓与固定三币平行。原始市场，上行空间=起点到未来最高的涨幅，下行空间=起点到最低的跌幅，起点纳入。修复延续主标签为第21期收盘高于确认时收盘，另检验中途未再破前低。回测之外不读取未来标签。',models='历史均值、趋势波动基准、加入各周期方向及年龄和进展、加入势能代理、两者联合。基准用5/21/63期对数动量和21/63期波动；势能存量代理用63/126区间上下距离、5/21相对63的压缩。动能为有向净变化，转化效率为净变化/绝对变化总和，另用上下行均方根不平衡和短期变化。所有市场同一模型。双向剩余空间分开估计，预测值仅诊断。',timing='前126期只做预热。自504期起每126期更新，扩展训练另比最近504期。仅允许已于测试起点之前走完的标签，不跨982期。各市场分别标准化，按样本数乘0.1的固定岭惩罚。方向概率截断至0至1，空间下限0。前一模型不因结果调整。',checks='五个模型全部保留，日线转强事件与全时点、每组不重叠、两阶段、两种训练和三种尺度。双向均方差相对趋势基准，方向Brier和AUC。63/126个共同日成块复抽5000次，种子151617。时间维度整体同步抽样，不把重叠21期视为独立证据。')
    p['scoring']='联合模型相比趋势基准须双向误差、Brier下降，AUC上升；两段与滚动不反转，失效反例和区块区间分列。修复事件不足只作描述。周期增量也比势能单独、势能增量也比周期单独。含事后标签，只作研究，无独立前瞻。'
    freeze(power,p)
    z=dict(np.load(cycle/'states.npz'));ds=z['ds'];n=len(ds)
    fold=[];scores=[];forecasts=[];epis=[];grp=[];bands=[];store0={};feat0=[]
    for m in targets:
        x=z[m+'D']
        for k in ks:
            banks,f=features(z,m,n,k)
            if k==2.:
                for h0 in [504,982,1133]:
                    cols=features(z,m,h0,k)[0]
                    for name in models:np.testing.assert_array_equal(cols[name],banks[name][:h0])
                for i in range(126,n):
                    feat0.append(dict(market=m,i=i,day=ds[i],up_room=f[i,5],down_room=f[i,6],compression=f[i,10],momentum=f[i,1],efficiency=f[i,12],polarity=f[i,13],change=f[i,14]))
            direction=z[m+'D'+str(k)][:,0]
            birth=np.r_[False,(direction[1:]==1)&(direction[:-1]==-1)]
            W=z[m+'W'+str(k)][:,0];M=z[m+'M'+str(k)][:,0]
            for h in (windows if k==2. else [21]):
                y=response(x,h)
                eligible=np.ones(len(y),bool);eligible[:126]=False;eligible[982-h+1:982]=False
                for length in [0,504]:
                    pred=np.full((5,n,4),np.nan)
                    for left in range(504,n,126):
                        future=np.arange(left,min(n,left+126))
                        train=np.flatnonzero(eligible&(np.arange(len(y))+h<left))
                        if length:train=train[train>=max(126,left-h-length)]
                        assert len(train)>150 and train[-1]+h<left
                        fold.append(dict(market=m,k=k,h=h,train=length,n=len(train),first=ds[train[0]],last=ds[train[-1]],visible=ds[train[-1]+h],start=ds[left],end=ds[future[-1]]))
                        for j,name in enumerate(models):pred[j,future]=forecast(banks[name],y,train,future)
                    valid=eligible&(np.arange(len(y))>=504)
                    used=np.flatnonzero(valid)
                    if k==2.:
                        store0[f'{m}_{h}_{length}']=pred
                        if h==21 and not length:
                            for i in range(504,n):
                                ok=i<len(valid)and valid[i]
                                row=dict(market=m,i=i,day=ds[i],phase=phase_name(i),truth=int(ok),turn=int(birth[i]),week=int(W[i]),month=int(M[i]))
                                for j,label in enumerate(['up','down','ret','positive']):
                                    for u,nm in enumerate(models):row[nm+'_'+label]=pred[u,i,j]
                                    row[label]=y[i,j]if ok else None
                                forecasts.append(row)
                    for ph,l,r in spans:
                        ix=used[(used>=l)&(used+h<=r)]
                        for event in ['every','repair']:
                            ids0=ix if event=='every'else ix[birth[ix]]
                            for apart,keys in [(0,ids0),(1,disjoint(ids0,h))]:
                                for j,name in enumerate(models):
                                    scores.append(dict(market=m,h=h,k=k,train=length,phase=ph,scope=event,apart=apart,model=name,**evaluate(keys,y,pred[j],pred[1])))
                        if h==21 and k==2.:
                            t=ix[birth[ix]]
                            for j in (1,4):
                                good=pred[j,t,3]>.5
                                for high in (0,1):
                                    s=t[good==high];grp.append(dict(market=m,phase=ph,train=length,model=models[j],above=high,**evaluate(s,y,pred[j],pred[1])))
                    if k==2. and h==21:
                        # Keep a common 21-session clock for all metrics, including days discarded at the seam.
                        truth=y[504:];mask=valid[504:];N=len(mask)
                        rng=np.random.default_rng(151617)
                        for block in [63,126]:
                            B=(N+block-1)//block;start=rng.integers(0,N-block+1,(5000,B));lengths=np.full(B,block);lengths[-1]=N-block*(B-1)
                            def boot(v):
                                c=np.r_[0.,np.cumsum(np.where(mask,v,0.))]
                                return (c[start+lengths]-c[start]).sum(1)
                            cnt=boot(np.ones(N));e=(pred[:,504:len(y),:]-truth)**2
                            for j,b in [(2,1),(3,1),(4,1),(4,2),(4,3),(4,0)]:
                                for col in ['space','prob']:
                                    a0=e[:,:,:2].sum(2)if col=='space'else e[:,:,3]
                                    result=boot(a0[b]-a0[j])/cnt
                                    bands.append(dict(market=m,train=length,block=block,model=models[j],base=models[b],target=col,
                                        delta=np.mean((a0[b]-a0[j])[mask]),lo=np.quantile(result,.025),hi=np.quantile(result,.975),positive=np.mean(result>0)))
                    if not length:
                        for i in np.flatnonzero(eligible&birth[:len(y)]):
                            intact=bool(min(x[i:i+h+1])>=z[m+'D'+str(k)][i,4]-1.e-12)
                            epis.append(dict(market=m,i=i,k=k,day=ds[i],h=h,phase=phase_name(i),outcome=ds[i+h],week=int(W[i]),month=int(M[i]),
                              ret=y[i,2],positive=int(y[i,3]),up=y[i,0],down=y[i,1],unbroken=int(intact),persistent=int(intact and y[i,3]),test=int(i>=504),
                              pred=pred[4,i,3]if i>=504 else None,base=pred[1,i,3]if i>=504 else None))
    for name,seq in [('folds',fold),('metrics',scores),('estimates',forecasts),('turns',epis),('reliability',grp),('blocks',bands),('features',feat0)]:rowsave(power,name+'.csv',seq)
    store(power/'estimates.npz',dates=ds,**store0)
    finish(power,dict(rows=len(scores),estimates=len(forecasts),forward=0));print(verified(power))
if __name__=='__main__':run()
