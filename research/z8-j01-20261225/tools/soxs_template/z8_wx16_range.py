"""Exploratory follow-up: distinguish future range, directional balance and realized price progress."""
from .z8_wx16_potential import *
broad=R/'z8-wx16-range_20261226'
def run():
    broad.mkdir(exist_ok=True)
    p=read_json(power/'protocol.json')
    p.update(strategy_id='Z8.WX16-range',data_visibility=dict(parent=verified(power),code=digest(Path(__file__))),
      variants={f'Z8.WX16R-{k}@1.0.0':k for k in ['unconditional','volatility','cycle','compression','trend','full']})
    p['parameters'].update(followup='已见联合模型失效后的诊断。只比较量级与方向。总空间为同期最高与最低的百分比距离之和，偏向为上行减下行占总空间，终点推进效率为净对数变动除累计绝对变动。历史均值与上轮趋势、联合预测为对照。用过去63期对数波动的平方根时间尺度估计总空间，按训练内均值校准。另按周月同强/同弱/分歧或21对63压缩是否为正，对归一空间与方向作无参数历史分组，不足则回退历史均值。')
    p['scoring']='仅检验预测。按首尾固定时间切分，对不同市场、两段和非重叠窗口分别报告；若尺度排序可以重复但误差未改善则不采纳为预算。预测正负不相互替换。事后诊断，不做反向交易。'
    freeze(broad,p)
    z=dict(np.load(cycle/'states.npz'));u=dict(np.load(power/'estimates.npz'));ds=z['ds']
    daily=[];scores=[];bounds=[];calibration=[];test=[]
    for market in targets:
        x=z[market+'D'];weekly=z[market+'W2.0'][:,0];monthly=z[market+'M2.0'][:,0]
        context=weekly+monthly
        rv=lambda w:np.r_[np.full(w,np.nan),np.lib.stride_tricks.sliding_window_view(np.diff(x),w).std(1,ddof=1)]
        v=rv(63);short=rv(21);tight=short<v
        for horizon,length in product(windows,[0,504]):
            old0=u[f'{market}_{horizon}_{length}'];N=len(ds)-horizon
            y=response(x,horizon);amount=y[:,0]+y[:,1];tilt=(y[:,0]-y[:,1])/amount
            inc=np.lib.stride_tricks.sliding_window_view(np.diff(x),horizon)
            eff=np.sum(inc,1)/abs(inc).sum(1)
            sig=v[:N]*np.sqrt(horizon)
            use=(np.arange(N)>=126)&~((np.arange(N)<982)&(np.arange(N)+horizon>982))
            assert np.all(amount>0)
            forecast=np.full((6,N,3),np.nan);tier=np.zeros(N,int)
            for l in range(504,N,126):
                sel=np.flatnonzero(use&(np.arange(N)+horizon<l))
                if length:sel=sel[sel>=l-horizon-length]
                assert sel[-1]+horizon<l
                pred=np.arange(l,min(l+126,N))
                mid=np.median(v[sel])
                tier[pred]=np.where(v[pred]>mid,1,-1)
                neutral=[amount[sel].mean(),tilt[sel].mean(),eff[sel].mean()]
                scale=amount[sel].mean()/sig[sel].mean()
                forecast[0,pred]=neutral
                forecast[1,pred]=neutral;forecast[1,pred,0]=scale*sig[pred]
                for j,state in enumerate([context,tight],2):
                    forecast[j,pred]=forecast[1,pred]
                    for val in np.unique(state[sel]):
                        t=sel[state[sel]==val];a=pred[state[pred]==val]
                        if len(t)<horizon:continue
                        forecast[j,a,0]=amount[t].mean()/sig[t].mean()*sig[a]
                        forecast[j,a,1]=tilt[t].mean();forecast[j,a,2]=eff[t].mean()
                for j,h in [(4,1),(5,4)]:
                    f=old0[h,pred,:2]
                    forecast[j,pred,0]=f.sum(1)
                    forecast[j,pred,1]=(f[:,0]-f[:,1])/f.sum(1).clip(min=1.e-9)
            truth=np.column_stack([amount,tilt,eff])
            valid=use&(np.arange(N)>=504)
            for phase,l,h in spans:
                index=np.flatnonzero(valid&(np.arange(N)>=l)&(np.arange(N)+horizon<=h))
                for non,t in [(0,index),(1,disjoint(index,horizon))]:
                    meta=dict(market=market,phase=phase,h=horizon,train=length,non=non)
                    for feat,s in [('vol',tier),('tight',tight),('context',context)]:
                        for row in np.unique(s[t]):
                            i=t[s[t]==row]
                            calibration.append(dict(**meta,feature=feat,level=int(row),n=len(i),up=y[i,0].mean(),down=y[i,1].mean(),amplitude=amount[i].mean(),
                               tilt=tilt[i].mean(),efficiency=eff[i].mean(),return_mean=y[i,2].mean(),success=y[i,3].mean(),vol=v[i].mean()))
                    for j,key in enumerate(['mean','vol','context','tight','trend','full']):
                        for k,name in enumerate(['range','tilt','efficiency']):
                            if k==2 and j>=4:continue
                            err=forecast[j,t,k]-truth[t,k];ref=forecast[0,t,k]-truth[t,k]
                            scores.append(dict(**meta,model=key,objective=name,n=len(t),mae=abs(err).mean(),mse=(err**2).mean(),improve=1-err@err/max(ref@ref,1.e-12)))
            if horizon==21 and not length:
                for i in np.flatnonzero(valid):
                    daily.append(dict(market=market,day=ds[i],i=i,vol=v[i],compression=int(tight[i]),point=int(tier[i]),estimate=forecast[1,i,0],
                        mean=forecast[0,i,0],actual=amount[i],up=y[i,0],down=y[i,1],tilt=tilt[i],eff=eff[i]))
                rng=np.random.default_rng(1602);v0=valid[504:];n=len(v0)
                for b in [63,126]:
                    d=(n+b-1)//b;I=rng.integers(0,n-b+1,(5000,d));w=np.full(d,b);w[-1]=n-b*(d-1)
                    def draw(a):
                        s=np.r_[0.,np.cumsum(np.where(v0,a[504:],0.))]
                        return (s[I+w]-s[I]).sum(1)
                    high=draw(tier==1);low=draw(tier==-1)
                    for kind,k in [('range',0),('tilt',1),('efficiency',2)]:
                        a=truth[:,k];v1=draw(a*(tier==1))/high.clip(min=1)-draw(a*(tier==-1))/low.clip(min=1)
                        v1=v1[(high>0)&(low>0)]
                        bounds.append(dict(market=market,block=b,name=kind,valid=len(v1),lo=np.quantile(v1,.025),hi=np.quantile(v1,.975),positive=np.mean(v1>0)))
    for name,seq in [('metrics',scores),('bands',bounds),('groups',calibration),('observed',daily)]:rowsave(broad,name+'.csv',seq)
    finish(broad,dict(metrics=len(scores),forward=0));print(verified(broad))
if __name__=='__main__':run()
