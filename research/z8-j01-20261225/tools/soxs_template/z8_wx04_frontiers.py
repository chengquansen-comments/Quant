"""WX04. Role-level comparisons with explicit tradeoffs and shared event weights."""
from .z8_wx03_review_r2 import *
details=R/'z8-wx04-frontiers_20261226'
def underwater(z):
    hi=np.flatnonzero(z==np.maximum.accumulate(z))
    return int(max(np.diff(np.r_[hi,len(z)]))-1)
def archive(k):return k.startswith(('Z8.JH','Z8.J25-','Z8.J28-','Z8.J29-'))
def annual(v):return v[-1]/v[0]-1
def run():
    details.mkdir(exist_ok=True)
    p=read_json(report/'protocol.json')
    p.update(strategy_id='Z8.WX04-frontiers',data_visibility=dict(ledger=verified(folder),clock=verified(study),summary=verified(report),code=digest(Path(__file__))),
      scoring='看到汇总后增加的归因，不改原始指标。最长水下期按低于前高的连续日数，另留峰到峰间隔。按同日期同类订单较小请求量配对，比较下一收盘前减仓兑现；同一日期可能含不同币和不同仓位，不能推断报价算法改善。势能另报事后最大顺逆幅和非重叠核验。分角色以主压较差值构造二维有效前沿，各图独立。J25/28/29及JH仅作为旧研究，不纳入统一规则前沿。不涉及选优、晋级或执行。')
    freeze(details,p)
    Z=dict(np.load(folder/'detail.npz'));C=dict(np.load(study/'clock.npz'))
    ds=Z['dates'].tolist();D=np.array([(date.fromisoformat(v)-date.fromisoformat(ds[0])).days for v in ds])
    ix={(q['cost'],q['key']):int(q['i'])for q in data(folder,'index')}
    scores=data(report,'scores')
    trade={(r['cost'],r['key'],r['phase']):r for r in scores}
    details0=[];events=[];stale=[];samples=[];roles=[];decomp=[];calib=[]
    X=C['price'][2]
    signs=data(study,'repairs')
    for c,k in ix:
        i=ix[c,k];j=ix[c,j1];o=Z['order'][i];v=Z['nav'][i];ref=Z['nav'][j];b=Z['book'][i];w=Z['flow'][i];a=Z['inv'][i]
        tr=Z['trace'][i]
        for pos in np.flatnonzero(a[:,4]>1.e-6):
            stale.append(dict(cost=c,key=k,signal=ds[pos],day=ds[pos+1],remaining=a[pos,4],pending_signed=a[pos,5],next_stale=a[pos+1,4] if pos+1<len(a)else None,
                        **dict(zip(coins,Z['held'][i,pos]))))
        for sig in signs:
            if sig['asset']!='mix' or sig['fast']!='21':continue
            t=int(sig['index']);change=v[t:t+22]/v[t]-1
            events.append(dict(key=k,cost=c,day=ds[t],phase='pre'if t<982 else 'post',objective=sig['outcome'],market5=sig['early'],
                day5=change[5],day21=change[-1],low=min(change),high=max(change),giveback=max(change)-change[-1],
                buy_timely=ratio(w[t:t+5,0,0].sum(),o[t:t+5,0,0].sum()),excess=(v[t+5]/v[t])/(ref[t+5]/ref[t])-1))
        for ph,l,h in spans:
            sl=slice(l,h);z=trade[c,k,ph]
            stat=dict(z,under_days=underwater(Z['cal'][i,D[l]:D[h]+1]),old=int(archive(k)))
            anchor=Z['order'][j,sl,:,0];amount=o[sl,:,0];common=np.minimum(anchor,amount)
            # Reweight for common order days and action classes, not for the outcome.
            for label,cols in [('buy',[0]),('exit',[2]),('reduce',[1,2])]:
                cc=common[:,cols];rr=amount[:,cols];aa=anchor[:,cols]
                paired_a=ratio(np.sum(cc*w[sl][:,cols,0]/np.maximum(rr,1.e-12)),cc.sum())
                paired_b=ratio(np.sum(cc*Z['flow'][j,sl][:,cols,0]/np.maximum(aa,1.e-12)),cc.sum())
                stat.update({label+'_common':cc.sum()/aa.sum(),label+'_delta':paired_a-paired_b})
            g=b[sl,8]/size;r=Z['book'][j,sl,8]/size
            stat.update(pressure_days=sum(b[sl,22]>.85),stale_usd=stat['stale_peak']and float(stat['stale_peak'])*size)
            sell=amount[:,1:].sum(1);mix=(amount[:,0]>0)&(sell>0)
            stat['rotation_days']=mix.sum()
            stat['rotation_underfilled']=sum(w[sl][mix,1:,0].sum(1)<sell[mix]-1.e-7)
            stat['rotation_both']=sum((w[sl][mix,1:,0].sum(1)<sell[mix]-1.e-7)&(w[sl][mix,0,0]>0))
            stat['first_sell']=ratio(o[sl,1:,4].sum(),o[sl,1:,0].sum())
            # Per-phase synchronous cash, return components and concentration.
            total=b[sl,0];base=Z['book'][j,sl,0];delta=total-base
            amount0=b[sl,6:9];squared=((amount0/np.maximum(amount0.sum(1,keepdims=True),1.e-10))**2).sum(1)
            stat.update(hhi=squared[g>1.e-10].mean(),in_up=delta[base>0].sum(),in_down=delta[base<0].sum(),flat=delta[base==0].sum(),
                weakest=total[base<=np.quantile(base,.05)].mean()/size,first5_low=np.mean([min(v[t:t+6]/v[t]-1) for t in [int(x['index'])for x in signs if x['asset']=='mix' and x['fast']=='21' and l<=int(x['index'])and int(x['index'])+21<=h]]))
            details0.append(stat)
            for st0 in range(4):
                m=C['mix21'][sl]==st0;riskm=b[sl][m,22]
                decomp.append(dict(key=k,cost=c,phase=ph,stage=stages[st0],count=m.sum(),hhi=squared[m].mean(),lock=tr[sl][m,1].mean(),positive_add=delta[m&(base>0)].sum(),negative_add=delta[m&(base<0)].sum(),
                  room=tr[sl][m,0].mean(),pressure=np.quantile(riskm,.95),late=ratio((sell[m]-w[sl][m,1:,0].sum(1)).sum(),sell[m].sum())))
    for ph,l,h in spans:
        for stageid,name in enumerate(stages):
            t=np.arange(l,h-20)
            t=t[~((t<982)&(t+21>982))]
            for stride in [1,21]:
                ids=t[(t-l)%stride==0];ids=ids[C['mix21'][ids]==stageid]
                for series in ('index',j1,up):
                    y=np.exp(X)if series=='index'else Z['nav'][ix['main',series]]
                    path21=y[ids[:,None]+np.arange(22)]/y[ids,None]-1
                    if not len(ids):continue
                    samples.append(dict(phase=ph,stage=name,stride=stride,key=series,count=len(ids),mean=path21[:,-1].mean(),median=np.median(path21[:,-1]),
                        hit=np.mean(path21[:,-1]>0),q10=np.quantile(path21[:,-1],.1),q90=np.quantile(path21[:,-1],.9),
                        mfe=path21.max(1).mean(),mae=-path21.min(1).mean()))
    per={(q['cost'],q['key'],q['phase']):q for q in details0}
    keys=[k for c,k in ix if c=='main'and not archive(k)]
    for ph,l,h in spans:
        def worstcase(k,field,sign):
            return min(sign*float(per[c,k,ph][field])for c in cost)
        for element,f,g,a0,b0 in [('木','wood5','first5_low',1,1),('火','cagr','capture',1,1),('土','ulcer','under_days',-1,-1),('金','n15','n20',-1,-1),('水','reduce_timely','stale_peak',1,-1),('火金','cagr','n15',1,-1),('火土','cagr','ulcer',1,-1),('火水','cagr','reduce_timely',1,1)]:
            coords={k:(worstcase(k,f,a0),worstcase(k,g,b0))for k in keys}
            for k,(x,y)in coords.items():
                dominant=[v for v,(xx,yy) in coords.items() if xx>=x-1.e-10 and yy>=y-1.e-10 and (xx>x+1.e-10 or yy>y+1.e-10)]
                roles.append(dict(phase=ph,role=element,key=k,fieldX=f,fieldY=g,x=x*a0,y=y*b0,front=int(not dominant),dominated=len(dominant)))
    for k in (8,12,16):
        for ph,l,h in spans:
            a=[q for q in data(study,'potential')if int(q['k'])==k and q['valid']=='1'and l<=int(q['i'])<h]
            for stride in (1,21):
                q=[v for v in a if (int(v['i'])-max(504,l))%stride==0]
                for axis in ('up','down'):
                    x=lambda col:np.array([float(t[col])for t in q])
                    y=x('max_'+axis);model=x(axis+'side');b=x('base_'+axis)
                    good=model>b
                    calib.append(dict(phase=ph,k=k,step=stride,axis=axis,n=len(y),high=sum(good),low=sum(~good),
                       real_high=y[good].mean()if good.any()else None,real_low=y[~good].mean()if (~good).any()else None,
                       improvement=1-np.mean((y-model)**2)/np.mean((y-b)**2)))
    for n,r in [('all',details0),('opportunities',events),('stale',stale),('frontiers',roles),('stage',decomp),('distribution',samples),('validity',calib)]:
        rowsave(details,n+'.csv',r)
    finish(details,dict(count=len(keys),forward=0));print(verified(details))
if __name__=='__main__':run()
