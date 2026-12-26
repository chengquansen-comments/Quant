"""Daily loss rate and time-to-exit estimates. Only sealed J01 traces train the public shadow model."""
from .z8_wx11_exits import *
from . import z8_wx11_exits as ex,z8_jf21_efficiency as source21
estimate=R/'z8-wx11-speed_20261226'
kinds=['cut_lot','clear']
models=['fixed','speed','time','joint']
levels=[.90,.85,.95]
def train(orders,t,opened,vel,cut,clock,ds,exclude):
    # For a long-lived instruction, leave even its existence in the past sample unknown until its outcome closes.
    n=len(ds)-1
    H=np.full((n,2),24.);info=[]
    pred=np.full((n,2,4,3,4),np.nan)
    usable=[]
    for j,kind in enumerate(kinds):
        z=[r for r in orders if r['kind']==kind and r['asset']not in exclude]
        I=np.array([int(r['i'])for r in z]);J=np.array([coins.index(r['asset'])for r in z])
        E=np.array([int(r['last'])for r in z]);dur=np.array([float(r['hours']) if r['status']=='done'else 72. for r in z])
        dur=np.clip(dur,0.,72.);loss=np.array([float(r['rate'])for r in z]);err=loss.copy()
        o=opened[I];vv=vel[I,J];assert np.all(vv>0)
        for i in range(n):
            elig=(E<t[i])&(t[I]+7*1440<t[i])&(I>=i-252)
            before=(E<t[i])&(t[I]+7*1440<t[i])
            # Pool matched calendar classes and shrink small samples towards one day.
            m=elig&(o==opened[i])
            if m.any():H[i,j]=(dur[m].sum()+10.*24.)/(m.sum()+10.)
            root=np.sqrt(H[i,j]/24.)
            # Quantiles of realized adverse excursion / contemporaneous ex-ante exposure.
            if len(np.unique(I[before]))>=20:
                risk=loss[before];h=np.sqrt(H[I[before],j]/24.)
                Q=np.quantile(np.column_stack([risk,risk/vv[before],risk/h,risk/(h*vv[before])]),levels,axis=0).T
                scales=np.stack([np.ones(4),vel[i],np.full(4,root),root*vel[i]])
                pred[i,j]=Q[:,:,None]*scales[:,None,:]
            info.append(dict(day=ds[i],i=i,kind=kind,universe='noH'if exclude else 'actual',open=int(opened[i]),h=H[i,j],recent=int(m.sum()),n=int(before.sum()),dates=len(np.unique(I[before])),last_end=int(max(E[before]))if before.any()else -1,cut=int(t[i])))
        for a,r in enumerate(z):
            i=I[a];jj=J[a];q=pred[i,j,:,0,jj]
            if not np.all(np.isfinite(q)):continue
            usable.append(dict(i=i,day=ds[i],phase=r['phase'],asset=r['asset'],kind=kind,status=r['status'],open=int(o[a]),hours=float(r['hours']),forecast_h=H[i,j],loss=float(loss[a]),actual=float(r['adverse']),time_to_low=float(r['loss_time']),early=float(r['first_risk']),down_rms=vv[a],**dict(zip(models,q))))
    return pred,H,info,usable
failed_speed=estimate
estimate=R/'z8-wx11-speed-r2_20261226'
def run():
    if not (failed_speed/'failed_run.json').exists():base.write_frozen(failed_speed/'failed_run.json',dict(protocol_sha256=digest(failed_speed/'protocol.json'),error='特征输出列与速度模型预测列重名。仅改输出列名，冻结预测及评分不变。'))
    estimate.mkdir(exist_ok=True)
    p=read_json(exitroot/'protocol.json')
    p.update(strategy_id='Z8.WX11-speed-r2',data_visibility=dict(previous=digest(failed_speed/'failed_run.json'),ledger=verified(exitroot),prices=verified(source21.study),script=digest(Path(__file__))))
    p['parameters'].update(forecast='正式J01已发生模拟请求为只读影子样本，主压分开。四币统一。速度为当前可见5日与21日下行对数收益均方的等权均值开根号。历史等待由过去252共同期同一类型、同一日程（24小时内有无开盘段）任务估算，最长72小时，撤回保守记72小时，10个24小时先验样本收缩。只用起点至少早7自然日且实际结果在决策前已经结束的样本。至少20个已有独立起点日才计算。纯历史90分位、速度、等待时间平方根、两者乘积四种尺度；以当时预计尺度标准化历史最大不利变动，取逐期扩展经验分位，再还原今日条件。85及95为敏感性。不得以实际未来退出时间计算自变量。虚拟无HYPE移除相关历史样本。')
    p['scoring']='以最大不利损失的90%分位损失函数、突破率、预测时间绝对误差进行事前因果时序评价；另列两阶段与同日平均。按可用样本比较，不作独立前瞻。'
    freeze(estimate,p)
    ds,tapes=source21.raw()
    vel=np.zeros((len(ds)-1,4));seen=np.full(vel.shape,'',dtype='U10')
    for j,(days,v,idx) in enumerate(tapes[:4]):
        a=982 if j==3 else 0
        down=np.diff(v).clip(max=0)**2
        for i in range(a,len(ds)-1):
            h=idx[i]
            seen[i,j]=days[h]
            assert h>=21 and days[h]<=ds[i]
            vel[i,j]=np.sqrt((np.mean(down[h-5:h])+np.mean(down[h-21:h]))*.5)
    # Numerical floor only for historical windows without a single negative return.
    vel=np.maximum(vel,1.e-6);vel[:982,3]=np.nan
    cl=read_json(R/'z8-embed-tape_20261224'/'clock.json');clock=cl['terms']
    t=np.array([s[0]for s in clock]);opened=np.array([s[1]<s[2]<s[1]+1440 for s in clock])
    cut=ds[:-1];assert len(t)==len(ds)-1
    all0=data(exitroot,'episodes');predictions=[];schedule=[];stats=[]
    for c in cost:
        orders=[r for r in all0 if r['key']=='J01'and r['case']=='normal'and r['cost']==c]
        for exclude in [[],['HYPE']]:
            pred,H,info,rows=train(orders,t,opened,vel,cut,clock,ds,exclude)
            schedule.extend(dict(cost=c,**r)for r in info)
            store(estimate/(c+('-two'if exclude else '')+'.npz'),q=pred,hours=H,speed=vel,asof=seen,dates=ds,clock=t)
            if exclude:continue
            predictions.extend(dict(cost=c,**r)for r in rows)
            for kind in kinds:
                for ph,l,h in spans:
                    seq=[r for r in rows if r['kind']==kind and l<=r['i']<h]
                    u=np.array([r['i']for r in seq]);z=np.array([r['loss']for r in seq])
                    days,idx=np.unique(u,return_inverse=True)
                    def daily(x):return np.mean(np.bincount(idx,weights=x)/np.bincount(idx))
                    actual=np.array([min(72.,r['hours']) if r['status']=='done'else 72. for r in seq]);expected=np.array([r['forecast_h']for r in seq])
                    for model in models:
                        a=np.array([r[model]for r in seq]);e=z-a
                        stats.append(dict(cost=c,kind=kind,phase=ph,model=model,n=len(z),days=len(days),first=ds[min(u)],last=ds[max(u)],
                            actual90=np.quantile(z,.9),forecast=daily(a),breach=daily(e>0),score=daily(np.maximum(.9*e,-.1*e)),
                            hours=daily(actual),predict=daily(expected),h_mae=daily(abs(expected-actual)),day_mae=daily(abs(24.-actual))))
    rowsave(estimate,'schedule.csv',schedule);rowsave(estimate,'forecasts.csv',predictions);rowsave(estimate,'scores.csv',stats)
    finish(estimate,dict(events=len(predictions),forward=0));print(verified(estimate))
if __name__=='__main__':run()
