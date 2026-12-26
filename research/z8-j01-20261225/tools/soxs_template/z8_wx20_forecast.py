"""WX20B. Expanding forecasts of entry paths. Comparable outcomes, no trading."""
from .z8_wx20_opportunities import *
core=list(range(4))
models=dict(mean=[],base=core,long=core+list(range(4,7)),squeeze=core+list(range(7,10)),effort=core+list(range(10,13)),repair=core+list(range(13,17)),birth=core+list(range(17,20)),full=list(range(20)))
extras=dict(volume=core+list(range(20,24)),flow=list(range(24)))
goals=[0,1,4,5,6,7]
def spec():
    p=read_json(source/'protocol.json')
    p.update(strategy_id='Z8.WX20B-forecast',data_visibility=dict(parent=verified(source),script=digest(Path(__file__))),
        variants={'Z8.WX20B-'+key+'@1.0.0':v for key,v in (models|extras).items()})
    p['parameters'].update(features=columns,water=['turnover','imbalance','impact','absorb'],response=[ynames[j] for j in goals],
      design='不拟合择时参数。主检验三市场同步，基准为训练均值及短动量+短长波动。每个时点同权，其内三类同权，类内每条可见的腿同权。全部模型只用训练样本均值方差，标准化裁至±4，截距不惩罚，固定岭惩罚0.20乘总权。前三项概率独立裁至0到1。第504个共同收盘起每126期扩窗重训，训练标签终点严格早于首次测试，跳过分段交叉。各模型同时估计六种结果。量价只在币内对照。',
      tests='主窗21期。另做5/63期、上下界宽度0.75/1.25、晚一期；固定三币和老四资产、分腿、逐类留出不参与训练、仅训练近504期反证。前后段按同一已冻结模型切片。非重叠按最早日期起每次至少相隔持有跨度。对主窗完整连续日差按63及126日移动块重采样4000次，先按日和市场加权，同日不得拆散。每个阶段分别抽样。预先冻结完整组为唯一主张，分组只用于归因，不选历史冠军。')
    p['scoring']='机会预测门槛，主窗完整组相对短动量和训练均值的有效上行、先下行两种Brier均须减少，终值风险单位均方误差不增，先上行AUC提升；对短动量的两项误差改善63及126块95%区间下界均大于0，两阶段、非重叠、固定篮子、延后再测同向。若不通过，不改J01配额。探索性组须独立复验，预测结果不等同策略收益。'
    return p
def weights(idx,leg):
    k=np.array(group)[leg];num=np.bincount(3*idx+k,minlength=3*(idx.max()+1)).reshape(-1,3)
    return 1./(num[idx,k]*(num[idx]>0).sum(1))
def fit(x,y,t,w,cols):
    w=w/w.sum();intercept=w@y
    if not cols:return np.broadcast_to(intercept,(len(t),y.shape[1])).copy()
    x=x[:,cols];t=t[:,cols];mu=w@x;sd=np.sqrt(w@((x-mu)**2)).clip(min=1.e-9)
    X=((x-mu)/sd).clip(-4,4);xx=((t-mu)/sd).clip(-4,4)
    mu2=w@X;X-=mu2;xx-=mu2
    G=X.T*w
    b=np.linalg.solve(G@X+.2*np.eye(len(cols)),G@(y-intercept))
    result=intercept+xx@b;result[:,:3]=result[:,:3].clip(0,1)
    return result
def predict(O,part,q,mode):
    h,d,k=variants20[q];y=O['y'+str(q)];sel=np.asarray(groups20[part])
    n=len(y);x=O['x'][:n,sel];y=y[:,sel][:,:,goals];md=models
    if part=='coin':
        x=np.concatenate([x,O['water'][:n]],2);md=md|extras
    valid=np.isfinite(x).all(2)&np.isfinite(y).all(2)
    out=np.full((len(md),*y.shape),np.nan);check=[]
    i,j=np.nonzero(valid);a=sel[j];cl=np.array(group)[a]
    for t in range(504,n,126):
        for z in (range(3)if mode=='leave'else [-1]):
            tr=(i+h+d<t)&(cl!=z)
            if mode=='recent':tr&=i>=t-504
            te=(i>=t)&(i<t+126)&((cl==z)if z>=0 else True)
            if not te.any():continue
            t0=i[tr];t1=i[te]
            assert t0.max()+h+d<t1.min()
            check.append(dict(part=part,q=q,mode=mode,exclude=z,cut=t,train_first=t0.min(),label_end=t0.max()+h+d,first=t1.min(),last=t1.max(),train_days=len(np.unique(t0)),test_days=len(np.unique(t1))))
            w=weights(t0,a[tr]);assert abs(w.sum()-len(np.unique(t0)))<1.e-6
            xs=x[t0,j[tr]];ys=y[t0,j[tr]];xt=x[t1,j[te]]
            for m,cols in enumerate(md.values()):out[m,t1,j[te]]=fit(xs,ys,xt,w,cols)
    return sel,y,out,list(md),check
def daily(t,w,x):
    return np.bincount(t,weights=w*x)[np.unique(t)]
def resample20(day,block):
    a=np.random.default_rng(20261226+block)
    n=len(day);step=min(n,block)
    # Use only contiguous observed stretches. No block bridges the HYPE gap.
    blocks=np.lib.stride_tricks.sliding_window_view(day,step)
    start=np.flatnonzero(blocks[:,-1]-blocks[:,0]==step-1)
    if len(start)==0:return None
    return (a.choice(start,size=(4000,(n+step-1)//step))[:,:,None]+np.arange(step)).reshape(4000,-1)[:,:n]
def intervals(day,x,L):
    e=resample20(day,L)
    if e is None:return [None,None]
    return np.quantile(x[e].mean(1),[.025,.975]).tolist()
def report(o,part,q,mode,scores,blocks,points,folds,archive):
    ids,y,out,md,check=predict(o,part,q,mode)
    folds.extend(check);h,d,k=variants20[q];main=part=='markets'and mode=='exp' and q==1
    if q==1:archive[part+'_'+mode]=out
    ii,jj=np.nonzero(np.isfinite(out[0,:,:,0]))
    for name,slots in [('pool',ids)]+([(universe[b],[b])for b in ids]if q==1 and mode=='exp'else []):
      for ph,l,r in spans:
        keep=np.isin(ids[jj],slots)&(ii>=l)&(ii+h+d<=r)
        if not keep.any():continue
        for apart in [0,1]:
            rows=keep if not apart else keep&np.isin(ii,disjoint(np.unique(ii[keep]),h))
            i=ii[rows];j=jj[rows];a=ids[j];w=weights(i,a);u=np.unique(i)
            obs=y[i,j];pr=out[:,i,j];loss=(pr-obs)**2
            mse=np.einsum('i,mij->mj',w/w.sum(),loss)
            for m,nm in enumerate(md):
                z=dict(q=q,part=part,mode=mode,target=name,phase=ph,apart=apart,model=nm,days=len(u),n=len(i),start=o['dates'][u[0]],last=o['dates'][u[-1]])
                getauc=lambda k:auc(obs[:,k],pr[m,:,k])
                scores.append(dict(**z,brier=mse[m,0],lower=mse[m,1],sign=mse[m,2],end=mse[m,3],high=mse[m,4],low=mse[m,5],auc=getauc(0),aucDown=getauc(1),baseRate=np.average(obs[:,0],weights=w),forecast=np.average(pr[m,:,0],weights=w)))
                if name!='pool'or apart or q!=1 or mode!='exp':continue
                if part in ['markets','coin'] and m>=2 and (ph=='all'or nm in ['full','volume','flow']):
                    for g in (0,1,3):
                        v=daily(i,w,loss[1,:,g]-loss[m,:,g])
                        for L in [63,126]:
                            b0,b1=intervals(u,v,L)
                            blocks.append(dict(**z,item=ynames[goals[g]],block=L,improvement=v.mean(),lo=b0,hi=b1))
                if main and ph=='all':
                    for t,bb,dd in zip(u,daily(i,w,loss[m,:,0]),daily(i,w,loss[m,:,1])):
                        points.append(dict(i=t,day=o['dates'][t],phase=phase_name(t),model=nm,brier=bb,lower=dd))
def run():
    test.mkdir(exist_ok=True);freeze(test,spec());print('sealed',flush=True)
    o=dict(np.load(source/'features.npz'));scores=[];blocks=[];points=[];folds=[];archive={}
    for part in groups20:
        for q in (range(len(variants20)) if part=='markets'else [1]):
            for mode in (['exp','recent','leave']if part in ['markets','legs']and q==1 else ['exp']):
                report(o,part,q,mode,scores,blocks,points,folds,archive)
    for name,a in [('scores',scores),('blocks',blocks),('points',points),('folds',folds)]:rowsave(test,name+'.csv',a)
    store(test/'predicted.npz',**archive)
    finish(test,dict(folds=len(folds),scores=len(scores),forward=0));print(verified(test))
if __name__=='__main__':run()
