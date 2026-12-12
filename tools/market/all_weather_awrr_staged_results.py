"""RR-6 performance, trading-account, event and robustness checks."""
import numpy as np
import pandas as pd

from tools.market.all_weather_awrr_staged import ASSETS, OUT, SCENARIOS, STAGES, cycles, source
from tools.market.all_weather_dest1_analysis import PERIODS, STRESS, slices
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_stage1r import js, years
from tools.market.all_weather_v21 import engine, metrics


def summarize(m,bank,ratio):
    records,accounts,orders,checks=[],[],[],[]
    returns={}
    rf=m.cash_returns[m.start:]
    for (key,b,mode),(f,o,err) in bank.items():
        r=metrics.returns(f)
        returns[key,b,mode]=r
        span=years(f.date)
        weights=f[['w_'+a for a in ASSETS]].to_numpy()
        assert len(f)==4654 and np.min(weights)>=-1e-11 and np.isfinite(r).all()
        np.testing.assert_allclose(weights.sum(axis=1),1.,rtol=0,atol=2e-12)
        records.append(dict(route=key,bps=b,mode=mode,**metrics.risk_metrics(r,rf,span),
                   turnover=f.turnover.iloc[1:].sum()/span,fees_usd=f.cost.sum(),
                   **dict(zip(ASSETS,weights.mean(axis=0),strict=True))))
        if o is None:continue
        targets=o[['target_'+a for a in ASSETS[:-1]]].to_numpy()
        capital=np.stack([targets[:,source.dr.GROUPS==j].sum(axis=1) for j in range(4)],axis=1)
        exceeded=(capital>source.dr.ROUTE_CAPS+1e-10).any(axis=1)
        if key!='B':assert not exceeded.any(),(key,b,mode)
        actual=np.stack([weights[:,:6][:,source.dr.GROUPS==j].sum(axis=1) for j in range(4)],axis=1)
        assert err<1e-7 and f.cash.min()>=0. and targets.min()>=-1e-10 and targets.sum(axis=1).max()<=1.+1e-10
        np.testing.assert_allclose(o.notional*b/1e4,o.fee,rtol=0,atol=1e-8)
        assert abs(o.fee.sum()-f.cost.sum())<1e-7
        checks.append(dict(route=key,bps=b,mode=mode,trades=len(o),funding_error=err,
                    minimum_cash=f.cash.min(),cost_residual=o.fee.sum()-f.cost.sum(),orders_above=exceeded.sum(),
                    closes_above=(actual>source.dr.ROUTE_CAPS+1e-10).any(axis=1).sum(),
                    **{'max_order_'+group:x for group,x in zip(('stock','bond','gold','commodity'),capital.max(axis=0))},
                    **{'max_close_'+group:x for group,x in zip(('stock','bond','gold','commodity'),actual.max(axis=0))}))
        accounts.append(f.assign(route=key,bps=b,mode=mode))
        orders.append(o.assign(route=key,bps=b,mode=mode))
    tab=pd.DataFrame(records)
    save(OUT/'comparison.csv',tab)
    save(OUT/'daily.csv.gz',pd.concat(accounts,ignore_index=True))
    save(OUT/'orders.csv.gz',pd.concat(orders,ignore_index=True))
    save(OUT/'ledger_checks.csv',pd.DataFrame(checks))
    table=tab.set_index(['route','bps','mode'])
    pairs=[]
    aligned={}
    for fee,mode in SCENARIOS:
        a,c=returns['STAGED',fee,mode],returns['B',fee,mode]
        v,x,y=metrics.match_scales(a,c,rf)
        u=rf+x*(a-rf)
        w=rf+y*(c-rf)
        residual=(u.std(ddof=1)-w.std(ddof=1))*np.sqrt(252.)
        assert 0<=x<=1 and 0<=y<=1 and abs(residual)<1e-10
        aligned[fee,mode]=u,w
        candidate=table.loc['STAGED',fee,mode]
        shadow=table.loc['B',fee,mode]
        fixed=table.loc['CASH',fee,mode]
        equal_delta=metrics.cagr(u,span)-metrics.cagr(w,span)
        pairs.append(dict(bps=fee,mode=mode,staged_BIL=candidate.BIL,matched_BIL=fixed.BIL,
                     constant_ratio=ratio,cash_residual=fixed.BIL-candidate.BIL,
                     staged_k=x,base_k=y,common_vol=v*np.sqrt(252.),vol_residual=residual,
                     equal_staged_CAGR=metrics.cagr(u,span),equal_base_CAGR=metrics.cagr(w,span),
                     equal_delta=equal_delta,dd_improvement=shadow.max_drawdown-candidate.max_drawdown,
                     ES_relative_reduction=1.-candidate.daily_es95/shadow.daily_es95,
                     ES_limit=1.05*table.loc['A0',fee,mode].daily_es95,
                     **{'delta_'+k:candidate.cagr-table.loc[k,fee,mode].cagr for k in ('B','FAST','CASH','SPY','A0')}))
    match=pd.DataFrame(pairs)
    assert abs(match.iloc[0].cash_residual)<1e-8
    save(OUT/'matching.csv',match)
    return table,returns,match.set_index(['bps','mode']),aligned


def account_parts(f):
    previous=np.r_[engine.CAPITAL,f.nav.to_numpy()[:-1]]
    risky=f[['pnl_'+a for a in ASSETS[:-1]]].sum(axis=1).to_numpy()/previous
    bill=f.reserve_pnl.to_numpy()/previous
    gross=risky+bill
    net=gross-f.cost.to_numpy()/previous
    np.testing.assert_allclose(net,metrics.returns(f),atol=3e-12,rtol=0)
    return risky,bill,gross,np.log1p(net)-np.log1p(gross)


def attribution(f,base,state,key):
    risky,bill,gross,fees=account_parts(f)
    ref,ref_bill,ref_gross,ref_fees=account_parts(base)
    # Secant log slope converts additive gross return differences exactly to log wealth.
    change=gross-ref_gross
    factor=1./(1.+ref_gross)
    np.divide(np.log1p(change/(1.+ref_gross)),change,out=factor,where=change!=0.)
    exposure=(risky-ref)*factor
    reserve=(bill-ref_bill)*factor
    avoided=np.where((ref<0)&(exposure>0),exposure,0.)
    missed=np.where((ref>0)&(exposure<0),-exposure,0.)
    other=exposure-avoided+missed
    fee=fees-ref_fees
    net=np.log1p(metrics.returns(f))-np.log1p(metrics.returns(base))
    np.testing.assert_allclose(avoided-missed+other+reserve+fee,net,atol=4e-12,rtol=0)
    assert abs((exposure+reserve+fee-net).sum())<1e-10
    restoring=state[key+'_change'].to_numpy()<0
    return pd.DataFrame(dict(date=f.date,avoided=avoided,missed=missed,other_risk=other,
         bill=reserve,fees=fee,net=net,restore_basket_fee=np.where(restoring,f.cost,0.),
         restore_fee_delta=np.where(restoring,f.cost-base.cost,0.)))


def events(m,bank,returns,state):
    raw,groups,bridges,restores=[],[],[],[]
    for key in STAGES:
        unmerged,combined=cycles(state,key)
        for b in (10,20):
            f=bank[key,b,'regular'][0]
            base=bank['B',b,'regular'][0]
            panel=attribution(f,base,state,key)
            bridges.append(panel.assign(route=key,bps=b))
            r=returns[key,b,'regular']
            benchmark=returns['B',b,'regular']
            for items,output in ((unmerged,raw),(combined,groups)):
                for evt in items:
                    start,end=evt['start'],evt['end']
                    block=panel.iloc[start:end+1]
                    assert block.date.iloc[0]==evt['entry_trade'] and block.date.iloc[-1]==evt['last_mark']
                    assert evt['entry_trade'] in set(f.signal_date.map(dict(zip(state.signal,state.open))))
                    totals=block.sum(numeric_only=True)
                    assert abs(totals.avoided-totals.missed+totals.other_risk+totals.bill+totals.fees-totals.net)<1e-10
                    output.append(dict(**evt,bps=b,**totals.to_dict(),sessions=len(block)))
            for i in np.flatnonzero(state[key+'_change'].to_numpy()<0):
                full=state.at[i,key]==0
                assert f.at[i,'signal_date']==state.at[i,'signal']
                term=min(i+6,len(f))
                five=r[i+1:term]
                shadow=benchmark[i+1:term]
                complete=len(five)==5
                restores.append(dict(route=key,bps=b,signal=state.at[i,'signal'],trade=f.date.iloc[i],
                        full=full,completed_5=complete,days=len(five),basket_fee=f.cost.iloc[i],
                        net_5=np.prod(1.+five)-1 if complete else np.nan,
                        trough_5=np.cumprod(1.+five).min()-1 if complete else np.nan,
                        B_net_5=np.prod(1.+shadow)-1 if complete else np.nan,
                        retrigger=bool((state[key+'_change'].iloc[i+1:term]>0).any())))
    save(OUT/'daily_attribution.csv.gz',pd.concat(bridges,ignore_index=True))
    save(OUT/'cycles.csv',pd.DataFrame(raw))
    save(OUT/'merged_events.csv',pd.DataFrame(groups))
    save(OUT/'restorations.csv',pd.DataFrame(restores))
    return [event for event in groups if event['route']=='STAGED' and event['bps']==10 and event['complete']]


def inference(m,aligned,groups):
    d,windows=slices(m)
    a,b=aligned[10,'regular']
    span=years(d)
    n=len(d)
    diff=np.log1p(a)-np.log1p(b)
    pieces=[]
    for key,(mask,kind) in windows.items():
        if key=='全期':continue
        category='period' if key in PERIODS else 'stress' if key in STRESS else 'year'
        pieces.append(dict(category=category,label=key,sessions=int(mask.sum()),log_delta=diff[mask].sum()))
    for event in groups:
        part=diff[event['start']:event['end']+1]
        pieces.append(dict(category='event',label=event['entry_trade'],sessions=len(part),log_delta=part.sum()))
    frame=pd.DataFrame(pieces)
    frame['surviving_log']=diff.sum()-frame.log_delta
    frame['top_positive']=frame.log_delta.eq(frame.groupby('category').log_delta.transform('max')) & frame.log_delta.gt(0.)
    save(OUT/'influence.csv',frame)
    summaries=[]
    for size in (63,21,126):
        lengths=np.minimum(size,n-np.arange(0,n,size))
        starts=np.random.default_rng(9009).integers(0,n,(10000,len(lengths)))
        def sample(r):
            c=np.r_[0.,np.cumsum(np.tile(np.log1p(r),2))]
            return np.expm1((c[starts+lengths]-c[starts]).sum(axis=1)/span)
        dist=sample(a)-sample(b)
        lo,hi=np.quantile(dist,[.025,.975])
        summaries.append(dict(block=size,seed=9009,draws=10000,estimate=metrics.cagr(a,span)-metrics.cagr(b,span),
                              lower=lo,upper=hi,positive_share=(dist>0.).mean()))
    save(OUT/'bootstrap.csv',pd.DataFrame(summaries))
    checks={}
    for kind in ('year','stress','event'):
        x=frame[frame.category.eq(kind)]
        assert len(x)=={'year':19,'stress':8,'event':31}[kind]
        checks[kind]=diff.sum()-max(0.,x.log_delta.max())>0
    checks['two_periods']=(frame.loc[frame.category.eq('period'),'log_delta']>0.).sum()>=2
    return checks,summaries[0]['lower']


def analyze(m,state,bank,ratio):
    table,returns,pairs,aligned=summarize(m,bank,ratio)
    grouped=events(m,bank,returns,state)
    checks,lower=inference(m,aligned,grouped)
    protection,recovery,terminal={},{},{}
    for b in (10,20):
        s=table.loc['STAGED',b,'regular']
        f=table.loc['FAST',b,'regular']
        p=pairs.loc[b,'regular']
        protection[b]=dict(dd_reduction=p.dd_improvement>=.01 if b==10 else p.dd_improvement>0,
            ES_reduction=p.ES_relative_reduction>=.05 if b==10 else p.ES_relative_reduction>0,
            return_floor=p.delta_B>=-.003,drawdown=s.max_drawdown<=.157748,tail=s.daily_es95<=p.ES_limit,
            funding_and_caps=True)
        recovery[b]=dict(net_positive=s.cagr>f.cagr,no_worse_drawdown=s.max_drawdown<=f.max_drawdown,
                         no_worse_ES=s.daily_es95<=f.daily_es95)
        checks[f'cash_{b}']=p.delta_CASH>0.
        checks[f'equal_vol_{b}']=p.equal_delta>0.
        terminal[b]=dict(beat_SPY=p.delta_SPY>0,drawdown=s.max_drawdown<=.157748,
                         ES=s.daily_es95<=p.ES_limit,calmar=s.calmar>=.7207)
    checks['delays']=all(pairs.loc[10,mode].equal_delta>0 for mode in source.dr.MODES[1:])
    def passed(gates):
        return all(all(g.values()) for g in gates.values())
    confidence='SUPPORTED' if lower>0 else 'INSUFFICIENT'
    decision=dict(protection='PASS' if passed(protection) else 'FAIL',
        incremental=confidence if all(checks.values()) else 'FAIL',
        recovery='PASS' if passed(recovery) else 'FAIL',
        terminal_10='PASS' if all(terminal[10].values()) else 'FAIL',
        terminal_20='PASS' if all(terminal[20].values()) else 'FAIL')
    js(OUT/'result.json',dict(work_item='AW-RR-LOOP-009',decision=decision,
         protection=protection,incremental=checks,interval_lower_positive=lower>0,
         recovery=recovery,terminal=terminal,main_candidate=None,sample='seen history',next_task=None))
