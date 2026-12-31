"""从附档数据复算，默认只在本机写入复算目录。"""
import argparse,csv,hashlib,sys,json
from pathlib import Path
from datetime import date
import numpy as np
import pandas as pd
here=Path(__file__).resolve().parent
import engine as core
import strategy as st
stocks=[0,5]
names=list(st.SYMBOLS)
costs={'regular':10,'low':5,'high':20,'shares':10,'weight':10}
def build():
    global days,start,op,cl,guard,dates,yr,goals,marks,ret,rf,stocks_ret,n,yearmap,limit,books
    days,op,cl=core.prices()
    start=days.index(core.CFG['first_day'])
    books,guard,goals,_,_=core.plan(days,op,cl,start)
    dates=np.array(days[start:])
    yr=np.array([int(d[:4]) for d in dates]);n=len(dates)
    marks=np.array([days.index(z['signal_date']) for z in goals if z['included']])
    yearmap=yr[marks+1-start]
    ret=st.returns(cl);rf=ret[start:,6];stocks_ret=ret[start:,0]
    limit=np.array([z['limit'] for z in goals[:-1]])
def rc(w,c):
    raw=w*(c@w)
    return (raw[0]+raw[5])/raw[:6].sum()
def cash(w):
    return np.r_[w,1-w.sum()]
def target(key,i,t,prices,mr):
    g=goals[i];L=g['limit'];scale=g['scale']
    c=st.covariance(mr[-210:],.25)*252
    a=np.array([g['w_'+j] for j in names[:6]])
    a[4]=g['pre_guard_DBC']
    def protect(w):return st.protected(w,guard[t],.5)
    def inside(w):return rc(protect(w),c)<=L+1e-10
    momentum=np.mean([np.log(prices[-1]/prices[-1-h]) for h in [63,126,252]],axis=0)
    good=momentum>momentum[6]
    flags=[key]
    if key=='FIRST':
        rate=.5
        freed=rate*a[1:5]*(~good[1:5])
        a[1:5]-=freed
        left=freed.sum()
        elig=[j for j in range(1,5) if good[j] and not (j==4 and guard[t])]
        if key=='FIRST' and elig:elig=[max(elig,key=lambda j:momentum[j])]
        for _ in range(5):
            if left<1e-12 or not elig:break
            space=np.array([0.,.65-a[1:3].sum(),.65-a[1:3].sum(),.30-a[3],.30-a[4],0.])
            space[1:3]/=max(1,len(set(elig)&{1,2}))
            elig=[j for j in elig if space[j]>1e-12]
            if not elig:break
            dis=np.minimum(space[elig],left/len(elig))
            a[elig]+=dis;left-=dis.sum()
    def fit(u,z):
        if inside(z):return z
        low=0.;high=1.
        assert inside(u)
        for _ in range(42):
            mid=.5*(low+high)
            if inside(u+(z-u)*mid):low=mid
            else:high=mid
        return u+(z-u)*low
    old=a[stocks].sum()
    if not inside(a):
        low=a.copy();low[stocks]=0
        a=fit(low,a)
    trimmed=old-a[stocks].sum()
    assert a.sum()<=scale+1e-8 and a.min()>=-1e-12 and a[stocks].sum()<=.65+1e-8
    assert a[1:3].sum()<=.65+1e-8 and a[3:5].max()<=.30+1e-8 and inside(a)
    w=protect(a)
    return np.r_[w,a[4],rc(w,c),trimmed,np.sqrt(w@c@w)]
def build_targets(k):
    return np.vstack([target(k,i,t,cl[t-252:t+1],ret[t-209:t+1]) for i,t in enumerate(marks)])
def replay(z,mode,normal):
    fee=costs[mode]/10000
    lag=2 if mode in ('weight','shares') else 1
    holding=np.zeros(6);nav=bill=1e5;amt=np.zeros(6)
    rows=np.zeros((n,17));pending={};m={t:i for i,t in enumerate(marks)}
    err=0.;orders=[]
    for t in range(start-1,len(days)):
        if t>=start:
            old=nav
            opening=op[t,:6]
            carry=bill*(op[t,-1]/cl[t-1,-1]-1.)
            bill+=carry
            pnl=holding*(opening-cl[t-1,:6]);vol=cost=0.
            if t in pending:
                s,u,w,monthly=pending.pop(t)
                if monthly and mode=='shares':u=normal[s].copy()
                if mode=='weight':u=old*w/cl[t-1,:6]
                if not monthly:
                    tmp=holding.copy();tmp[4]=u[4];u=tmp
                h,bill,vol,cost=st.settle(holding,bill,u,opening,fee)
                flow=(h-holding)*opening
                if not monthly:assert not np.delete(flow,4).any()
                assert abs(vol-abs(flow).sum()-abs(flow.sum()))<1e-7
                holding=h
                orders.append([days[s],days[t],int(monthly),vol,cost,*flow,-flow.sum()])
            pnl+=holding*(cl[t,:6]-opening)
            intra=bill*(cl[t,-1]/op[t,-1]-1.)
            bill+=intra;carry+=intra
            amt=holding*cl[t,:6]
            nav=amt.sum()+bill
            err=max(err,abs(nav-old-pnl.sum()-carry+cost))
            assert err<1e-7 and holding.min()>=0 and bill>=0
            rows[t-start]=np.r_[nav,vol/old,cost,amt/nav,bill/nav,pnl,carry]
        if t+lag>=len(days):continue
        if t in m:
            a=z[m[t]];dbc=a[7]
            pending[t+lag]=(t,nav*a[:6]/cl[t,:6],a[:6].copy(),True)
            if mode=="regular":normal[t]=pending[t+lag][1].copy()
        elif guard[t]!=guard[t-1] and dbc>0:
            w=amt/nav
            if guard[t]:w[4]=min(w[4],dbc*.5)
            else:w[4]+=max(0,min(dbc-w[4],.3-w[4],bill/nav))
            pending[t+lag]=(t,nav*w/cl[t,:6],w,False)
    assert np.max(np.abs(rows[:,3:10].sum(1)-1))<1e-10
    return rows,orders,err
def changes(a):return a[:,0]/np.r_[1e5,a[:-1,0]]-1
def risk(v,i):
    return core.risk_metrics(dates[i],v[i],rf[i])

