"""MS211-214. Pure pre-authorisation. No access to future prices, fills or resulting approvals."""
from . import z8_mtz_model as parent
import numpy as np
rules={'211H':'H','211U':'U','212O':'O','212Q':'Q','213P':'P','213A':'A','214L':'L','214S':'S'}
labels=['按剩余承载力连续放行','只截超限的周期增强','提交前覆盖旧仓与新增','连续放行加提交覆盖','另留半导体增强空间','行业优先加滚动抵扣','只保留行业优先的日级预算','统一80%风险线']
queue={'212O','212Q','213P','213A','214S'}
def envelope(held,carry,pending,target,net):
    fixed=np.maximum(abs(held),abs(carry))
    fixed[-3:]=np.maximum(fixed[-3:],abs(net))
    reverse=(held*target<0.)|(carry*target<0.)
    reverse[-3:]|=net*target[-3:]<0.
    return np.where(reverse,fixed+abs(target),np.maximum(fixed,abs(target)))+abs(pending)
def cap(key,base,wish,held,carry,pending,net,owed,price):
    code=rules.get(key,'')
    line=.8 if code in ('U','S')else .85
    reserve=1.25 if code in ('P','A','L','S')else 1.
    v=base.copy()
    v[-3:]*=reserve
    def need(s):
        y=v.copy();y[1:-3]*=1.+np.maximum(wish,0.)*s
        return price(envelope(held,carry,pending,y,net),owed)
    p=need(0.);top=need(1.)
    ratio=1.
    if code=='U':
        if p>=line:ratio=0.
        elif top>line:
            lo,hi=0.,1.
            for _ in range(16):
                mid=(lo+hi)/2.
                if need(mid)<=line:lo=mid
                else:hi=mid
            ratio=lo
    elif code in ('H','Q','P','A','L','S'):
        ratio=max(0.,1.-p/line)
    return np.where(wish>0,wish*ratio,wish),[line,reserve,p,top,ratio,owed]
def submit(f0,held,add,eq,capital,opening,pending,industry,third,price):
    # Opening obligations remain when a sale is pending or would have occurred first.
    floor=np.maximum(abs(held[:-3])*eq/capital,abs(opening[:-3])+abs(pending[:-3]))
    buy=abs(add[:-3])*eq/capital
    def need(v):return price(np.r_[floor+v*buy,industry],third)
    high=need(f0);low=need(0.)
    if f0<=0. or not np.any(buy>1.e-10)or high<=.8:return f0,low,high,high
    lo,hi=0.,f0
    if low<.8:
        for _ in range(16):
            mid=(lo+hi)/2.
            if need(mid)>.8:hi=mid
            else:lo=mid
    return lo,low,high,need(lo)
def calculate(key,raw,ok,cov,eff,pos,pending,last,bprev,tprev,amp,carry,net,owed,price,mean):
    code=rules.get(key,'')
    alias='210S' if code else key
    _,budget,tilt,trace=parent.step(alias,raw[1:-3],ok,cov,eff,pos[1:-3],pending[1:-3],last,bprev,tprev,amp)
    original=budget.copy()
    if code=='A':
        vote=np.sign(eff).mean(1)[ok].mean()if ok.any()else 0.
        aim=.1*amp*np.clip(vote-mean,-1.,1.)
        step=np.where(bprev*aim>0,.05,.025)
        q=bprev+np.clip(aim-bprev,-step,step)
        budget=np.where((raw[1:-3]>1.e-10)&ok&(aim*q>=0.),q,0.)
    wish=budget.copy()
    if code:budget,note=cap(key,raw,wish,pos,carry,pending,net,owed,price)
    else:note=[0.,1.,0.,0.,1.,owed]
    v=raw[1:-3]*(1.+budget)
    trace[:,1]=v;trace[:,3]=budget;trace[:,4]=v
    assert np.array_equal(v>0.,raw[1:-3]>0.)and np.max(budget-np.maximum(wish,0.))<=1.e-12
    return v,budget,tilt,trace,[*note,mean,*(raw[1:-3]@q for q in (original,wish,budget)),*raw[-3:]]
