"""Daily market permission and position-sensitive supplement. No I/O or global state."""
import numpy as np
rules={'194W':'W','194T':'T','195F':'F','195WF':'WF','196R':'R','196WR':'WR','196A':'WFR','197S':'S','197L':'L'}
labels=['趋势未立时渐减，形成后恢复','只在已有申请间按趋势轮换','只让浮盈腿申请增强','趋势形成与浮盈确认结合','只在反弹确认时申请小额补充','反弹只恢复趋势扣留额','形成、浮盈、反弹联合','仅用中短势加浮盈，复用同一状态','只保留中势与反弹恢复']
def feature(z):
    long,mid,rel=z[:,0],z[:,10],z[:,11]
    fast=np.clip(mid+np.arctanh(np.clip(z[:,5],-.9999999999,.9999999999)),-1.,1.)
    wood=(long+mid+rel)/3.
    confirm=np.maximum(0.,np.minimum(mid,fast))
    rebound=np.maximum(0.,np.minimum(-mid,fast))
    return wood,confirm,rebound,mid

def step(key,z,request,ok,held,pl,old,state,amp=1.):
    # The inventory gate can only limit an authorized addition in an existing episode.
    code=rules.get(key,'')
    wood,confirm,rebound,mid=feature(z)
    eligible=(request>1.e-10)&ok
    score=mid if code in ('S','L')else wood
    reserve=.25*np.maximum(0.,-score) if 'W'in code or code in ('S','L')else np.zeros_like(score)
    repair=np.minimum(reserve,.25*rebound)if code in ('WR','WFR','S','L')else np.zeros_like(score)
    if code=='R':repair=.125*rebound
    free=np.maximum(0.,pl)/.52
    profit=np.minimum(.25*np.maximum(0.,confirm)*np.minimum(request,held),free)
    profit=np.where(eligible&old,profit,0.) if 'F'in code or code=='S' else np.zeros_like(held)
    rate=np.divide(profit,request,out=np.zeros_like(held),where=eligible)
    goal=amp*(repair-reserve+rate)
    if code=='T':
        amount=abs(request).sum()
        mean=(request@wood)/max(amount,1.e-12)
        goal=.125*amp*(wood-mean)
    delta=np.clip(state+np.clip(goal-state,-.10,.05),-.25,.25)
    if not code:delta[:]=0.
    delta[~eligible]=0.
    if 'F'in code or code=='S':
        # A vanishing profit can never be retained on credit.
        delta=np.minimum(delta,np.where(profit>0,np.minimum(.25,amp*rate),0.))
    if code=='T':
        up=max(0.,np.maximum(0.,delta)@request);down=max(0.,np.maximum(0.,-delta)@request)
        delta=np.where(delta>0.,delta*min(1.,down/max(up,1.e-14)),delta*min(1.,up/max(down,1.e-14)))
    out=request*(1.+delta)
    assert (out>=0.).all() and np.all((out>0.)==(request>0.))
    return out,delta,np.stack([wood,confirm,rebound,reserve,repair,profit,goal,delta],axis=1)
