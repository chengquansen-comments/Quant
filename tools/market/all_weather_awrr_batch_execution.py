"""Extended X1 order clock for the preregistered ETF panel."""
from dataclasses import replace

import numpy as np
import pandas as pd

from tools.market.all_weather_awrr_batch import (
    OUT, SYMS, MANAGED, STOCK, GROUPS, SECTORS, INDEX, COSTS, SHORT, FULL_RUNS,
    MODES, save, allocation, credit_score, base, engine, cap, js,
)
from tools.market.all_weather_stage1r import years
from tools.market.all_weather_v21 import metrics
from tools.market.all_weather_awrr_tactical import reconcile


def replay(data,book,route,bps,mode='regular',packets=None):
    """Size on the last known close. Only scheduled packets and DBC transitions trade."""
    short=route in SHORT
    start=data.short if short else data.start
    width=len(SYMS) if short else len(SYMS)-len(MANAGED)
    close=data.closes[:,:width]
    opening=data.opens[:,:width]
    bill_close=data.closes[:,-1]
    bill_open=data.opens[:,-1]
    units=np.zeros(width)
    wallet=nav=engine.CAPITAL
    rate=bps/10000.
    filled,ledger=[],[]
    intents={} if mode=='regular' else packets
    lag=1 if mode=='regular' else 2
    max_error=0.
    cap_drift=0
    dbc=None
    for t in range(start-1,len(data.dates)):
        if t>=start:
            o,c=opening[t],close[t]
            prev=nav
            carry=wallet*(bill_open[t]/bill_close[t-1]-1.)
            wallet+=carry
            pnl=units*(o-close[t-1])
            fee=notional=0.
            signal=t-lag
            if signal in intents:
                goal,desired=intents[signal]
                if mode==MODES[2]:desired=prev*goal/close[t-1]
                after,wallet,notional,fee=engine.fill(units,wallet,desired,o,rate,rate,False)
                change=after-units
                money=change*o
                assert abs((np.abs(money).sum()+abs(money.sum()))*rate-fee)<1e-8
                assert not np.any((np.abs(money[6:])>1e-7)&(data.volume[t,:width-6]<=0))
                is_month=signal in book
                breach=any(goal[ix].sum()>limit+1e-10 for ix,limit in GROUPS)
                if is_month:assert not breach
                cap_drift+=int(breach)
                filled.append((data.dates[signal],data.dates[t],is_month,breach,fee,notional,
                               *goal,*desired,*change))
                units=after
            inner=wallet*(bill_close[t]/bill_open[t]-1.)
            wallet+=inner
            pnl+=units*(c-o)
            nav=float(wallet+units@c)
            max_error=max(max_error,abs(nav-prev-pnl.sum()-carry-inner+fee))
            assert np.isfinite(nav) and nav>0. and wallet>=0 and units.min()>=0 and max_error<1e-7
            weights=units*c/nav
            ledger.append((data.dates[t],nav,fee,notional/prev,wallet,carry+inner,
                           pnl[STOCK].sum(),pnl.sum()-pnl[STOCK].sum(),*weights,wallet/nav))
        if mode!='regular' or t+1==len(data.dates):continue
        if t in book:
            goal=book[t][:width].copy()
            dbc=goal[4]
            if data.guard[t]:goal[4]*=.5
        elif data.guard[t]!=data.guard[t-1] and dbc>0.:
            goal=weights.copy()
            if data.guard[t]:goal[4]=min(goal[4],dbc*.5)
            else:goal[4]+=max(0.,min(dbc-goal[4],.30-goal[4],1.-goal.sum()))
        else:continue
        assert goal.min()>=0 and goal.sum()<=1+1e-10
        intents[t]=(goal,nav*goal/close[t])
    names=SYMS[:width]
    f=pd.DataFrame(ledger,columns=['date','nav','cost','turnover','cash','reserve_pnl','stock_pnl','other_pnl',
                                   *['w_'+a for a in names],'w_BIL'])
    o=pd.DataFrame(filled,columns=['signal_date','execution_date','monthly','drift_target_over_cap','fee','notional',
                       *[f'{kind}_{k}' for kind in ('target','planned_shares','shares_delta') for k in names]])
    assert o.execution_date.is_unique and abs(o.fee.sum()-f.cost.sum())<1e-7
    np.testing.assert_allclose(f.filter(regex='^w_').sum(axis=1),1.,rtol=0,atol=3e-12)
    ix={day:t for t,day in enumerate(data.dates)}
    assert (o.execution_date.map(ix)-o.signal_date.map(ix)==lag).all()
    return f,o,intents,dict(funding_error=max_error,fee_residual=o.fee.sum()-f.cost.sum(),min_cash=f.cash.min(),
                             inherited_cap_breaches=cap_drift,orders=len(o),sessions=len(f))


def verify_inputs(data,books):
    m,guard,b,_,_=base.load_inputs()
    assert m.dates==data.dates and np.array_equal(guard,data.guard)
    np.testing.assert_array_equal(data.closes[:,:6],m.closes)
    np.testing.assert_array_equal(data.opens[:,:6],m.opens)
    np.testing.assert_array_equal(data.closes[:,-1],m.bill_close)
    np.testing.assert_array_equal(data.opens[:,-1],m.bill_open)
    for t in data.book:np.testing.assert_array_equal(b[t],data.book[t][:6])
    primary=credit_score(data,63)
    checks=[]
    for i,t in enumerate(data.book):
        n=t+1
        prefix=replace(data,dates=data.dates[:n],opens=data.opens[:n],closes=data.closes[:n],guard=data.guard[:n],
                       book={j:w for j,w in data.book.items() if j<=t})
        if i in (0,12,60,110,155,200,221):
            history=credit_score(prefix,63)
            pd.testing.assert_frame_equal(history,primary.iloc[:i+1].assign(open=history.open),check_exact=True)
        targets,_,_=allocation(prefix,t,data.book[t],primary.retain.iloc[i])
        for k,w in targets.items():
            np.testing.assert_array_equal(cap(w),books[k][t])
        checks.append(dict(date=data.dates[t],targets=len(targets),signal_history_checked=i in (0,12,60,110,155,200,221)))
    save(OUT/'prefix_checks.csv',pd.DataFrame(checks))


def risk_panel(data,short):
    start=data.short if short else data.start
    first=start if not short else start+209
    indices=(list(range(len(SYMS))) if short else list(range(len(SYMS)-2)))+[-1]
    first_price=first-210
    c=data.closes[first_price:,indices]
    ret=c[1:]/c[:-1]-1.
    assert np.isfinite(ret).all()
    sums=np.vstack((np.zeros(len(indices)),np.cumsum(ret,axis=0)))
    cross=np.einsum('ti,tj->tij',ret,ret)
    prefix=np.concatenate((np.zeros_like(cross[:1]),cross.cumsum(axis=0)))
    window=sums[210:]-sums[:-210]
    cov=(prefix[210:]-prefix[:-210]-np.einsum('ti,tj->tij',window,window)/210)/209.
    cov*=.75
    ix=np.arange(len(indices))
    cov[:,ix,ix]/=.75
    return cov


def enrich(data,f,cov,short):
    names=SYMS if short else SYMS[:-2]
    weights=f[['w_'+a for a in [*names,'BIL']]].to_numpy()
    f['stock']=weights[:,STOCK].sum(axis=1)
    f['close_over_cap']=np.any(np.column_stack([weights[:,ix].sum(axis=1)>limit+1e-10 for ix,limit in GROUPS]),axis=1)
    sector=weights[:,[INDEX[k] for k in SECTORS]]
    f['largest_sector']=sector.max(axis=1)
    f['sector_sum']=sector.sum(axis=1)
    w=weights[-len(cov):]
    contributions=w*np.einsum('tij,tj->ti',cov,w)
    variance=contributions.sum(axis=1)
    assert (variance>0.).all()
    f['annual_vol_estimate']=np.r_[np.full(len(f)-len(w),np.nan),np.sqrt(variance*252)]
    f['stock_euler']=np.r_[np.full(len(f)-len(w),np.nan),contributions[:,STOCK].sum(axis=1)/variance]


def simulate(data,books):
    for folder in ('daily','orders'):
        (OUT/folder).mkdir(exist_ok=True)
    verify_inputs(data,books)
    references={}
    for label in ('A0','SPY'):
        references[label]=pd.read_csv(base.verified('paths/'+label+'.csv.gz'),float_precision='round_trip')
    full=pd.read_csv(base.verified('comparison.csv')).query('window=="全期"').set_index(['route','bps','mode'])
    baseline=tuple(pd.read_csv(base.verified('fixed-scale/paths/S95-RB40'+suffix),float_precision='round_trip')
                   for suffix in ('-targets.csv','.csv.gz','-orders.csv.gz'))
    bank={}
    checks,errors=[],[]
    cov={flag:risk_panel(data,flag) for flag in (True,False)}
    for k in [*FULL_RUNS,*SHORT]:
        short=k in SHORT
        packets=None
        for b,mode in (COSTS[:2] if short else COSTS):
            f,o,p,audit=replay(data,books[k],k,b,mode,packets)
            if (b,mode)==(10,'regular'):packets=p
            if k=='B':
                original=o.loc[:,o.columns.isin(baseline[2].columns)]
                assert f[['w_'+k for k in SYMS[6:-2]]].eq(0.).all().all()
                errors.append(reconcile('B',b,mode,f,original,{'B':baseline}))
                for label,old in references.items():
                    q=old[(old.bps==b)&(old['mode']==mode)].reset_index(drop=True)
                    assert q.date.tolist()==f.date.tolist()
                    r=metrics.returns(q)
                    bill=data.closes[:,-1]
                    rf=(bill[1:]/bill[:-1]-1.)[data.start-1:]
                    values=metrics.risk_metrics(r,rf,years(q.date))
                    for item in ('cagr','max_drawdown','daily_es95'):
                        assert abs(values[item]-full.loc[(label,b,mode),item])<1e-10
                    q['stock']=q.w_SPY+q.w_QQQ
                    q['stock_pnl']=q.pnl_SPY+q.pnl_QQQ
                    q['other_pnl']=q[['pnl_'+v for v in ('TLT','IEF','GLD','DBC')]].sum(axis=1)
                    bank[label,b,mode]=q
            enrich(data,f,cov[short],short)
            bank[k,b,mode]=f
            checks.append(dict(route=k,bps=b,mode=mode,drift_days=f.close_over_cap.sum(),**audit))
            if k not in ('B','SHORT-B') and mode=='regular' and b==10:
                assert len(f)==(len(data.dates)-data.short if short else 4654)
            save(OUT/'orders'/f'{k}-{b}-{mode}.csv.gz',o)
        frames=[df.assign(bps=b,mode=mode) for (name,b,mode),df in bank.items() if name==k]
        save(OUT/'daily'/(k+'.csv.gz'),pd.concat(frames,ignore_index=True))
    assert len(bank)==81
    save(OUT/'ledger_checks.csv',pd.DataFrame(checks))
    js(OUT/'baseline_checks.json',dict(parent=errors,verified_references=['A0','SPY'],accounts=len(bank)))
    return bank
