"""Stage 1A/1B research adapters for the frozen ERC100-M4375 ledger."""

from dataclasses import replace
import json
from pathlib import Path
import numpy as np
import pandas as pd
import exchange_calendars as xc

from tools.market import all_weather_stage0 as old
from tools.market import all_weather_leg_protection as leg
from tools.market import all_weather_relative_strength as rv
from tools.market import all_weather_p0_dynamic_tuning as tuning
from tools.market import all_weather_technical_signals as archive
from tools.market import all_weather_spy_benchmark as spy
from tools.market.all_weather_v21 import engine, metrics, pipe_a


VERSION='AW-NG-stage1@1.2.0'
SOURCE_SHA='70292ed4c0d57d661928a8c76f2431316e005925'
ROOT=old.REPORT
OUT=ROOT/'stage1'
FROZEN=ROOT/'stage0'
BASE='S0'
FEES=(5,10,20)
W=old.WINDOWS
SEED=20261211
NAMES=('SPY','60-40','B0','ERC','B3','SPY10','FIX-BIL5','FIX-IEF5','S0',
       'G0','G25','G50','G-DIRECT','G-MATCH','G-MATCH-WF','R1-GOLD63','G-NEAR0','G-NEAR4',
       'S-DD','S-VOL','S-CORR','S-SYNC','R2-SYNC','S-CASH','S-CASH-WF','S-RISK',
       'S-DD-NATIVE','S-VOL-NATIVE','S-CORR-NATIVE','S-NEAR115','S-NEAR135')


def frozen():
    manifest=json.loads((FROZEN/'protocol.json').read_bytes())
    panel=FROZEN/'normalized_total_return_panel.csv.gz'
    assert old.digest(panel)==manifest['data_sha256']
    m=old.from_normalized(panel)
    baseline,guard,_=tuning.build(m,{old.BASE:old.PARAMS})[old.BASE]
    a=engine.replay(m,baseline,10)
    prior=pd.read_csv(FROZEN/'baseline_daily_ledger.csv.gz')
    np.testing.assert_allclose(a.nav,prior.nav,atol=2e-7,rtol=0)
    trades=pd.read_csv(FROZEN/'orders_fills.csv')
    targets=tuning.target_rows(m,{old.BASE:(baseline,guard,.50)})
    reference=pd.read_csv(FROZEN/'frozen_monthly_target_reference.csv')
    np.testing.assert_allclose(pd.DataFrame(targets)[list(old.ASSETS)],reference[list(old.ASSETS)],atol=2e-11,rtol=0)
    assert len(a)==4654 and len(targets)==223 and len(trades)==269
    return m,baseline,guard,manifest,a


def status(flag):
    return np.select([flag.isna(),flag.eq(True)],[-1,1],default=0).astype('int8')


def signals(m,shade):
    r=pd.DataFrame(m.returns)
    sh=pd.Series(np.nan,index=r.index)
    sh.iloc[m.start:]=metrics.returns(shade)
    vol=sh.rolling(20).std()/sh.rolling(252).std()
    count=np.log1p(r).rolling(5).sum().lt(0.).sum(axis=1).astype('float')
    count.iloc[:4]=np.nan
    corr=pd.concat([r[0].rolling(63).corr(r[j]) for j in range(1,5)],axis=1).mean(axis=1)
    p75=corr.rolling(252,min_periods=126).quantile(.75).shift(1)
    p50=corr.rolling(252,min_periods=126).quantile(.50).shift(1)
    eq=np.r_[np.full(m.start-1,np.nan),engine.CAPITAL,shade.nav]
    dd=1.-eq/pd.Series(eq).cummax()
    return pd.DataFrame(dict(vol=vol,weak=count,corr=corr,p75=p75,p50=p50,dd=dd))


def trigger_arrays(f,entry,exit_mode='joint',threshold=1.25):
    checks={
        'dd':(f.dd.ge(.08),f.dd.notna()),'vol':(f.vol.ge(threshold),f.vol.notna()),
        'corr':(f['corr'].ge(f.p75),f['corr'].notna()&f.p75.notna()),
        'sync':(f.weak.ge(4),f.weak.notna()),
        'joint':(f.vol.ge(threshold)&f.weak.ge(4),f.vol.notna()&f.weak.notna()),
    }
    recover={
        'joint':(f.vol.lt(1.05)&f.weak.lt(3),f.vol.notna()&f.weak.notna()),
        'dd':(f.dd.lt(.04),f.dd.notna()),'vol':(f.vol.lt(1.05),f.vol.notna()),
        'corr':(f['corr'].lt(f.p50),f['corr'].notna()&f.p50.notna()),
    }
    a,k=checks[entry];b,z=recover[exit_mode]
    return status(a.where(k)),status(b.where(z))


def staircase(entry,recovery):
    level=0
    stress=calm=0
    last=-100
    trace=[]
    for i,(p,q) in enumerate(zip(entry,recovery,strict=True)):
        # Unknown neither counts nor bridges a consecutive confirmation.
        stress=stress+1 if p==1 else 0
        calm=calm+1 if q==1 and p==0 else 0
        if stress>=2 and level==0:
            level=1
        elif stress>=5 and level==1:
            level=2
        elif level and calm>=5 and i-last>=5:
            level-=1
            calm=0
            last=i
        trace.append(level)
    return np.asarray(trace,dtype='int8')


def market_statements(m):
    cal=xc.get_calendar('XNYS')
    return {d:cal.session_close(d).isoformat() for d in m.dates[m.start-1:]}


def replay(m,s,fee,delay=0,audit=False):
    """Same fill/mark arithmetic as the frozen engine, with explicit queued signal shares."""
    rate=fee/10000.
    prev=cash=engine.CAPITAL
    shares=np.zeros(5)
    nav=np.empty(len(m.dates)-m.start)
    w=np.zeros(5)
    pending={}
    data,orders=[],[]
    last=m.start-1
    target=s.targets[last]
    def signal(t,i):
        desired=s.policy(engine.Context(m,t,target,w,nav[:i],last)) if s.policy else s.targets.get(t)
        if desired is None:return
        engine.verify_target(desired,0.)
        pending[t+1+delay]=(t,desired.copy(),prev*desired/m.closes[t])
    signal(last,0)
    for i,t in enumerate(range(m.start,len(m.dates))):
        day=m.dates[t]
        o,c=m.opens[t],m.closes[t]
        reserve=cash*(m.bill_open[t]/m.bill_close[t-1]-1.)
        cash+=reserve
        pnl=shares*(o-m.closes[t-1])
        cost=volume=0.
        signal_date=''
        packet=pending.pop(t,None)
        if packet is not None:
            date,goal,desired=packet
            signal_date=m.dates[date]
            new,cash,volume,cost=engine.fill(shares,cash,desired,o,rate,rate,False)
            if audit:
                fields=dict(zip(['target_'+x for x in old.ASSETS],old.cash_weight(goal),strict=True))
                fields.update(dict(zip(['shares_delta_'+x for x in m.symbols],new-shares,strict=True)))
                orders.append(dict(case=s.case,bps=fee,delay=delay,observation_date=signal_date,
                              signal_date=signal_date,target_date=signal_date,execution_date=day,
                              transaction=bool(volume>1e-8),cost=cost,notional=volume,**fields))
            shares=new
        intraday=cash*(m.bill_close[t]/m.bill_open[t]-1.)
        cash+=intraday
        reserve+=intraday
        pnl+=shares*(c-o)
        cur=float(cash+shares@c)
        if cur<=0 or cash<0 or abs(cur-prev-(pnl.sum()+reserve-cost))>1e-7:
            raise ValueError(f'{s.case} ledger failure on {day}')
        w=shares*c/cur
        data.append(dict(date=day,t=t,nav=cur,cash=cash,turnover=volume/prev,cost=cost,reserve_pnl=reserve,
                         signal_date=signal_date,w_BIL=cash/cur,**dict(zip(['w_'+x for x in m.symbols],w,strict=True)),
                         **dict(zip(['pnl_'+x for x in m.symbols],pnl,strict=True))))
        nav[i]=prev=cur
        if t in s.targets:
            target,last=s.targets[t],t
        signal(t,i+1)
    return pd.DataFrame(data),orders


def hedge(gold,bond):
    return np.expm1(gold-bond)


def gold_signal(m,threshold,direct):
    y=hedge(m.log_index[:,3],m.log_index[:,1])
    relative={t:(1.+y[t])/(1.+y[t-63])-1. for t in m.month_ends}
    stage=0
    budget={}
    for t,z in relative.items():
        if z>threshold:stage=2 if direct else min(2,stage+1)
        if z<-threshold:stage=0 if direct else max(0,stage-1)
        budget[t]=.025*stage
    return budget,relative


def transfer_book(m,raw,guard,limit,case):
    book,moved={},{}
    for t,pre in raw.items():
        q=leg.stress.transfer(pre,'TLT',{'GLD':1.},limit[t])
        moved[t]=pre[1]-q[1]
        book[t]=q
    w=rv.new_book(book,rv.observations(m,126),'relative_high_vol',.10,guard)
    return leg.build_protected(m,case,w,{'MA':guard},{'DBC':('MA',.50)}),moved


def overlay(m,base,levels,scale,case):
    def policy(ctx):
        t=ctx.t
        u=scale[t]*(1.-.05*levels[t])
        prior=max(m.start-1,t-1)
        v=scale[prior]*(1.-.05*levels[prior])
        if t in base.targets:
            return base.policy(ctx)*u
        changed=not np.isclose(u,v,atol=1e-14,rtol=0.)
        # Remove the current allocation overlay before asking the original DBC module.
        unscaled=ctx.weights/max(v,1e-12)
        known=base.policy(replace(ctx,weights=unscaled))
        if not changed and known is None:return None
        if known is not None:
            desired=known*u
        elif changed:
            desired=unscaled*u
        # A restoration can have drifted above 100% when translated into the counterfactual scale.
        if desired.sum()>1.:desired=desired/desired.sum()
        return desired
    return replace(base,case=case,policy=policy)


def series_from_frame(f,m,lookback=252):
    a=np.full(len(m.dates),np.nan)
    a[m.start:]=pd.Series(metrics.returns(f)).rolling(lookback).std()
    return a


def scale_monthly(m,values,default=1.):
    a=np.full(len(m.dates),default)
    curr=default
    for t in range(m.start-1,len(m.dates)):
        if t in values and np.isfinite(values[t]):curr=float(values[t])
        a[t]=curr
    return a


def specs(m,base,guard,shade):
    f=signals(m,shade)
    g={}
    raw={}
    for t in m.month_ends:
        c=pipe_a.estimate(m.returns,t)
        sign=np.sign(m.log_index[t-21]-m.log_index[t-210])
        core=archive.frozen.cap_weights(archive.frozen.risk_parity(c))
        raw[t]=archive.frozen.cap_weights(core*(1.+.4375*sign))
    nominal,z=gold_signal(m,.02,False)
    g['R1-GOLD63']=nominal
    g['G-DIRECT']=gold_signal(m,.02,True)[0]
    g['G-NEAR0']=gold_signal(m,0.,False)[0]
    g['G-NEAR4']=gold_signal(m,.04,False)[0]
    for k,p in [('G0',0.),('G25',.025),('G50',.05)]:
        g[k]=dict.fromkeys(m.month_ends,p)
    gold_case,actual=transfer_book(m,raw,guard,nominal,'R1-GOLD63')
    held=engine.replay(m,gold_case,10)
    def held_fixed(amount):
        fixed=transfer_book(m,raw,guard,dict.fromkeys(m.month_ends,amount),'fixed-fit')[0]
        return engine.replay(m,fixed,10)
    lo,hi=0.,.05
    wanted=held.w_GLD.mean()
    for _ in range(13):
        mid=(lo+hi)/2.
        if held_fixed(mid).w_GLD.mean()<wanted:lo=mid
        else:hi=mid
    g['G-MATCH']=dict.fromkeys(m.month_ends,(lo+hi)/2.)
    points=np.array([0.,.025,.05])
    wf=[held_fixed(a) for a in points]
    g['G-MATCH-WF']={}
    for t in m.month_ends:
        end=m.dates[t][:4]
        prior=held.date.str[:4]<end
        values=np.array([f.loc[prior,'w_GLD'].mean() for f in wf])
        order=np.argsort(values)
        g['G-MATCH-WF'][t]=float(np.interp(held.loc[prior,'w_GLD'].mean(),values[order],points[order])) if prior.any() else 0.
    all_specs,levels,traces, G={}, {}, {}, []
    for k,limit in g.items():
        spec,moved=transfer_book(m,raw,guard,limit,k)
        all_specs[k]=spec
        G += [dict(case=k,t=t,date=m.dates[t],status='TRUE' if z[t]>.02 else 'FALSE',
                   relative=z[t],nominal=a,actual=moved[t]) for t,a in limit.items()]
    units=np.ones(len(m.dates))
    zero=np.zeros(len(m.dates),dtype='int8')
    all_specs[BASE]=replace(base,case=BASE)
    risklist={
        'S-DD':('dd','joint',1.25),'S-VOL':('vol','joint',1.25),'S-CORR':('corr','joint',1.25),
        'S-SYNC':('sync','joint',1.25),'R2-SYNC':('joint','joint',1.25),
        'S-DD-NATIVE':('dd','dd',1.25),'S-VOL-NATIVE':('vol','vol',1.25),
        'S-CORR-NATIVE':('corr','corr',1.25),'S-NEAR115':('joint','joint',1.15),
        'S-NEAR135':('joint','joint',1.35),
    }
    T=[]
    for k,(en,ex,ratio) in risklist.items():
        p,q=trigger_arrays(f,en,ex,ratio)
        level=staircase(p,q)
        levels[k]=level
        all_specs[k]=overlay(m,base,level,units,k)
        T.append(pd.DataFrame(dict(case=k,t=np.arange(len(p)),date=m.dates,entry=p,recovery=q,level=level)))
    s=engine.replay(m,all_specs['R2-SYNC'],10)
    b=shade.cash/shade.nav
    a=s.cash/s.nav
    def cash_scale(wanted,reference):
        return float(np.clip((1-wanted)/(1-reference),0.,1.))
    # Fit using executed holdings. Each step is a forward replay and has no return objective.
    aim=float(a.mean())
    lo,hi=.70,1.
    for _ in range(13):
        mid=(lo+hi)/2
        nav=engine.replay(m,overlay(m,base,zero,units*mid,'S-CASH'),10)
        if float((nav.cash/nav.nav).mean())>aim:lo=mid
        else:hi=mid
    all_specs['S-CASH']=overlay(m,base,zero,units*((lo+hi)/2),'S-CASH')
    vis={}
    s0=series_from_frame(shade,m)
    for t in m.month_ends:
        ids=shade.date.str[:4]<m.dates[t][:4]
        if ids.any():vis[t]=cash_scale(a[ids].mean(),b[ids].mean())
    all_specs['S-CASH-WF']=overlay(m,base,zero,scale_monthly(m,vis),'S-CASH-WF')
    all_specs['FIX-BIL5']=overlay(m,base,zero,units*.95,'FIX-BIL5')
    all_specs['S-RISK']=overlay(m,base,zero,scale_monthly(m,{t:min(1.,.08/(s0[t]*np.sqrt(252))) if
                                   np.isfinite(s0[t]) and s0[t]>0 else np.nan for t in m.month_ends}),'S-RISK')
    prior,_,_=old.books(m)
    all_specs.update({k:prior[org] for k,org in [('60-40','60/40'),('B0','B0'),('ERC','ERC'),('B3','B3'),('SPY10','SPY10')]})
    bondbook={}
    for t,w in base.targets.items():
        u=w.copy();d=min(.05,u[1]);u[1]-=d;u[2]+=d;bondbook[t]=u
    all_specs['FIX-IEF5']=leg.build_protected(m,'FIX-IEF5',bondbook,{'MA':guard},{'DBC':('MA',.50)})
    all_specs={k:replace(s,case=k,params=s.params|{'research_version':VERSION}) for k,s in all_specs.items()}
    return all_specs,levels,pd.DataFrame(G),pd.concat(T,ignore_index=True),f


def states_test():
    a=[-1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0]
    b=[-1,0,0,0,0,0,0,1,1,1,1,1,1,1,1,1,1]
    np.testing.assert_array_equal(staircase(np.array(a),np.array(b)),
                                  [0,0,1,1,1,2,2,2,2,2,2,1,1,1,1,1,0])
    np.testing.assert_array_equal(staircase(np.array([1,-1,1,0]),np.zeros(4)),[0,0,0,0])


def replay_tests(m,base,shade):
    a,o=replay(m,base,10,audit=True)
    np.testing.assert_allclose(a.nav,shade.nav,atol=2e-7,rtol=0)
    np.testing.assert_allclose(a.cost,shade.cost,atol=2e-9,rtol=0)
    d,orders=replay(m,base,10,delay=1,audit=True)
    assert orders[0]['signal_date']==o[0]['signal_date'] and orders[0]['execution_date']!=o[0]['execution_date']
    assert a.cash.min()>=0 and d.cash.min()>=0 and len(orders)==len({z['execution_date'] for z in orders})


def prefix_tests(m,base,guard,shade):
    end=m.dates.index('2018-12-31')+1
    prefix=replace(m,dates=m.dates[:end],opens=m.opens[:end],closes=m.closes[:end],
                   log_index=m.log_index[:end],returns=m.returns[:end],bill_open=m.bill_open[:end],
                   bill_close=m.bill_close[:end],cash_returns=m.cash_returns[:end],elapsed=m.elapsed[:end],
                   month_ends=tuple(t for t in m.month_ends if t<end))
    h=tuning.build(prefix,{old.BASE:old.PARAMS})[old.BASE][0]
    for t in prefix.month_ends:
        np.testing.assert_allclose(base.targets[t],h.targets[t],atol=1e-12)
    f=signals(m,shade)
    a=signals(prefix,shade.loc[shade.t<end])
    np.testing.assert_allclose(f.iloc[:end],a,equal_nan=True,atol=1e-12)
    for direction,rec,th in [('joint','joint',1.25),('corr','corr',1.25)]:
        np.testing.assert_array_equal(staircase(*trigger_arrays(f,direction,rec,th))[:end],
                                      staircase(*trigger_arrays(a,direction,rec,th)))
    f,_=gold_signal(m,.02,False)
    a,_=gold_signal(prefix,.02,False)
    assert all(f[t]==b for t,b in a.items())
    g=np.zeros(end)
    g[-1]=1
    assert staircase(g,np.zeros(end))[-1]==0


if __name__=='__main__':
    from tools.market.all_weather_stage1_evidence import run
    run()
