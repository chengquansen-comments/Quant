"""Predeclared return, fee, fallback and factorial accounting for LOOP-005."""
from itertools import combinations, permutations

import numpy as np
import pandas as pd

from tools.market.all_weather_awrr_tactical import OUT, BITS, NAMES, COSTS, ASSETS, save
from tools.market.all_weather_dest1_analysis import PERIODS, STRESS, slices
from tools.market.all_weather_stage1r import js, years
from tools.market.all_weather_v21 import engine, metrics


def accounts(bank,monthly,reference,rf,span):
    rows=[]
    returns={}
    bridges={}
    rates=monthly.groupby('mask').fallback.mean()
    for key,(f,_) in bank.items():
        i,b,mode=key
        r=metrics.returns(f)
        returns[key]=r
        prev=np.r_[engine.CAPITAL,f.nav.to_numpy()[:-1]]
        gross=np.log((f.nav.to_numpy()+f.cost.to_numpy())/prev)
        fee=-np.log1p(f.cost.to_numpy()/f.nav.to_numpy())
        np.testing.assert_allclose(gross+fee,np.log1p(r),atol=1e-14,rtol=0)
        bridges[key]=np.stack((gross,fee,np.log1p(r)))
        es=1.05*reference.loc[('A0',b,mode),'daily_es95']
        spy=reference.loc[('SPY',b,mode),'cagr']
        stats=metrics.risk_metrics(r,rf,span)
        rows.append(dict(mask=i,version=NAMES[i],bps=b,mode=mode,**stats,
                   turnover=f.turnover.iloc[1:].sum()/span,fees_usd=f.cost.sum(),
                   equity=(f.w_SPY+f.w_QQQ).mean(),bil=f.w_BIL.mean(),
                   annual_log=np.log1p(r).sum()/span,annual_fee_log=fee.sum()/span,
                   fallback=rates.loc[i],spy_cagr=spy,spy_gap=spy-stats['cagr'],es_limit=es,
                   within_risk=stats['max_drawdown']<=.157748 and stats['daily_es95']<=es,
                   **{'mean_'+a:f['w_'+a].mean() for a in ASSETS}))
    table=pd.DataFrame(rows)
    save(OUT/'comparison.csv',table)
    return table.set_index(['mask','bps','mode']),returns,bridges


def bootstraps(returns,span):
    n=len(returns[15,10,'regular'])
    lengths=np.minimum(63,n-np.arange(0,n,63))
    starts=np.random.default_rng(5005).integers(0,n,(10000,len(lengths)))
    def resample(r):
        running=np.r_[0.,np.cumsum(np.tile(np.log1p(r),2))]
        return np.expm1((running[starts+lengths]-running[starts]).sum(axis=1)/span)
    b=resample(returns[15,10,'regular'])
    rows=[]
    for module,bit in BITS.items():
        samples=b-resample(returns[15-bit,10,'regular'])
        lo,hi,adjlo,adjhi=np.quantile(samples,[.025,.975,.00625,.99375])
        rows.append(dict(module=module,block=63,draws=10000,seed=5005,lower=lo,upper=hi,
                         adjusted_lower=adjlo,adjusted_upper=adjhi,positive_share=(samples>0).mean()))
    table=pd.DataFrame(rows)
    save(OUT/'bootstrap.csv',table)
    return table.set_index('module')


def factorial(m,table,monthly,bridges,span):
    marks=np.asarray(m.month_ends)
    # Each daily close is assigned to the month whose order was effective at its open.
    holding=np.searchsorted(marks,np.arange(m.start,len(m.dates)),side='left')-1
    assert holding.min()==0 and holding.max()==221
    switches=monthly.pivot(index='date',columns='mask',values='fallback')
    assert list(switches.index)==[m.dates[t] for t in marks]
    marginal,interactions,attribution,closure=[],[],[],[]
    for b in (10,20):
        frames=table.xs((b,'regular'),level=['bps','mode']).sort_index()
        values=frames[['annual_log','fallback','annual_fee_log']].to_numpy()
        assert list(frames.index)==list(NAMES)
        for label,bit in BITS.items():
            for i in NAMES:
                if i & bit:continue
                both=~(switches[i]|switches[i+bit]).to_numpy()
                take=both[holding]
                change=bridges[i+bit,b,'regular']-bridges[i,b,'regular']
                edge=values[i+bit]-values[i]
                marginal.append(dict(bps=b,module=label,off=NAMES[i],on=NAMES[i+bit],
                   annual_log_delta=edge[0],fallback_delta=edge[1],annual_fee_log_delta=edge[2],
                   common_months=both.sum(),common_coverage=both.mean(),common_sessions=take.sum(),
                   common_log_contribution=change[2,take].sum() if take.any() else np.nan,
                   common_fee_contribution=change[1,take].sum() if take.any() else np.nan,
                   other_log_contribution=change[2,~take].sum(),direct_observable=bool(take.any())))
        for (s,x),(t,y) in combinations(BITS.items(),2):
            origins=[i for i in NAMES if not i & (x|y)]
            second=[values[i+x+y]-values[i+x]-values[i+y]+values[i] for i in origins]
            assert len(second)==4
            for label,delta in [*zip([f'{i:04b}' for i in origins],second),('mean',np.mean(second,axis=0))]:
                interactions.append(dict(bps=b,pair=s+t,background=label,annual_log=delta[0],
                                         fallback=delta[1],annual_fee_log=delta[2]))
        parts={k:np.zeros(3) for k in BITS}
        for order in permutations(BITS):
            before=0
            for k in order:
                after=before+BITS[k]
                parts[k]+=(values[after]-values[before])/24.
                before=after
        total=sum(parts.values())
        diff=values[15]-values[0]
        np.testing.assert_allclose(total,diff,rtol=0,atol=1e-13)
        for k,v in parts.items():
            attribution.append(dict(bps=b,module=k,annual_log=v[0],fallback=v[1],
                                    annual_fee_log=v[2],annual_holdings_log=v[0]-v[2]))
        for name,x,y in zip(['annual_log','fallback','annual_fee_log'],total,diff,strict=True):
            closure.append(dict(bps=b,metric=name,sum_shapley=x,full_minus_zero=y,error=x-y))
    save(OUT/'eight_backgrounds.csv',pd.DataFrame(marginal))
    save(OUT/'pair_interactions.csv',pd.DataFrame(interactions))
    save(OUT/'shapley_checks.csv',pd.DataFrame(closure))
    tab=pd.DataFrame(attribution)
    save(OUT/'shapley.csv',tab)
    return tab.set_index(['module','bps'])


def compare(table,returns,bridges,d,windows,rf,span):
    pairs,periods,leave,daily=[],[],[],[]
    for module,bit in BITS.items():
        for b,mode in COSTS:
            on=(15,b,mode)
            off=(15-bit,b,mode)
            a,q=table.loc[on],table.loc[off]
            base,without=returns[on],returns[off]
            delta=bridges[on]-bridges[off]
            gross,fee,net=delta.sum(axis=1)/span
            assert abs(net-gross-fee)<1e-12
            eq=metrics.same_risk(base,without,rf,span)
            pairs.append(dict(module=module,bps=b,mode=mode,off=NAMES[off[0]],cagr_delta=a.cagr-q.cagr,
               annual_log_delta=net,holdings_log_delta=gross,fees_log_delta=fee,fee_delta_usd=a.fees_usd-q.fees_usd,
               drawdown_improvement=q.max_drawdown-a.max_drawdown,es_improvement=q.daily_es95-a.daily_es95,
               turnover_delta=a.turnover-q.turnover,equity_delta=a.equity-q.equity,bil_delta=a.bil-q.bil,**eq))
            daily.append(pd.DataFrame(dict(date=d,module=module,bps=b,mode=mode,holdings_log_delta=delta[0],
                                           fees_log_delta=delta[1],net_log_delta=delta[2])))
            contributions={}
            for label,(take,group) in windows.items():
                if label=='全期':continue
                g,f,v=delta[:,take].sum(axis=1)
                kind='segment' if label in PERIODS else 'stress' if label in STRESS else group
                interval=years(d[take])
                periods.append(dict(module=module,bps=b,mode=mode,kind=kind,window=label,sessions=take.sum(),
                   log_delta=v,holdings_log_delta=g,fee_log_delta=f,
                   cagr_delta=metrics.cagr(base[take],interval)-metrics.cagr(without[take],interval),
                   total_delta=np.prod(1.+base[take])-np.prod(1.+without[take])))
                if kind!='segment':contributions.setdefault(kind,{})[label]=v
            for kind,items in contributions.items():
                winner=max(items,key=items.get)
                removed=max(0.,items[winner])
                leave.append(dict(module=module,bps=b,mode=mode,kind=kind,excluded=winner if removed>0 else '',
                    removed_log=removed,remaining_log=net*span-removed))
    save(OUT/'daily_bridge.csv.gz',pd.concat(daily,ignore_index=True))
    for name,records in [('primary',pairs),('periods',periods),('leaveouts',leave)]:
        save(OUT/(name+'.csv'),pd.DataFrame(records))
    return pd.DataFrame(pairs).set_index(['module','bps','mode']),pd.DataFrame(periods),pd.DataFrame(leave)


def commodity(m,guard,bank,monthly):
    """Split realized DBC effects under reduced exposure; isolate actual restoration trades."""
    records,fees=[],[]
    marks=np.asarray(m.month_ends)
    fallback=monthly[monthly['mask']==14].fallback.to_numpy()
    for b,mode in COSTS:
        f,orders=bank[15,b,mode]
        off,_=bank[14,b,mode]
        t=f.t.to_numpy()
        lag=1 if mode=='regular' else 2
        signal=t-lag
        month=np.searchsorted(marks,signal,side='right')-1
        open_active=guard[signal] & (month>=0) & ~fallback[month]
        def weight_at_open(q):
            prior=np.r_[engine.CAPITAL,q.nav.to_numpy()[:-1]]
            units=q.w_DBC.to_numpy()*q.nav.to_numpy()/m.closes[t,4]
            return units/prior,np.r_[0.,units[:-1]]/prior
        now,old=weight_at_open(f)
        now_off,old_off=weight_at_open(off)
        intra=(now-now_off)*(m.closes[t,4]-m.opens[t,4])
        night=(old-old_off)*(m.opens[t,4]-m.closes[t-1,4])
        raw=f.pnl_DBC.to_numpy()/np.r_[engine.CAPITAL,f.nav.to_numpy()[:-1]]-off.pnl_DBC.to_numpy()/np.r_[engine.CAPITAL,off.nav.to_numpy()[:-1]]
        np.testing.assert_allclose(raw,night+intra,rtol=0,atol=1e-12)
        protected=np.stack((np.where(np.r_[False,open_active[:-1]] & (old<old_off),night,0.),
                            np.where(open_active & (now<now_off),intra,0.)))
        avoided=np.maximum(0.,protected).sum(axis=0)
        forgone=-np.minimum(0.,protected).sum(axis=0)
        records.append(pd.DataFrame(dict(date=f.date,bps=b,mode=mode,guard_difference=open_active,
            avoided_loss=avoided,missed_upside=forgone,other_dbc_delta=raw-avoided+forgone,total_dbc_delta=raw)))
        date_idx={v:i for i,v in enumerate(m.dates)}
        for trade in orders.itertuples():
            k=date_idx[trade.signal_date]
            if not (guard[k-1] and not guard[k]):continue
            amount=trade.shares_delta_DBC*m.opens[date_idx[trade.execution_date],4]
            standalone=k not in m.month_ends
            purchase=max(amount,0.)
            fees.append(dict(bps=b,mode=mode,signal=trade.signal_date,open=trade.execution_date,
                 standalone=standalone,dbc_buy_usd=purchase,dbc_buy_fee=purchase*b/10000.,
                 separate_guard_fee=trade.fee if standalone and purchase>0. else 0.,
                 basket_fee=trade.fee,off_fallback=bool(fallback[np.searchsorted(marks,k,side='right')-1])))
    daily=pd.concat(records,ignore_index=True)
    save(OUT/'dbc_daily.csv.gz',daily)
    save(OUT/'dbc_restorations.csv',pd.DataFrame(fees))
    save(OUT/'dbc_summary.csv',daily.groupby(['bps','mode']).sum(numeric_only=True).reset_index())


def analyze(m,guard,bank,monthly,reference):
    d,windows=slices(m)
    span=years(d)
    rf=m.cash_returns[m.start:]
    table,returns,bridges=accounts(bank,monthly,reference,rf,span)
    boot=bootstraps(returns,span)
    shares=factorial(m,table,monthly,bridges,span)
    primary,periods,leave=compare(table,returns,bridges,d,windows,rf,span)
    commodity(m,guard,bank,monthly)
    results={}
    for mod in BITS:
        main=primary.loc[mod,10,'regular']
        blocks=periods.query('module==@mod and bps==10 and mode=="regular" and kind=="segment"')
        checks=leave.query('module==@mod and bps==10 and mode=="regular"')
        assert len(blocks)==3 and len(checks)==2
        criteria=dict(raw_positive=main.cagr_delta>0,equal_positive=main.equal_risk_delta_cagr>0,
             cost20_positive=primary.loc[mod,20,'regular'].cagr_delta>0,
             segments=(blocks.log_delta>0).sum()>=2,leaveouts=(checks.remaining_log>0).all(),
             shapley_positive=shares.loc[mod,10].annual_log>0)
        stable=all(criteria.values())
        supported=stable and boot.loc[mod].adjusted_lower>0
        results[mod]=dict(criteria=criteria,direction_stable=stable,
            verdict='SUPPORTED' if supported else 'COUNTEREVIDENCE' if boot.loc[mod].adjusted_upper<0 else 'INSUFFICIENT')
    js(OUT/'result.json',dict(work_item='AW-RR-LOOP-005',modules=results,
        evidence='seen history',promotion=None,stop='factorial matrix complete'))
