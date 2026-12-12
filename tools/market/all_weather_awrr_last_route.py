"""LOOP-004. Use only matured returns of branches starting in a replicable base account."""
from collections import Counter
from dataclasses import replace
import json

import numpy as np
import pandas as pd

from tools.market import all_weather_awrr_switch_space as prior
from tools.market.all_weather_awrr_skip_support import FULL, load_inputs, verified
from tools.market.all_weather_dest1_analysis import PERIODS, STRESS, slices
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_stage1r import js, sha, years
from tools.market.all_weather_v21 import engine, metrics


OUT = prior.OUT.parent / '004'
PLAN = '5b43f14ad5f84e6d971bd41fc80ddbf19b240e01'
VERSION = 'RR004-LAST@1.0.0'
INPUTS = {
    'input_checks.json': '573aaae23a9b39a7d6d880f2c837d9e5389fd3342dd10d32f548c1f1b75ffd2b',
    'eligibility.csv': 'f615a3e2558f61b7e0694b542e3cd7782fb18817701a909aabd0a1c3603430c1',
    'daily.csv.gz': 'f03cea408f20a86cf087933c2a1f9c701f6ccc5bf30f118887591c98ee4addc3',
    'comparison.csv': '552deaac1f4a0b320a674cbcfb06884427ae49c72d3ac5da2e124277e6141db4',
    'contrasts.csv': 'c65ba4608187d47636052cc45fddd13abf12c93c0b1dd0328631ad98e00da71c',
}


def audited_inputs(m, guard, cov, limits):
    for file, checksum in INPUTS.items():
        assert sha(prior.OUT/file) == checksum, file
    upstream = json.loads((prior.OUT/'input_checks.json').read_text('utf8'))
    for name, checksum in upstream['files'].items():
        assert sha(verified(name)) == checksum
    targets = pd.read_csv(prior.OUT/'eligibility.csv',float_precision='round_trip')
    marks = [t for t in m.month_ends if t+1 < len(m.dates)]
    books = {}
    eligible = {}
    for t, (date,rows) in zip(marks,targets.groupby('date'),strict=True):
        assert date == m.dates[t] and list(rows.path) == list(prior.SOURCES)
        current = {}
        ceiling = rows.iloc[0].forecast_vol
        for row in rows.itertuples():
            w = np.array([getattr(row,n) for n in FULL])
            component = w * (cov[t] @ w)
            share = component[prior.EQ].sum()/component[:-1].sum()
            vol = np.sqrt(component.sum())
            np.testing.assert_allclose([share,vol,w.sum()],[row.stock_rc,row.forecast_vol,1.],rtol=0,atol=1e-10)
            assert share<=limits[t]+prior.TOL and row.dbc_protected==bool(guard[t])
            pre = w[:-1].copy()
            if guard[t]:
                pre[4] *= 2.
            assert pre.sum()<=1.+prior.TOL and pre.min()>=0.
            assert (np.bincount(prior.GROUPS,weights=pre)<=prior.ROUTE_CAPS+prior.TOL).all()
            assert row.eligible == (vol<=ceiling+prior.TOL)
            if row.eligible:
                current[row.path]=pre
        books[t]=current
        eligible[t]=''.join(current)
    assert Counter(eligible.values())=={'BMT':159,'BT':41,'BM':9,'B':13}
    return books


def observe_and_choose(m, guard, books):
    """Advance B every month. Close the previous observation before selecting the next target."""
    state=prior.Account(np.zeros(6),engine.CAPITAL,engine.CAPITAL)
    observations,selection,snapshots=[],[],[]
    previous={}
    dates=list(books)
    for i,t in enumerate(dates):
        common=''.join(k for k in books[t] if k in previous)
        winner=max(common,key=previous.get) if common else 'B'
        selection.append(dict(t=t,signal=m.dates[t],eligible=''.join(books[t]),intersection=common,
                  previous_signal=m.dates[dates[i-1]] if i else '',selected=winner,
                  **{'score_'+k:previous.get(k) for k in prior.SOURCES}))
        stop=dates[i+1] if i+1<len(dates) else len(m.dates)-1
        if stop==t:
            break
        previous={}
        outcomes={}
        for key,pre in books[t].items():
            account,_,fees,_=prior.branch(m,guard,t,stop,pre,state)
            value=np.log(account.nav/state.nav)
            previous[key]=value
            outcomes[key]=account
            observations.append(dict(signal=m.dates[t],first_open=m.dates[t+1],mature_at=m.dates[stop],path=key,
                initial_nav=state.nav,initial_BIL=state.cash,closing_nav=account.nav,fees=fees,log_return=value,
                **{'initial_'+n:x for n,x in zip(FULL[:-1],state.shares,strict=True)}))
        state=outcomes['B']
        snapshots.append(dict(date=m.dates[stop],nav=state.nav,cash=state.cash,
                   **{'w_'+a:v for a,v in zip(FULL[:-1],state.shares*m.closes[stop]/state.nav,strict=True)}))
    return pd.DataFrame(observations),pd.DataFrame(selection),pd.DataFrame(snapshots)


def verify_information(m,guard,books,decisions,snapshots):
    b=pd.read_csv(verified('fixed-scale/paths/S95-RB40.csv.gz'),float_precision='round_trip')
    b=b.query('bps==10 and mode=="regular"').set_index('date').loc[snapshots.date]
    cols=['nav','cash',*['w_'+a for a in FULL[:-1]]]
    differences=(snapshots[cols]-b[cols].reset_index(drop=True)).abs().max()
    assert differences.max()<2e-7 and differences.iloc[2:].max()<1e-11
    assert Counter(decisions.intersection.iloc[1:])=={'BMT':132,'BT':57,'BM':8,'B':24}
    prefix=[]
    for i in (1,24,72,120,168,216,221):
        stop=int(decisions.iloc[i].t)
        partial=replace(m,dates=m.dates[:stop+1],opens=m.opens[:stop+1],closes=m.closes[:stop+1],
                        bill_open=m.bill_open[:stop+1],bill_close=m.bill_close[:stop+1])
        truncated={t:w for t,w in books.items() if t<=stop}
        _,computed,_=observe_and_choose(partial,guard[:stop+1],truncated)
        pd.testing.assert_frame_equal(computed,decisions.iloc[:i+1],check_exact=True,check_dtype=False)
        prefix.append(dict(close=m.dates[stop],checked_decisions=len(computed),exact=True))
    return dict(snapshot_max_errors=differences.to_dict(),prefix=prefix)


def score(observations,decisions):
    """Estimate timing value against a within-set permutation expectation, preserving calendar gaps."""
    selection=decisions.iloc[1:].reset_index(drop=True)
    outcomes=observations.pivot(index='signal',columns='path',values='log_return').loc[selection.signal]
    rng=np.random.default_rng(4004)
    n=len(selection)
    starts=rng.integers(0,n,(10000,(n+5)//6))
    idx=((starts[:,:,None]+np.arange(6))%n).reshape(10000,-1)[:,:n]
    indices=np.vstack([np.arange(n),idx])
    total=np.zeros(len(indices))
    weight=np.zeros(len(indices))
    summaries=[]
    for group in ('BMT','BT','BM'):
        codes=list(group)
        mask=selection.intersection.eq(group).to_numpy()
        chosen=selection.selected.to_numpy()[:,None]==np.array(codes)
        labels=outcomes[codes].to_numpy()
        assert np.isfinite(labels[mask]).all() and chosen[mask].sum()==mask.sum()
        selected_label=np.where(mask,np.where(chosen,labels,0.).sum(axis=1),0.)
        count=mask[indices].sum(axis=1)
        observed=selected_label[indices].sum(axis=1)
        benchmark=np.zeros(len(indices))
        mix={}
        for j,k in enumerate(codes):
            times=(chosen[:,j]&mask)[indices].sum(axis=1)
            returns=np.where(mask,labels[:,j],0.)[indices].sum(axis=1)
            benchmark+=times*returns/np.maximum(count,1)
            mix['selected_'+k]=int(times[0])
        total+=observed-benchmark
        weight+=count
        summaries.append(dict(group=group,months=int(count[0]),**mix,selected_mean=observed[0]/count[0],
                 neutral_mean=benchmark[0]/count[0],timing_delta=(observed[0]-benchmark[0])/count[0],
                 delta_vs_B=np.mean(selected_label[mask]-labels[mask,0]),
                 win_rate_vs_B=np.mean(selected_label[mask]>labels[mask,0]),
                 best_hit_rate=np.mean(selected_label[mask]==labels[mask].max(axis=1)),
                 choice_count=int(selection.loc[mask,'selected'].nunique())))
    assert weight[0]==197 and np.all(weight>0)
    estimates=total/weight
    low,high=np.quantile(estimates[1:],[.025,.975])
    status='SUPPORTED' if low>0 else 'INSUFFICIENT' if estimates[0]>0 else 'FAIL'
    if all(g['choice_count']==1 for g in summaries):
        status='NOT_IDENTIFIED'
    save(OUT/'prediction_groups.csv',pd.DataFrame(summaries))
    return dict(status=status,months=int(weight[0]),mean_log_edge=estimates[0],low95=low,high95=high,
                seed=4004,block_months=6,draws=10000)


def account_test(m,guard,books,decisions):
    d,windows=slices(m)
    rf=m.cash_returns[m.start:]
    duration=years(d)
    table=pd.read_csv(prior.OUT/'comparison.csv').set_index(['route','bps'])
    contrasts=pd.read_csv(prior.OUT/'contrasts.csv').set_index('bps')
    archived=pd.read_csv(prior.OUT/'daily.csv.gz',float_precision='round_trip')
    # The continuous account receives only the choices already made at the preceding close.
    targets={q.t:books[q.t][q.selected] for q in decisions.itertuples()}
    ledgers,orders,results,periods=[],[],[],[]
    for bps in prior.COSTS:
        perf={}
        for code in ('B','M','T','LAST'):
            book=targets if code=='LAST' else {t:options.get(code,options['B']) for t,options in books.items()}
            f,o,_,residual=prior.x1.replay(m,code,book,guard,bps)
            r=metrics.returns(f)
            perf[code]=metrics.risk_metrics(r,rf,duration)
            if code!='LAST':
                old=archived[(archived.route==code)&(archived.bps==bps)]
                assert list(old.date)==list(f.date)
                np.testing.assert_allclose(f.nav,old.nav,atol=2e-7,rtol=0)
                assert abs(perf[code]['cagr']-table.loc[(code,bps),'cagr'])<1e-10
                continue
            assert residual<1e-7
            strong=max(('B','M','T'),key=lambda x:perf[x]['cagr'])
            ref=archived[(archived.route==strong)&(archived.bps==bps)]
            base=perf['B']['cagr']
            spy=contrasts.loc[bps,'spy_cagr']
            ideal=contrasts.loc[bps,'oracle_cagr']
            candidate=perf[code]['cagr']
            es_cap=table.loc[('B',bps),'es95_limit']
            diff=np.log1p(r)-np.log1p(metrics.returns(ref))
            fee_log=np.log1p(ref.cost.to_numpy()/ref.nav.to_numpy())-np.log1p(f.cost.to_numpy()/f.nav.to_numpy())
            holdings_log=diff-fee_log
            assert abs(diff.sum()-duration*(np.log1p(candidate)-np.log1p(perf[strong]['cagr'])))<1e-10
            results.append(dict(bps=bps,version=VERSION,**perf[code],es_cap=es_cap,reference=strong,
                 ref_cagr=perf[strong]['cagr'],cagr_delta=candidate-perf[strong]['cagr'],spy_cagr=spy,
                 gap_to_spy=spy-candidate,gap_closed=(candidate-base)/(spy-base),
                 oracle_capture=(candidate-base)/(ideal-base),switches=int(decisions.selected.ne(decisions.selected.shift()).sum()-1),
                 fees_usd=f.cost.sum(),annual_turnover=f.turnover.iloc[1:].sum()/duration,
                 ref_fees_usd=ref.cost.sum(),ref_turnover=ref.turnover.iloc[1:].sum()/duration,max_cash_error=residual,
                 annual_gross_log_edge=holdings_log.sum()/duration,annual_fee_log_edge=fee_log.sum()/duration,
                 annual_net_log_edge=diff.sum()/duration))
            for label,(take,kind) in windows.items():
                if label=='全期':
                    continue
                periods.append(dict(bps=bps,window=label,kind='segment' if label in PERIODS else 'stress' if label in STRESS else kind,
                    log_edge=diff[take].sum(),remaining_log_edge=diff[~take].sum(),sessions=take.sum()))
            ledgers.append(f.assign(bps=bps))
            orders.append(o.assign(bps=bps))
    save(OUT/'daily.csv.gz',pd.concat(ledgers,ignore_index=True))
    save(OUT/'orders.csv.gz',pd.concat(orders,ignore_index=True))
    paired=pd.DataFrame(results).set_index('bps')
    save(OUT/'comparison.csv',paired.reset_index())
    frame=pd.DataFrame(periods)
    save(OUT/'periods.csv',frame)
    primary=frame[frame.bps==10]
    largest=primary.loc[primary.groupby('kind').log_edge.idxmax()]
    removed=largest[largest.kind.isin(['calendar_year','stress'])]
    assert len(removed)==2
    gates=dict(gain_10bp=paired.loc[10,'cagr_delta']>=.003,positive_20bp=paired.loc[20,'cagr_delta']>0,
               drawdown=(paired.max_drawdown<=.157748).all(),tail=(paired.daily_es95<=paired.es_cap).all(),
               segments=(primary[primary.kind=='segment'].log_edge>0).sum()>=2,
               leaveouts=(removed.remaining_log_edge>0).all())
    return dict(status='SUPPORTED' if all(gates.values()) else 'FAIL',gates=gates,
                largest_contributors=removed.to_dict(orient='records'))


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    m,guard,_,cov,limits=load_inputs()
    books=audited_inputs(m,guard,cov,limits)
    observations,decisions,snapshots=observe_and_choose(m,guard,books)
    audit=verify_information(m,guard,books,decisions,snapshots)
    js(OUT/'input_checks.json',dict(plan=PLAN,prior_commit='5da1245d4aee1558bd413ab308ee1f1bb9f9fbd4',
                                  files=INPUTS,**audit))
    save(OUT/'observations.csv',observations)
    save(OUT/'decisions.csv',decisions.drop(columns='t'))
    save(OUT/'base_snapshots.csv',snapshots)
    prediction=score(observations,decisions)
    account=account_test(m,guard,books,decisions)
    passed=prediction['status']==account['status']=='SUPPORTED'
    js(OUT/'result.json',dict(version=VERSION,prediction=prediction,account=account,
                 disposition='DEVELOPMENT_ONLY' if passed else 'STOP',sample='seen',promoted=False))


if __name__=='__main__':
    main()
