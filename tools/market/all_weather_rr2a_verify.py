"""Independently reconstruct the published portfolio cash and risky shares."""
from argparse import ArgumentParser
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_rr2a as rr
from tools.market.all_weather_stage1r import js,s


def recheck(out):
    m,*_=s.frozen()
    assets=rr.ASSETS
    daily=pd.read_csv(out/'daily_nav_and_holdings.csv.gz')
    fills=pd.read_csv(out/'orders_and_fees.csv.gz')
    comp=pd.read_csv(out/'backtest_comparison.csv')
    cmp=comp[comp.window.eq('全期')].set_index(['route','bps','tier','mode','scope'])
    scaling=pd.read_csv(out/'equal_risk_alignment.csv').set_index(['route','bps','tier','mode'])
    prior=pd.read_csv(s.FROZEN/'baseline_daily_ledger.csv.gz')
    dates=m.dates[m.start:]
    pos=dict(zip(dates,range(len(dates)),strict=True))
    calendar={d:i for i,d in enumerate(m.dates)}
    start=pd.Timestamp(dates[0])
    duration=((pd.Timestamp(dates[-1])-start).days+1)/365.2425
    opens=m.opens[m.start:]
    closes=m.closes[m.start:]
    carry0=m.bill_open[m.start:]/m.bill_close[m.start-1:-1]
    carry1=m.bill_close[m.start:]/m.bill_open[m.start:]
    keys=['route','bps','tier','mode']
    orders={k:x for k,x in fills.groupby(keys)}
    checked=[]
    for tag,df in daily.groupby(keys):
        assert df.date.tolist()==dates
        t=orders[tag]
        delta=t[['shares_delta_'+a for a in assets[:-1]]].to_numpy()
        fill_dates=t.execution_date.map(pos).to_numpy()
        assert len(fill_dates)==len(set(fill_dates))
        requested_delay=1 if tag[-1]=='regular' else 2
        np.testing.assert_array_equal(t.execution_date.map(calendar)-t.signal_date.map(calendar),requested_delay)
        transactions=np.zeros_like(opens)
        transactions[fill_dates]=delta
        cash=df.cash.to_numpy()
        buying=np.sum(transactions*opens,axis=1)
        shares=np.cumsum(transactions,axis=0)
        gross=np.sum(abs(transactions*opens),axis=1)+abs(buying)
        costs=gross*tag[1]/10_000.
        eq_cash=(np.r_[100000.,cash[:-1]]*carry0-buying-costs)*carry1
        np.testing.assert_allclose(costs,df.cost,rtol=1e-11,atol=1e-9)
        np.testing.assert_allclose(cash,eq_cash,rtol=0.,atol=2e-8)
        valued=shares*closes
        nav=valued.sum(axis=1)+eq_cash
        np.testing.assert_allclose(nav,df.nav,rtol=0.,atol=2e-7)
        np.testing.assert_allclose(np.c_[valued,cash]/nav[:,None],df[['w_'+a for a in assets]],rtol=0.,atol=2e-12)
        assert shares.min()>=-1e-10 and cash.min()>=0.
        returns=nav/np.r_[100000.,nav[:-1]]-1.
        np.testing.assert_allclose(returns,df.daily_return,atol=2e-12,rtol=0.)
        if tag==('A0',10,'Raw','regular'):
            np.testing.assert_allclose(nav,prior.nav,rtol=0.,atol=2e-7)
        k=scaling.loc[tag]
        scopes=[('original',returns)]
        if k.feasible:
            cash_returns=m.cash_returns[m.start:]
            scopes.append(('BIL_equal',cash_returns+k.k*(returns-cash_returns)))
        for scope,r in scopes:
            path=np.r_[1.,np.cumprod(1.+r)]
            mdd=np.max(1.-path/np.maximum.accumulate(path))
            cr=path[-1]**(1./duration)-1.
            real=r.std(ddof=1)*np.sqrt(252.)
            z=cmp.loc[(*tag,scope)]
            np.testing.assert_allclose([mdd,cr,real],[z.max_drawdown,z.cagr,z.volatility],rtol=0.,atol=2e-11)
        checked.append([max(abs(nav-df.nav)),max(abs(eq_cash-cash)),max(abs(costs-df.cost))])
    rc=pd.read_csv(out/'daily_euler_contributions.csv.gz')
    np.testing.assert_allclose(rc[['risk_share_'+a for a in assets]].sum(axis=1),1.,rtol=0.,atol=2e-12)
    contribution=pd.read_csv(out/'return_attribution.csv')
    np.testing.assert_allclose(contribution[list(assets)+['trade_cost']].sum(axis=1),
          contribution.compounded_total_difference,atol=2e-11,rtol=0.)
    p=pd.read_csv(out/'monthly_budget_and_targets.csv')
    np.testing.assert_allclose(p.groupby(['route','signal_date']).budget.sum(),1.,atol=2e-14,rtol=0.)
    x=np.asarray(checked).max(axis=0)
    result=dict(status='PASS',ledgers=len(checked),trades=len(fills),anchor='ERC100-M4375@1.2.0',
          dates_per_ledger=len(dates),max_NAV_reconstruction_error_USD=x[0],
          max_cash_reconstruction_error_USD=x[1],max_fill_fee_error_USD=x[2],
          risk_contribution_days=len(rc),linked_attribution_windows=len(contribution),
          verification='independent share changes, prices and BIL interest from serialized ledger; yearly primary metrics and archived A0')
    js(out/'independent_recheck.json',result)
    return result


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=rr.OUT)
    args=parser.parse_args()
    print(recheck(args.out))


if __name__=='__main__':
    main()
