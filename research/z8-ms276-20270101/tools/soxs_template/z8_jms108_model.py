"""Pure closed-day BTC signals, independent from cash, fills and inventory."""
from math import log,sqrt,fsum
from statistics import median
import numpy as np
from .z8_msz_daily import regimes
from .z8_jmt_features import bitcoin,pressure

loops=[
 'BTC自身20日修复和140日牛熊四态',
 '绝对趋势再要求跑赢可用成分的中位收益',
 '只看BTC自身63日趋势效率，弱市允许小额启动',
 '只在在篮成分多数弱于BTC时承接',
 '只取牛市强势突破，前20日高点以上启动',
 '中期向上且短期走弱时分步承接回调',
 '只在成分币自身多数下跌且BTC仍上涨时承接',
 '只取熊市修复至长期翻多前，测试先行发现',
 '保留趋势盈利，短势转弱时只降档',
 '精简为20与63日同时向上，取消相对强度依赖']
def signals(tape,floors,series,admit,last):
    # Each eligible member uses only its own completed prices. No future admission is used.
    bars=[r for r in tape if r[0]<=last];reg=regimes(bars,floors);bench=bitcoin(bars)
    pool=[]
    for rows,opening in zip(series,admit,strict=True):
        feed=[(d,p)for d,p,*_ in rows if d<=last]
        shocks=pressure([p for d,p in feed])
        pool.append({d:(log(p/feed[i-20][1]),shocks[i]) for i,(d,p) in enumerate(feed) if d>=opening and i>=61})
    prices=[];out={};peak=False
    for day,_,p,*_ in bars:
        prices.append(p)
        if day not in reg:continue
        s=reg[day];vals=[x[day]for x in pool if day in x];changes=[w[0]for w in vals]
        shocks=sorted(w[1]for w in vals)
        m20=fsum(prices[-20:])/20
        r=log(p/prices[-21]);speed=log(p/prices[-64])
        vol=sqrt(fsum(log(x/y)**2 for x,y in zip(prices[-63:],prices[-64:-1])))
        rho=speed/max(1.e-10,vol)
        strong=p>m20 and r>0.
        bull=s['bull']
        high=p>max(prices[-21:-1])
        peak=bool(high or peak and p>=m20)
        lead=bool(changes) and r>median(changes)
        broad=bool(changes)and sum(v<r for v in changes)*2>len(changes)
        weak=bool(changes)and sum(v<0 for v in changes)*2>len(changes)
        shock=max(bench[day]['pressure'],shocks[-2] if len(shocks)>1 else 0.)
        hard=bool(s['blocked'] or shock>=3.)
        # 0 dormant / .25 starting / 1 expanding / .5 fading
        core=1. if strong and bull else .25 if strong else .5 if bull and speed>0 and p>=m20 else 0.
        targets=[core,core*lead,min(1.,max(0.,rho))*(1. if bull else .25),
                 float(broad and r>0),float(bull and peak),float(bull and speed>0 and p<m20),
                 float(weak and r>0),float(not bull and strong),
                 1. if speed>0 and strong else .5 if speed>0 else 0.,float(speed>0 and r>0)]
        out[day]=dict(target=targets,bull=bool(bull),mode=s['mode'],blocked=hard,shock=shock,active=len(vals),positive=r>0,
                     above=p>=m20,rho=rho,lead=lead,broad=broad,high=high,weak=weak)
    return out

def schedule(days,features,raw):
    # Rebalance on the common clock. Keep strategy memory separate from execution.
    state=np.zeros(len(loops));path=[]
    for j,d in enumerate(days):
        item=features[d];target=np.array(item['target'])
        # A fading state can only shrink an existing permission.
        for k in [0,1,8]:
            if target[k]==.5:target[k]=min(state[k],target[k])
        stop=item['blocked']or (item['mode']!='bear' and sum(raw[j])<=1.e-10)
        if stop:state.fill(0.)
        else:
            state=np.clip(target,state-.25,state+.125)
            if item['shock']>1.25:state=np.minimum(state,max(0.,(3.-item['shock'])/1.75))
        path.append(state.copy())
    return np.stack(path)

def allocate(raw,gate,budget,mode,cap=1./3):
    assert mode in ('F','I') and 0<=cap<=1 and np.all((gate>=0)&(gate<=1))
    w=raw.copy();alt=raw[:,1:].sum(1);total=alt+raw[:,0]
    limit=budget if mode=='I' else np.minimum(total,3.*budget)
    delta=np.minimum(np.maximum(0.,cap*gate*limit-raw[:,0]),np.maximum(0.,budget-total)if mode=='I'else alt)
    delta=np.minimum(delta,np.maximum(0.,budget-raw[:,0]))
    w[:,0]+=delta
    if mode=='F':
        w[:,1:]*=(1.-np.divide(delta,alt,out=np.zeros_like(alt),where=alt>0.))[:,None]
        np.testing.assert_allclose(w.sum(1),total,rtol=0.,atol=1.e-12)
    else:
        assert np.array_equal(w[:,1:],raw[:,1:])
        assert max(w.sum(1)-np.maximum(total,budget))<1.e-10
    assert np.isfinite(w).all() and np.min(w)>=-1.e-12
    return w
