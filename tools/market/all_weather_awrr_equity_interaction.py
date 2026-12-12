"""LOOP-008: the X1 equity composition by risk budget factorial."""
from dataclasses import replace
import json

import numpy as np
import pandas as pd

from tools.market import all_weather_awx1 as x1, all_weather_awx2 as x2
from tools.market import all_weather_leg_protection as guard_model
from tools.market.all_weather_dest1_analysis import PERIODS, STRESS, slices
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_stage1r import js,sha,years
from tools.market.all_weather_v21 import engine,metrics,pipe_a


OUT=x1.OUT.parent.parent/'all-weather-return-risk-allocation'/'codex-loops'/'008'
PLAN='409841d61f6f980fb4a28c6ace1069ad8271dbcf'
CELLS={'00':'A0','01':'SPY40','10':'A2','11':'MIX40'}
FEES=((10,'regular'),(5,'regular'),(20,'regular'),(10,x1.MODES[1]),(10,x1.MODES[2]))
W=['w_'+a for a in x1.ASSETS]
TOL=1e-10


def inputs():
    pins={'008_plan.md':'07907620439101848f618c88085d4674a24bc455bf2fd3191d1e83c703e20161',
          'X2_review.md':'723ebdac40bc3fbe7bf4743393607cb582cbb67a22df64c9d82cc3861c0ce57d'}
    for n,digest in pins.items():
        assert sha(OUT.parent/n)==digest,n
    hashes={}
    for folder,expected,names in [
        (x1.OUT,'7d735a5d89e2347717fb3964d2dfbd2d02003d490f67478a24eb906ed4025631',
         [*x2.INPUTS[1:],'executions.csv.gz','daily_risk_ledger_10bp.csv.gz']),
        (x2.OUT,'3ccdebc580fbe851374de11660b4ca9c8c860d17c30a942f3f117f2320102539',
         ['protocol.json','baseline_reproduction.json','executable_frontier.csv'])]:
        mf=folder/'manifest.sha256.json'
        assert sha(mf)==expected
        manifest=json.loads(mf.read_text('utf8'))
        for n in names:
            assert sha(folder/n)==manifest['files'][n],n
        hashes[folder.name]={'manifest':expected,'files':{n:manifest['files'][n] for n in names}}
    versions=pd.read_csv(OUT/'versions.csv',dtype={'cell':str}).set_index('cell')
    assert versions.route.to_dict()==CELLS and versions.stock_target_cap.eq(.5).all()
    assert list(versions.version)==[x1.IDS[k] for k in ('A0','SPY40','A2')]+['RR008-MIX40@1.0.0']
    np.testing.assert_allclose(x1.CAPS,[.50,.65,.30,.30],rtol=0,atol=0)
    for cell,row in versions.iterrows():
        risk=row[['equity','TLT','IEF','GLD','DBC']].to_numpy(dtype=float)
        expected=x1.CORE if cell[1]=='0' else x1.CORE*np.array([1.6,.8,.8,.8,.8])
        np.testing.assert_allclose(risk,expected,rtol=0,atol=1e-15)
        assert row.spy_fraction_in_equity==(.5 if cell[0]=='1' else 1.)
    m,base,guard=x2.load_frozen()
    assert m.dates[m.start]=='2008-06-02' and m.dates[-1]=='2026-11-30' and len(m.dates)-m.start==4654
    js(OUT/'inputs.json',dict(versions=sha(OUT/'versions.csv'),plan=PLAN,documents=pins,
        X1=x2.PIN,X2='441161e9c7c8375a2c3b620117e539532224a9cb',hashes=hashes,
        assets=x1.ASSETS,capital=engine.CAPITAL,sessions=4654,sample='seen',E42_used=False))
    return m,base,guard,versions


def build(m,guard,cells):
    spy=replace(m,returns=m.returns[:,:5],log_index=m.log_index[:,:5])
    fixed=x1.inner_mix(m)[0]
    mixed=x1.sleeve_market(m,fixed)
    books,monthly={},[]
    for cell in cells:
        market=mixed if cell[0]=='1' else spy
        split=[.5,.5] if cell[0]=='1' else [1.,0.]
        budget=x1.CORE if cell[1]=='0' else x1.CORE*np.array([1.6,.8,.8,.8,.8])
        book={}
        for t,(layers,eligible,_) in x1.relative_book(market,budget,guard).items():
            cov=pipe_a.estimate(market.returns,t)
            before_limits=x1.erc(cov,budget)
            np.testing.assert_allclose(x1.rc(before_limits,cov),budget,atol=2e-10,rtol=0)
            stages=[x1.expand(w,split) for w in layers]
            book[t]=stages[-1]
            final=book[t].copy()
            if guard[t]:final[4]*=.5
            groups=np.bincount(x1.GROUPS,weights=final)
            assert np.all(groups<=x1.CAPS+TOL) and final.min()>=0 and final.sum()<=1+TOL
            assert abs(final[0]-split[0]*groups[0])<TOL
            monthly.append(dict(cell=cell,route=CELLS[cell],date=m.dates[t],
                next_open=m.dates[t+1] if t+1<len(m.dates) else '',guard=guard[t],
                target_equity=groups[0],target_BIL=1.-final.sum(),RV10_winners=eligible.sum(),
                **{f'{stage}_{a}':v for stage,w in zip(('erc','momentum','gold','rv10','dbc'),[*stages,final],strict=True)
                   for a,v in zip(x1.ASSETS[:-1],w,strict=True)}))
        books[cell]=book
    return books,pd.DataFrame(monthly)


def verify_targets(m,base,guard,books,monthly):
    archived=pd.read_csv(x1.OUT/'hierarchical_allocation_audit.csv',float_precision='round_trip')
    fields=[c for c in monthly if c.startswith(('erc_','momentum_','gold_','rv10_','dbc_'))]+['target_equity','RV10_winners']
    errors={}
    for cell in ('00','01','10'):
        q=monthly[monthly.cell==cell]
        ref=archived[archived.route==CELLS[cell]]
        assert q.date.tolist()==ref.date.tolist() and len(q)==223
        errors[cell]=float(np.max(abs(q[fields].to_numpy()-ref[fields].to_numpy())))
        assert errors[cell]<3e-12
    for t,w in books['00'].items():
        np.testing.assert_allclose(w[:5],base.targets[t],rtol=0,atol=3e-13)
    return errors


def prefix_checks(m,guard,books,data):
    records=[]
    for day in ('2009-03-12','2015-08-25','2020-03-23','2022-10-20','2025-04-09'):
        n=m.dates.index(day)+1
        sliced={k:getattr(m,k)[:n] for k in ('dates','opens','closes','log_index','returns','cash_returns','bill_open','bill_close')}
        sub=replace(m,month_ends=tuple(t for t in m.month_ends if t<n-1),**sliced)
        g=guard_model.indicator_states(sub.log_index)['MA'][:,4]
        assert np.array_equal(g,guard[:n])
        prefix,_=build(sub,g,CELLS)
        for cell,book in prefix.items():
            for t,w in book.items():
                np.testing.assert_allclose(w,books[cell][t],rtol=0,atol=3e-12)
            f=x1.replay(sub,CELLS[cell],book,g,10)[0]
            error=max(abs(f.nav.to_numpy()-data[cell,10,'regular'][0].nav.to_numpy()[:len(f)]))
            assert error<1e-7
            records.append(dict(close=day,cell=cell,months=len(book),nav_error=error))
    save(OUT/'prefix.csv',pd.DataFrame(records))


def check_history(frame,orders,summary,ledger,trades,risk):
    key=(summary['route'],summary['bps'],summary['mode'])
    previous=trades.get_group(key)
    assert previous.execution_date.tolist()==orders.execution_date.tolist()
    assert previous.signal_date.tolist()==orders.signal_date.tolist()
    numeric=['fee','notional',*[f'{label}_{a}' for label in ('target','planned_shares','shares_delta')
                               for a in x1.ASSETS[:-1]]]
    order_error=np.max(abs(orders[numeric].to_numpy()-previous[numeric].to_numpy()))
    assert order_error<1e-6
    day_error=None
    if key[1:]==(10,'regular'):
        old=ledger.get_group(key)
        assert old.date.tolist()==frame.date.tolist()
        columns=['nav','cash','cost',*W]
        day_error=np.max(abs(old[columns].to_numpy()-frame[columns].to_numpy()))
        assert day_error<5e-8
        np.testing.assert_allclose(frame[W],old[W],atol=5e-12,rtol=0)
        np.testing.assert_allclose(frame.equity_euler,risk.get_group(key[0]).equity_Euler,atol=1e-10,rtol=0)
    return order_error,day_error


def replay(m,guard,books,versions,bank,reference,checks):
    def history(name):
        f=pd.read_csv(x1.OUT/name,float_precision='round_trip')
        return f[f.tier=='Raw'].groupby(['route','bps','mode'])
    ledger=history('daily_ledger_10bp.csv.gz')
    trades=history('executions.csv.gz')
    risk=pd.read_csv(x1.OUT/'daily_risk_ledger_10bp.csv.gz',float_precision='round_trip').groupby('route')
    returns=np.c_[m.returns,m.cash_returns]
    cov=np.stack([pipe_a.estimate(returns,t) for t in range(m.start,len(m.dates))])
    rf=m.cash_returns[m.start:]
    calendar={m.dates[t] for t in m.month_ends}
    spy_return=m.returns[m.start:,0]
    for cell,book in books.items():
        route=CELLS[cell]
        packet=None
        for fee,mode in FEES:
            f,o,p,funding=x1.replay(m,route,book,guard,fee,mode,packets=packet)
            if fee==10 and mode=='regular':packet=p
            assert funding<1e-7 and len(f)==4654
            w=f[W].to_numpy()
            component=w*np.einsum('nij,nj->ni',cov,w)
            f['equity_euler']=component[:,x1.EQ].sum(axis=1)/component.sum(axis=1)
            f['stock_close']=f.w_SPY+f.w_QQQ
            o['scheduled']=o.signal_date.isin(calendar)
            o['stock_target']=o.target_SPY+o.target_QQQ
            assert o.loc[o.scheduled,'stock_target'].max()<=.5+TOL
            t=f.t.to_numpy()
            units=w[:,:-1]*f.nav.to_numpy()[:,None]/m.closes[t]
            opening=units*m.opens[t]
            reserve=f.cash.to_numpy()*m.bill_open[t]/m.bill_close[t]
            f['stock_after_open']=opening[:,x1.EQ].sum(axis=1)/(opening.sum(axis=1)+reserve)
            o['stock_after_fill']=f.set_index('date').loc[o.execution_date,'stock_after_open'].to_numpy()
            o['stock_over_cap']=o.stock_target>.5+TOL
            assert o.scheduled.sum()==222
            r=metrics.returns(f)
            span=years(f.date)
            stats=metrics.risk_metrics(r,rf,span)
            base_ref=reference.loc['A0',fee,mode]
            es_cap=1.05*base_ref.daily_es95
            spy=reference.loc['SPY',fee,mode].cagr
            summary=dict(cell=cell,route=route,version=versions.at[cell,'version'],bps=fee,mode=mode,**stats,
                annual_turnover=f.turnover.sum()/span,fees=f.cost.sum(),stock_weight_actual=f.stock_close.mean(),
                stock_euler=f.equity_euler.mean(),BIL_actual=f.w_BIL.mean(),SPY_actual=f.w_SPY.mean(),QQQ_actual=f.w_QQQ.mean(),
                beta_spy=np.cov(r,spy_return,ddof=1)[0,1]/np.var(spy_return,ddof=1),
                scheduled_max=o.loc[o.scheduled,'stock_target'].max(),scheduled_above=int(o[o.scheduled].stock_over_cap.sum()),
                inherited_max=o.loc[~o.scheduled,'stock_target'].max(),inherited_above=int(o[~o.scheduled].stock_over_cap.sum()),
                post_trade_max=o.stock_after_fill.max(),post_trade_above=(o.stock_after_fill>.5+TOL).sum(),
                close_max=f.stock_close.max(),close_above=(f.stock_close>.5+TOL).sum(),order_cap_ok=not o.stock_over_cap.any(),
                strict_close_ok=not (f.stock_close>.5+TOL).any(),dd_ok=stats['max_drawdown']<=.157748,
                es95_limit=es_cap,es_ok=stats['daily_es95']<=es_cap,spy_cagr=spy,spy_gap=spy-stats['cagr'])
            if cell!='11':
                old=reference.loc[route,fee,mode]
                fields=[*stats,'annual_turnover','fees','stock_weight_actual','SPY_actual','QQQ_actual','BIL_actual','beta_spy']
                differences={s:abs(summary[s]-old[s]) for s in fields}
                assert differences.pop('fees')<1e-7 and max(differences.values())<2e-10,(cell,differences)
                err,daily=check_history(f,o,summary,ledger,trades,risk)
                checks.append(dict(cell=cell,bps=fee,mode=mode,metric_error=max(differences.values()),
                                   order_error=err,daily_error=daily,fee_error=abs(f.cost.sum()-old.fees)))
            summary.update(funding_error=funding,fees_error=abs(o.fee.sum()-f.cost.sum()))
            bank[cell,fee,mode]=f,o,summary


def effects(values):
    a,b,c,d=(values[cell] for cell in CELLS)
    cross=d-b-c+a
    np.testing.assert_allclose(d-a,(c-a)+(b-a)+cross,rtol=0,atol=1e-12)
    return dict(equity_25=c-a,equity_40=d-b,budget_SPY=b-a,budget_mix=d-c,interaction=cross,total=d-a)


def intervals(series,span):
    rows=[]
    n=len(series)
    cum=np.r_[0.,np.cumsum(np.tile(series,2))]
    for block in (63,21,126):
        lengths=np.minimum(block,n-np.arange(0,n,block))
        starts=np.random.default_rng(8008).integers(0,n,(10000,len(lengths)))
        draws=(cum[starts+lengths]-cum[starts]).sum(axis=1)/span
        lower,upper=np.quantile(draws,[.025,.975])
        rows.append(dict(block=block,draws=10000,seed=8008,estimate=series.sum()/span,
                         low=lower,high=upper,positive_share=(draws>0).mean()))
    return pd.DataFrame(rows)


def analyze(m,bank,table):
    dates,windows=slices(m)
    span=years(dates)
    rf=m.cash_returns[m.start:]
    summaries,daily,alignment,periods,removed=[],[],[],[],[]
    for fee,mode in FEES:
        frames={c:bank[c,fee,mode][0] for c in CELLS}
        raw={c:metrics.returns(f) for c,f in frames.items()}
        floor=min(raw.values(),key=lambda v:v.std(ddof=1))
        scaled={}
        for cell,r in raw.items():
            target,scale,_=metrics.match_scales(r,floor,rf)
            scaled[cell]=rf+scale*(r-rf)
            error=scaled[cell].std(ddof=1)-target
            assert abs(error)<1e-11 and 0.<=scale<=1.
            alignment.append(dict(cell=cell,bps=fee,mode=mode,k=scale,annual_target_vol=target*np.sqrt(252.),
                 residual_annual_vol=error*np.sqrt(252.),equal_cagr=metrics.cagr(scaled[cell],span)))
        net={c:np.log1p(r) for c,r in raw.items()}
        charges={c:-np.log1p(f.cost.to_numpy()/f.nav.to_numpy()) for c,f in frames.items()}
        gross={c:net[c]-charges[c] for c in CELLS}
        equal={c:np.log1p(v) for c,v in scaled.items()}
        parts=effects(net)
        before=effects(gross)
        cost=effects(charges)
        matched=effects(equal)
        cagr=effects({c:metrics.cagr(r,span) for c,r in raw.items()})
        for name,series in parts.items():
            np.testing.assert_allclose(series,before[name]+cost[name],rtol=0,atol=1e-14)
            summaries.append(dict(bps=fee,mode=mode,effect=name,annual_log=series.sum()/span,
                gross_log=before[name].sum()/span,fee_log=cost[name].sum()/span,
                equal_annual_log=matched[name].sum()/span,arithmetic_cagr_contrast=cagr[name]))
        daily.append(pd.DataFrame(dict(date=dates,bps=fee,mode=mode,**{'log_'+k:v for k,v in net.items()},
            **parts,gross_interaction=before['interaction'],fee_interaction=cost['interaction'],
            equal_vol_interaction=matched['interaction'])))
        interaction=parts['interaction']
        sections={'year':{},'stress':{}}
        for label,(take,kind) in windows.items():
            if label=='全期':continue
            kind='segment' if label in PERIODS else 'stress' if label in STRESS else 'year'
            if kind in sections:sections[kind][label]=interaction[take].sum()
            periods.append(dict(bps=fee,mode=mode,kind=kind,window=label,sessions=take.sum(),
                **{k:v[take].sum() for k,v in parts.items()},gross_interaction=before['interaction'][take].sum(),
                fee_interaction=cost['interaction'][take].sum()))
        for kind,stats in sections.items():
            peak=max(stats,key=stats.get)
            amount=max(0.,stats[peak])
            removed.append(dict(bps=fee,mode=mode,kind=kind,excluded=peak if amount else '',
                removed_log=amount,surviving_log=interaction.sum()-amount))
        if (fee,mode)==(10,'regular'):
            boot=intervals(interaction,span)
    save(OUT/'daily_effects.csv.gz',pd.concat(daily,ignore_index=True))
    save(OUT/'bootstrap.csv',boot)
    for name,data in [('effects',summaries),('equal_vol',alignment),('periods',periods),('leaveouts',removed)]:
        save(OUT/(name+'.csv'),pd.DataFrame(data))
    cross=pd.DataFrame(summaries).query('effect=="interaction"').set_index(['bps','mode']).annual_log
    main=cross.loc[10,'regular']
    segments=[q for q in periods if q['kind']=='segment' and q['mode']=='regular' and q['bps']==10]
    leave=[q for q in removed if q['mode']=='regular' and q['bps']==10]
    assert len(segments)==3 and len(leave)==2
    tests=dict(main_positive=main>0,interval_positive=boot.iloc[0].low>0,
          cost20_positive=cross.loc[20,'regular']>0,
          both_delays=all(cross.loc[10,mode]>0 for mode in x1.MODES[1:]),
          two_segments=sum(q['interaction']>0 for q in segments)>=2,
          leaveouts=all(q['surviving_log']>0 for q in leave))
    status='SUPPORTED' if all(tests.values()) else 'FAIL' if main<=0 else 'INSUFFICIENT'
    regular=table[table['mode']=='regular'].set_index(['cell','bps'])
    def gain(b,ref):
        return regular.loc[('11',b),'cagr']-regular.loc[(ref,b),'cagr']
    mix=regular.loc[[('11',10),('11',20)]]
    gates=dict(both_gain_10=all(gain(10,ref)>=.003 for ref in ('01','10')),
               both_gain_20=all(gain(20,ref)>0 for ref in ('01','10')),
               target_cap=mix.order_cap_ok.all(),drawdown=mix.dd_ok.all(),tail=mix.es_ok.all())
    js(OUT/'result.json',dict(work_item='AW-RR-LOOP-008',interaction=status,tests=tests,
            allocation='PASS' if all(gates.values()) else 'FAIL',gates=gates,
            strict_close_ok=mix.strict_close_ok.all(),sample='seen',promotion=None,
            disposition='DEVELOPMENT_ONLY' if status=='SUPPORTED' and all(gates.values()) else 'STOP'))


def main():
    m,base,guard,versions=inputs()
    ref=pd.read_csv(x1.OUT/'full_comparison.csv',float_precision='round_trip')
    ref=ref.query('tier=="Raw" and scope=="original" and window=="全期"').set_index(['route','bps','mode'])
    books,targets=build(m,guard,['00','01','10'])
    errors=verify_targets(m,base,guard,books,targets)
    bank,checks={},[]
    replay(m,guard,books,versions,bank,ref,checks)
    assert len(checks)==15
    js(OUT/'anchor_checks.json',dict(target_errors=errors,checks=checks))
    extra,detail=build(m,guard,['11'])
    replay(m,guard,extra,versions,bank,ref,checks)
    books.update(extra)
    prefix_checks(m,guard,books,bank)
    save(OUT/'targets.csv',pd.concat([targets,detail],ignore_index=True))
    assert len(bank)==20
    for idx,name in enumerate(('daily','orders')):
        frames=[v[idx].assign(cell=c,route=CELLS[c],bps=b,mode=mode) for (c,b,mode),v in bank.items()]
        save(OUT/(name+'.csv.gz'),pd.concat(frames,ignore_index=True))
    table=pd.DataFrame([v[2] for v in bank.values()])
    save(OUT/'comparison.csv',table)
    analyze(m,bank,table)


if __name__=='__main__':
    main()
