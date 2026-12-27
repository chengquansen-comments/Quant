"""WX42/43/44. Nested forward tests of imbalance, propagation and redeployment capacity."""
from .z8_wx40_assets import *
from .z8_wx21_coverage_r2 import drawdowns
from .z8_wx35_decision import signprob,holm
P42=dest('wx42-forecast');Q43=dest('wx43-transfer');S44=dest('wx44-action');R44=dest('wx44-review')
models=['base','imbalance','transmit','potential','joint']
horizons=[5,21,63]
periods=[('pre',504,982),('post',982,1300)]
periods0=[('all',504,1300)]+periods
targets=['down','up','net']
def spec():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    return dict(strategy_id='Z8.WX42-44-forecast',strategy_version='1.0.0',baseline=j1,controls=[j1,'base'],
      variants={f'Z8.WX{u}-{v}-{h}@1.0.0':[v,h]for u,v in zip([42,42,43,44,44],models)for h in horizons},
      capital=size,costs=d.du.u.COST,windows=['2021-10-06','2023-10-09','2025-09-05','2026-12-10'],
      data_visibility=dict(source={s.name:verified(s)for s in [A,A25,study,dest('wx41-release')]},script=digest(Path(__file__))),
      parameters=dict(why='火旺后回吐、退出困难与防守滞后可能放大损失。短期力量和中长期方向同步可能把局部回调传到大周期。盈利留存、已回收资金和未占用的参考额度共同决定再次参与的潜力。若相对价格波动与敞口基准不能稳定减少预测误差或改善真实执行净值，否决独立指导能力。',
       support='预查第504期后主成本无/有HYPE，5/10/15/20%首次越线14/5/3/0和14/11/4/0。非重叠21期窗口22/15个。禁止用稀少事件拟合阈值。只用连续变量。事件标记用原有5、10、15、20%，预警前四分之一仅诊断。无新交易权限。',
       predictors='控制组含组合距高、三仓总名义、两核心和J01的5、21、63期动量与波动。WX42按核心加入21期净增、兑现、积压、收益、留存、计划净减以及火旺后留存不足、卖压未消、金迟。WX43按核心加入5、21、63期力量差、推进效率、快慢差、同步与跨仓共振。WX44为三仓已回收净流量代理与持有利润、第三仓占用、核心实际总名义相对一倍的缺口及短期再部署。都是诊断代理，严禁将低名义视为可下单现金。联合版取并集。',
       learning='第504期开始每126期扩窗，仅纳入t+h严格早于切点的标签，训练起点索引64。对数净值未来h期从决策收盘算最大下行、最大上行、末值变化。训练集内标准化，岭惩罚0.2按样本数缩放。主压各自的模拟J01影子状态，应用层两档平均分位差。前缀复算。已知历史外推，无独立前瞻。',
       diagnostic='两段从各自首末端按h不重叠取样，主比较21期首端。报告相对控制组MSE改善、相对历史均值及方向。正向单侧符号检验按同一日先平均双成本误差差，对4组×3个跨度×3项一次Holm。另按21期模型对10%首次穿越前2至5期、原峰值和所有可比日比较风险预警。逐次列示，跨段信号不借用。'),
      execution='纽约共同收盘与已结束UTC20日线后，使用已结算影子状态。小时不创造交易点。08时原报价及原调价，分钟仅用于模拟成交。三仓J01固定75000 U复合指数。V7日损益代理、第三仓开盘代理。',
      scoring='先检验相对基准的独立增量，两段主压都改善，首尾取样同向，校正后显著。另设预先指定的干预反证，不能靠收益倒选预测族。')
def features(o,c,x):
    n=len(x);gross=o[c+'gross'][:n]
    cols=[x-np.maximum.accumulate(x),gross]
    p=np.column_stack((o['px'][:n,:2],x))
    for h in horizons:
        v=np.lib.stride_tricks.sliding_window_view(np.diff(p,axis=0),h,axis=0)
        cols.extend([np.pad(a,((h,0),(0,0)))for a in [v.sum(-1),np.sqrt((v*v).sum(-1))]])
    raw=lambda h:o[c+str(h)][:n,:,:]
    a=raw(21);f=raw(5)
    cash,gap,wood,fire,keep,metal=[a[:,:2,i]for i in range(5,11)]
    im=np.column_stack([cash,gap,wood,fire,keep,metal,fire.clip(min=0)*(1-keep),gap*(1+wood.clip(min=0)),(-f[:,:2,8]).clip(min=0)*(-metal).clip(min=0)])
    u,v,w=[o['v'+str(h)][:n,:2,3:5]for h in horizons]
    tr=np.column_stack([z.reshape(n,-1)for z in [u,v,w,u-v,v-w,u*v,v*w,u[:,0]*u[:,1],(u-v)[:,0]*(u-v)[:,1]]])
    spare=(1-gross[:,:2].sum(1)).clip(0,1)
    cashflow=a[:,:,5].sum(1);retained=(fire.clip(min=0)*keep).sum(1)
    po=np.column_stack([spare,retained,cashflow,a[:,:,6].sum(1),gross[:,2],f[:,:,7].sum(1),spare*retained,
         cashflow*spare,spare*u[:,:,0].mean(1),retained*gross[:,:2].sum(1),cashflow*f[:,:,7].clip(min=0).sum(1)])
    b=np.column_stack(cols)
    return dict(zip(models,[b,np.c_[b,im],np.c_[b,tr],np.c_[b,po],np.c_[b,im,tr,po]]))
def predict(x,y,t,h,n):
    a=slice(64,t-h);v=x[a];r=y[a];avg=v.mean(0);sd=np.maximum(v.std(0),1.e-7)
    z=(v-avg)/sd;m=r.mean(0)
    coef=np.linalg.solve(z.T@z/len(v)+.2*np.eye(z.shape[1]),z.T@(r-m)/len(v))
    p=m+(x[t:n]-avg)/sd@coef
    ref=np.sort(m+z@coef,axis=0)
    rank=np.column_stack([np.searchsorted(ref[:,i],p[:,i],side='right')/len(z)for i in range(3)])
    return np.c_[p,rank,np.tile(m,(len(p),1))]
def forecast():
    P42.mkdir(exist_ok=True);freeze(P42,spec());print('sealed',flush=True)
    o=dict(np.load(A25/'state.npz'));ds=o['dates'];assert np.array_equal(ds,np.load(study/'clock.npz')['dates'])
    out=dict(ds=ds);logs=[]
    for c in cost:
        b=read(c,0);x=np.log(b['nav']/b['nav'][0]);np.testing.assert_allclose(x,o[c+'power'].sum(1),atol=1.e-10)
        f=features(o,c,x)
        for n in [505,983,1179]:
            g=features(o,c,x[:n])
            for key in models:np.testing.assert_allclose(f[key][:n],g[key],equal_nan=True)
        for h in horizons:
            w=np.lib.stride_tricks.sliding_window_view(x,h+1);w=w-w[:,0,None]
            y=np.c_[-w.min(1),w.max(1),w[:,-1]]
            out[c+str(h)]=y
            for key in models:
                z=np.full((1300,9),np.nan);a=f[key]
                for t in range(504,1300,126):
                    n=min(t+126,1300);z[t:n]=predict(a,y,t,h,n)
                    np.testing.assert_allclose(z[t],predict(a[:t+1],y[:t-h],t,h,t+1)[0],atol=1.e-10)
                    logs.append(dict(cost=c,model=key,h=h,cut=ds[t],first=ds[64],last=ds[t-h-1],mature=ds[t-1],end=ds[n],variables=a.shape[1],training=t-h-64))
                assert np.isfinite(z[504:]).all()
                out[c+str(h)+key]=z
    store(P42/'paths.npz',**out);rowsave(P42,'training.csv',logs);finish(P42,dict(forward=0,orders=False));print(verified(P42))
if __name__=='__main__':forecast()
