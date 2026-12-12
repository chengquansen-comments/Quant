"""Common January 2012 start. Warm up original rules on prior observations."""
import argparse
from dataclasses import replace
import json

import numpy as np
import pandas as pd

from tools.market import all_weather_awrr_alpha as alpha
from tools.market import all_weather_awrr_batch as legacy
from tools.market import all_weather_awrr_batch_execution as batch
from tools.market.all_weather_awrr_skip_support import verified
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_stage1r import js,sha,years
from tools.market.all_weather_v21 import metrics


OUT=alpha.OUT.parent/'history-2012'
START='2012-01-03'
FIRST_SIGNAL='2011-12-30'
ARCHIVE=alpha.ROOT/'data/local/market_research/aw_rr_span2006'


def extend_factors():
    """Use only the pre-2014 segment of the later retrieval. Preserve original overlapping returns."""
    path=alpha.OUT/'factor_prices.csv.gz'
    source=json.loads((alpha.OUT/'input_receipt.json').read_text('utf8'))
    assert sha(path)==source['files'][path.relative_to(alpha.ROOT).as_posix()]
    prior=pd.read_csv(path,float_precision='round_trip').set_index('date')
    dates=legacy.load().dates
    dates=dates[dates.index('2010-12-01'):]
    panel=pd.DataFrame(index=dates)
    receipts=[]
    for s in alpha.FACTORS:
        meta=json.loads((ARCHIVE/(s+'.json')).read_text('utf8'))
        fresh,_=legacy.adjusted(ARCHIVE/(s+'.json.gz'),s,meta['sha256'])
        first=prior.index[0]
        scale=prior.at[first,'close_'+s]/fresh.at[first,'close']
        for col in ('open','close','volume'):
            key=col+'_'+s
            panel[key]=fresh[col].reindex(dates)*(1. if col=='volume' else scale)
            panel.loc[first:,key]=prior[key]
        available=panel['close_'+s].first_valid_index()
        actual=panel.loc[available:,['open_'+s,'close_'+s,'volume_'+s]]
        assert np.isfinite(actual.to_numpy()).all() and (actual.iloc[:,:2]>0.).all().all()
        receipts.append(dict(asset=s,first_price_in_panel=available,original_archive_from=first,
                             zero_volume=int(actual['volume_'+s].eq(0).sum()),**meta))
    panel.index.name='date'
    panel.to_csv(OUT/'factor_data.csv.gz',compression={'method':'gzip','mtime':0})
    save(OUT/'factor_sources.csv',pd.DataFrame(receipts))
    js(OUT/'inputs.json',dict(protocol='c242df9ad273422ed945ad3f683e8aa94f51ae99',
        prior_commit='a3fb56acd0e677eab147c043ac67c67f18efa4f8',
        source_files={p.relative_to(alpha.ROOT).as_posix():sha(p) for p in [
            legacy.OUT/'panel.csv.gz',legacy.OUT/'base_targets.csv',path,alpha.OUT/'targets.csv',
            verified('paths/A0-targets.csv'),OUT/'protocol.json',OUT/'versions.csv',
            OUT/'factor_data.csv.gz',OUT/'factor_sources.csv']}))


def build():
    spec=json.loads((OUT/'inputs.json').read_text('utf8'))
    for name,h in spec['source_files'].items():
        assert sha(alpha.ROOT/name)==h,name
    data=legacy.load()
    start=data.dates.index(START)
    assert data.dates[start-1]==FIRST_SIGNAL and data.dates[-1]=='2026-11-30'
    start_mf=data.short
    marks=[t for t in data.book if t>=start-1]
    assert len(marks)==179
    # Keep the pre-2012 credit state and its run length. There is no pre-2012 invested capital.
    credit=legacy.credit_score(data,63).set_index('date')
    prices=pd.read_csv(legacy.OUT/'panel.csv.gz',float_precision='round_trip').set_index('date')
    factor=pd.read_csv(OUT/'factor_data.csv.gz',float_precision='round_trip').set_index('date')
    prices=prices.join(factor,how='left')
    availability={s:data.dates.index(prices['close_'+s].first_valid_index()) for s in alpha.SYMBOLS}
    cutoff=max(availability[s] for s in alpha.FACTORS)+252
    ready=next(t for t in marks if t>=cutoff)
    assert data.dates[ready+1]=='2014-08-01'
    # Missing prices are masked from allocation. Unit marks only pad inactive, zero-share columns.
    def field(col):
        return prices[[col+'_'+s for s in alpha.SYMBOLS]].fillna(1.).to_numpy()
    model=replace(data,opens=field('open'),closes=field('close'),start=start)
    model.bill_close=data.closes[:,-1]
    model.bill_open=data.opens[:,-1]
    base={t:np.r_[data.book[t][:6],np.zeros(len(alpha.SYMBOLS)-6)] for t in marks}
    anchor=pd.read_csv(verified('paths/A0-targets.csv'),float_precision='round_trip').set_index('date')
    a0={}
    for t in marks:
        row=anchor.loc[data.dates[t]]
        w=np.zeros(len(alpha.SYMBOLS))
        w[:5]=[row.Equity,row.TLT,row.IEF,row.GLD,row.DBC*(2 if data.guard[t] else 1)]
        a0[t]=w
    versions=pd.read_csv(OUT/'versions.csv').set_index('route')
    late=set(versions[versions.activation=='factor_ready'].index)
    subset={t:base[t] for t in marks if t>=ready}
    complete=alpha.build(model,data.guard,subset,a0,write=False)
    books={k:{} for k in versions.index}
    rows=[]
    phases={}
    for key,row in versions.iterrows():
        phases[key]=ready+1 if key in late else start_mf if key=='MF' else start
    for t in marks:
        date=data.dates[t]
        w=base[t]
        raw,_,_=legacy.allocation(data,t,data.book[t],credit.at[date,'retain'])
        early={'B':w,'A0':a0[t],'CASH':.8*w,'HALF-SPY':w.copy(),'CARRY':.8*w,'RATES':.8*w}
        early['HALF-SPY'][0]+=w[5]/2
        early['HALF-SPY'][5]*=.5
        early['CARRY'][[11,12]]+=.1
        early['RATES'][[1,2]]+=.1
        for s in ('TLT','IEF','GLD','DBC'):
            dropped=w.copy()
            dropped[alpha.IDX[s]]=0.
            early['NO-'+s]=dropped
        for k,source in [('TREND','TREND'),('HOLD','PASSIVE')]:
            early[k]=np.array([raw[source][legacy.INDEX[s]] if s in legacy.INDEX else 0. for s in alpha.SYMBOLS])
        if t==marks[0]:early['SPY']=np.eye(1,len(w))[0]
        for key,record in versions.iterrows():
            if key=='SPY' and t!=marks[0]:continue
            if record.family=='010_015':
                goal=legacy.cap(raw.get(record.source_route,data.book[t]))
                names=legacy.SYMS
                assert not (key=='MF' and t<start_mf-1 and goal[-2:].sum()>0)
            else:
                names=alpha.SYMBOLS
                if t>=ready:
                    goal=complete[key][t]
                    if key in early:np.testing.assert_allclose(goal,alpha.cap(early[key]),atol=1e-12,rtol=0)
                elif key in late:goal=w.copy()
                elif key=='SPY':goal=early[key]
                else:goal=alpha.cap(early[key])
                assert not any(goal[j] and t<availability[s] for j,s in enumerate(names))
            assert goal.min()>=0. and goal.sum()<=1.+1e-10
            books[key][t]=goal
            actual=goal.copy()
            if data.guard[t]:actual[4]*=.5
            rows.append(dict(route=key,date=date,open=data.dates[t+1],using_parent=t+1<phases[key],
                   pre_DBC=goal[4],BIL=1.-actual.sum(),**dict(zip(names,actual,strict=True))))
    targets=pd.DataFrame(rows)
    archived=pd.read_csv(alpha.OUT/'targets.csv')
    check=targets[targets.route.isin(complete)&targets.date.ge('2015-12-31')&targets.route.ne('SPY')]
    cols=list(alpha.FULL)
    actual=check.set_index(['date','route'])[cols].sort_index()
    original=archived[archived.route.ne('SPY')].set_index(['date','route'])[cols].sort_index()
    assert actual.index.equals(original.index)
    np.testing.assert_allclose(actual,original,rtol=0,atol=1e-11)
    save(OUT/'targets.csv',targets)
    save(OUT/'activation.csv',pd.DataFrame([dict(route=k,version=versions.at[k,'version'],
         first_account_open=START,first_strategy_open=data.dates[v],initial_B_days=v-start) for k,v in phases.items()]))
    old=replace(data,start=start,short=start,closes=np.nan_to_num(data.closes,nan=1.),
                opens=np.nan_to_num(data.opens,nan=1.),volume=np.nan_to_num(data.volume,nan=0.))
    return model,old,books,versions,phases,prices


def run():
    model,old,books,versions,phases,prices=build()
    output,annual,limits,stress,leaveouts,relative=[],[],[],[],[],[]
    dates=pd.Series(old.dates[old.start:])
    duration=years(dates)
    rf=old.closes[old.start:,-1]/old.closes[old.start-1:-1,-1]-1.
    assert dates.iloc[0]==START and len(dates)==3749
    (OUT/'daily').mkdir(exist_ok=True)
    (OUT/'orders').mkdir(exist_ok=True)
    bank={}
    equities={alpha.SYMBOLS[i] for i in alpha.STOCK} | {legacy.SYMS[i] for i in legacy.STOCK}
    for k,book in books.items():
        active=versions.at[k,'family']=='016_021'
        packets=None
        paths,orders=[],[]
        for fee,mode in alpha.SCENARIOS:
            if active:
                f,o,p,error=alpha.replay(model,model.guard,book,k,fee,mode,packets)
                symbols=alpha.SYMBOLS
                o=o.rename(columns={'signal':'signal_date','trade':'execution_date'})
                for s in symbols[6:]:
                    traded=o.loc[o['change_'+s].abs()>1e-7,'execution_date']
                    assert prices.loc[traded,'volume_'+s].gt(0).all(),(k,s)
            else:
                f,o,p,audit=batch.replay(old,book,versions.at[k,'source_route'],fee,mode,packets)
                error=audit['funding_error']
                symbols=legacy.SYMS if k=='MF' else legacy.SYMS[:-2]
            if fee==10 and mode=='regular':packets=p
            assert f.date.tolist()==dates.tolist() and o.signal_date.iloc[0]==FIRST_SIGNAL
            assert abs(f.cost.sum()-o.fee.sum())<1e-7 and error<1e-7
            assert f.cash.min()>=0.
            np.testing.assert_allclose(f[['w_'+s for s in [*symbols,'BIL']]].sum(axis=1),1.,rtol=0,atol=2e-12)
            ret=metrics.returns(f)
            bank[k,fee,mode]=ret
            if phases[k]>old.start:
                n=phases[k]-old.start
                np.testing.assert_allclose(ret[:n],bank['B',fee,mode][:n],atol=1e-12,rtol=0)
            summary=metrics.risk_metrics(ret,rf,duration)
            output.append(dict(route=k,version=versions.at[k,'version'],bps=fee,mode=mode,
                first=dates.iloc[0],last=dates.iloc[-1],days=len(dates),strategy_from=old.dates[phases[k]],
                **summary,end_value=f.nav.iloc[-1],turnover=f.turnover.iloc[1:].sum()/duration,fees=f.cost.sum(),
                stock=f[['w_'+s for s in symbols if s in equities]].sum(axis=1).mean(),cash=f.w_BIL.mean()))
            limits.append(dict(route=k,bps=fee,mode=mode,fee_error=abs(f.cost.sum()-o.fee.sum()),max_nav_error=error,
                    min_cash=f.cash.min(),orders=len(o),first_execution=o.execution_date.iloc[0]))
            paths.append(f.assign(bps=fee,mode=mode))
            orders.append(o.assign(bps=fee,mode=mode))
            if mode!='regular':continue
            for year in dates.str[:4].unique():
                use=dates.str.startswith(year).to_numpy()
                stats=metrics.risk_metrics(ret[use],rf[use],years(dates[use]))
                annual.append(dict(route=k,bps=fee,year=year,return_total=stats['return_total'],
                                   within_year_drawdown=stats['max_drawdown']))
            for label,first,last in [('early','2012','2015-12-31'),('post2016','2016','2026-11-30'),
                ('covid','2020-02-19','2020-03-23'),('inflation','2022','2022-12-31'),
                ('recent','2023','2026-11-30'),('own_rule',old.dates[phases[k]],dates.iloc[-1])]:
                take=dates.between(first,last).to_numpy()
                stress.append(dict(route=k,bps=fee,window=label,first=dates[take].iloc[0],last=dates[take].iloc[-1],
                    **metrics.risk_metrics(ret[take],rf[take],years(dates[take]))))
        save(OUT/'daily'/(k+'.csv.gz'),pd.concat(paths,ignore_index=True))
        save(OUT/'orders'/(k+'.csv.gz'),pd.concat(orders,ignore_index=True))
    table=pd.DataFrame(output)
    for (fee,mode),q in table.groupby(['bps','mode']):
        spy=bank['SPY',fee,mode]
        b=bank['B',fee,mode]
        cap=q.loc[q.route.eq('A0'),'daily_es95'].iloc[0]*1.05
        table.loc[q.index,'es_limit']=cap
        table.loc[q.index,'spy_gap']=metrics.cagr(spy,duration)-q.cagr
        for k in books:
            r=bank[k,fee,mode]
            log=np.log1p(r)-np.log1p(b)
            relative.append(dict(route=k,bps=fee,mode=mode,cagr_delta=metrics.cagr(r,duration)-metrics.cagr(b,duration),
                               **metrics.same_risk(r,b,rf,duration)))
            if mode!='regular':continue
            for year in dates.str[:4].unique():
                use=dates.str.startswith(year).to_numpy()
                leaveouts.append(dict(route=k,bps=fee,year=year,log_contribution=log[use].sum(),
                      remaining_log_edge=log[~use].sum(),full_log_edge=log.sum()))
    table['risk_ok']=(table.max_drawdown<=.157748)&(table.daily_es95<=table.es_limit)
    table['terminal']=table.risk_ok&(table.spy_gap<0)&(table.calmar>=.7207)
    for name,rows in [('comparison',table),('annual',annual),('checks',limits),('periods',stress),
                      ('year_influence',leaveouts),('vs_B',relative)]:
        save(OUT/(name+'.csv'),pd.DataFrame(rows))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--prepare',action='store_true')
    if parser.parse_args().prepare:extend_factors()
    run()
