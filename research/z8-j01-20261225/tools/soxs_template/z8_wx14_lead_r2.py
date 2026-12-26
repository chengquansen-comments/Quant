"""Time-ordered incremental test of dependence vs observable trend, dispersion and breadth."""
from .z8_wx13_market import *
predict=R/'z8-wx14-lead_20261226'
def auc(y,p):
    ix=np.argsort(p,kind='stable')
    v=p[ix];a=y[ix];i=np.flatnonzero(np.r_[True,np.diff(v)>0]);w=np.diff(np.r_[i,len(p)])
    pos=np.add.reduceat(a,i);neg=w-pos
    return float(pos@(neg.cumsum()-.5*neg)/(pos.sum()*neg.sum()))if min(pos.sum(),neg.sum())else None
def score(x,y,start,stop,eligible,window,days,at,hor):
    ix=np.arange(start);ix=ix[eligible[:start]&(at[:start]+hor<at[start])]
    if window:ix=ix[-window:]
    assert max(at[ix])+hor<at[start]
    a=x[ix];b=x[start:stop];mean=a.mean(0);std=np.maximum(a.std(0),1.e-8)
    a=(a-mean)/std;b=(b-mean)/std
    target=y[ix]
    weights=np.linalg.solve(a.T@a+np.eye(a.shape[1])*.05*len(a),a.T@(target-target.mean()))
    return np.clip(target.mean()+b@weights,0,1),dict(n=len(ix),last=days[at[ix[-1]]+hor],test=days[at[start]])
failed_lead=predict
predict=R/'z8-wx14-lead-r2_20261226'
def run():
    failure=failed_lead/'failed_run.json'
    if not failure.exists():base.write_frozen(failure,dict(protocol_sha256=digest(failed_lead/'protocol.json'),error='预测表中下行特征和预测结果列重名，改列名后重建，相同模型、日期及判据。'))
    predict.mkdir(exist_ok=True)
    p=read_json(market/'protocol.json')
    p.update(strategy_id='Z8.WX14-lead-r2',data_visibility=dict(previous=digest(failure),parent=verified(market),code=digest(Path(__file__))))
    p['parameters'].update(rule='首504共同收盘训练，自此每126期扩展及最近504期更新。标签为未来1或5个原生完整日内至少一次同步下跌，标签必须在测试窗口开始前完全已知。跨入篮边界目标和末端不计。只按日决策，不使用当日跌幅预测当日危机。共同风控特征为市场过去1/5/21日动量、21日与63日波动率、63日回撤、当日超跌宽度、入篮数。再加21日两两相关及其相对63日变化、负半轴余弦和变化。标准化岭线性概率，按样本数乘0.05惩罚。比较原时序和去HYPE，按63和126共同期块复抽5000次，长预测期补不重叠结果。')
    p['scoring']='仅看研究增量，同时要求两阶段和扩展滚动Brier均下降、AUC提高，区块重抽改善区间不跨零；不改变已冻结风险策略。'
    freeze(predict,p)
    z=dict(np.load(market/'matrix.npz'));r=z['r'];days=z['days'];ds=z['ds'];at=z['at'];scores=[];fold=[];paths=[]
    for basket in ['actual','three']:
        x=[];y=[];rank=[]
        for i,t in enumerate(at):
            n=3 if i<982 or basket=='three'else 4
            w=r[t-62:t+1,:n]
            ret=w.mean(1);c=np.cumsum(np.r_[0.,ret])
            rho,down=[off(z[col][i,1,:n,:n])for col in ['rho','down']]
            x.append([ret[-1],ret[-5:].sum(),ret[-21:].sum(),ret[-21:].std(),ret.std(),c[-1]-max(c),
                (-w[-1]>=r[t-63:t,:n].std(0,ddof=1)).mean(),n,rho,rho-off(z['rho'][i,3,:n,:n]),down,down-off(z['down'][i,3,:n,:n])])
            rank.append([t,rho,down])
        x=np.array(x)
        for horizon in [1,5]:
            y=np.zeros(len(ds));valid=np.zeros(len(ds),bool)
            for i,t in enumerate(at):
                n=3 if i<982 or basket=='three'else 4
                if t+horizon>=len(days) or (i<982 and t+horizon>=at[982]):continue
                if i and t==at[i-1]:continue
                valid[i]=True
                y[i]=any(sum(-r[h,:n]>=np.std(r[h-63:h,:n],0,ddof=1))*3>=2*n for h in range(t+1,t+horizon+1))
            for window in [0,504]:
                est=np.zeros((len(ds),4));labels=['base','pearson','down','both']
                for i in range(504,len(ds),126):
                    h=min(i+126,len(ds))
                    for j,cols in enumerate([list(range(8)),list(range(10)),[*range(8),10,11],list(range(12))]):
                        v,q=score(x[:,cols],y,i,h,valid,window,days,at,horizon)
                        est[i:h,j]=v
                    fold.append(dict(basket=basket,horizon=horizon,train=window,**q))
                for i in np.flatnonzero(valid&(np.arange(len(ds))>=504)):
                    paths.append(dict(basket=basket,horizon=horizon,train=window,signal=ds[i],cut=days[at[i]],i=i,y=int(y[i]),rho=x[i,8],co_down=x[i,10],**dict(zip(labels,est[i]))))
                for ph,l,h in spans:
                    use=np.flatnonzero(valid&(np.arange(len(ds))>=max(l,504))&(np.arange(len(ds))<h))
                    for non in ([0,1]if horizon>1 else [0]):
                        ix=use
                        if non:
                            keep=[]
                            for i in use:
                                if not keep or at[i]>=at[keep[-1]]+horizon:keep.append(i)
                            ix=np.array(keep)
                        vals=y[ix];bs=(est[ix]-vals[:,None])**2
                        for j,nm in enumerate(labels):
                            row=dict(basket=basket,phase=ph,train=window,horizon=horizon,apart=non,model=nm,n=len(ix),hits=int(vals.sum()),brier=bs[:,j].mean(),improvement=(bs[:,0]-bs[:,j]).mean(),auc=auc(vals,est[ix,j]))
                            if not non:
                                for w in [63,126]:
                                    rng=np.random.default_rng(1314);n=len(ix);b=(n+w-1)//w
                                    starts=rng.integers(0,n-w+1,(5000,b));width=np.full(b,w);width[-1]=n-w*(b-1)
                                    d=np.r_[0.,(bs[:,0]-bs[:,j]).cumsum()]
                                    s=(d[starts+width]-d[starts]).sum(1)/n
                                    row.update({f'low{w}':np.quantile(s,.05),f'high{w}':np.quantile(s,.95)})
                            scores.append(row)
    for tag,rr in [('folds',fold),('oos',paths),('scores',scores)]:rowsave(predict,tag+'.csv',rr)
    finish(predict,dict(oos=len(paths),forward=0));print(verified(predict))
if __name__=='__main__':run()
