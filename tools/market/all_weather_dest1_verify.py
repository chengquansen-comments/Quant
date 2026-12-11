"""Recompute published DEST-1 results from frozen prices and serialized ledgers."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_dest0 as archive
from tools.market.all_weather_stage1r import js,s


ASSETS=['SPY','TLT','IEF','GLD','DBC','BIL']
CAPITAL=100_000.


def assert_close(x,y,tolerance=1e-10):
    np.testing.assert_allclose(x,y,rtol=0.,atol=tolerance)
    return float(np.max(np.abs(np.asarray(x)-np.asarray(y)),initial=0.))


def measures(r,b,n):
    nav=np.r_[1.,(1.+r).cumprod()]
    underwater=1.-nav/np.maximum.accumulate(nav)
    sorted_ret=sorted(r)
    tail=-sum(sorted_ret[:int(np.ceil(len(r)/20))])/int(np.ceil(len(r)/20))
    excess=r-b
    g=nav[-1]**(1/n)-1.
    return dict(cagr=g,volatility=np.sqrt(252.)*np.std(r,ddof=1),
                daily_es95=tail,max_drawdown=underwater.max(),calmar=g/underwater.max(),
                sharpe=np.sqrt(252.)*excess.mean()/np.std(excess,ddof=1))


def recheck(out):
    m,*_=s.frozen()
    attrs=['route','bps','tier','mode']
    daily=pd.read_csv(out/'daily_nav_and_holdings.csv.gz',dtype={'date':str})
    orders=pd.read_csv(out/'transfer_execution_audit.csv')
    scores=pd.read_csv(out/'four_route_comparison.csv')
    scores=scores[scores.window.eq('全期')].set_index(attrs+['comparison'])
    match=pd.read_csv(out/'risk_matching.csv').set_index(attrs+['comparison'])
    serialized=pd.read_csv(out/'common_transfer_schedule.csv')
    cuts=json.loads((out/'verdicts.json').read_text('utf8'))
    prior=pd.read_csv(archive.S0/'all_variants_daily_nav.csv.gz')
    report_dates=m.dates[m.start:]
    years=(pd.Timestamp(report_dates[-1])-pd.Timestamp(report_dates[0])).days/365.2425+1./365.2425
    panel=pd.DataFrame(m.opens,columns=ASSETS[:-1],index=m.dates)
    b=m.cash_returns[m.start:]
    bp_history={d:j for j,d in enumerate(m.dates)}
    reported={}
    fee_max=0.
    for key,f in daily.groupby(attrs,sort=True):
        route,bps,tier,mode=key
        assert f.date.to_list()==report_dates,len(f)
        assert_close(f[['w_'+a for a in ASSETS]].sum(axis=1),np.ones(len(f)))
        assert_close(f.cash/f.nav,f.w_BIL)
        a=f.nav.to_numpy()
        returns=a/np.r_[CAPITAL,a[:-1]]-1.
        if mode=='regular' and tier=='Raw' and route in ('D0','D1'):
            anchor=s.old.BASE if route=='D1' else 'NO-GOLD'
            assert_close(a,prior[f'{anchor}_{bps}bp'],2e-7)
        o=orders.loc[np.logical_and.reduce([orders[k].eq(v).to_numpy() for k,v in zip(attrs,key,strict=True)])]
        assert len(o)==o.execution_date.nunique()
        jump=1 if mode=='regular' else 2
        np.testing.assert_array_equal(o.execution_date.map(bp_history)-o.signal_date.map(bp_history),np.full(len(o),jump))
        fills=o[['shares_delta_'+j for j in ASSETS[:-1]]].to_numpy()*panel.loc[o.execution_date].to_numpy()
        dollar_fees=(np.abs(fills).sum(axis=1)+np.abs(fills.sum(axis=1)))*bps/10000.
        fee_max=max(fee_max,assert_close(dollar_fees,o.cost,5e-9))
        assert_close(o.cost.sum(),f.cost.sum(),5e-8)
        scalar=match.loc[(*key,'BIL_equal'),'k']
        pc=f.set_index('date')
        money=(pc.loc[o.execution_date,'nav']*pc.loc[o.execution_date,'w_BIL']).to_numpy()
        assert_close(money,pc.loc[o.execution_date,'cash'],5e-8)
        for scope,r in [('original',returns),('BIL_equal',b+scalar*(returns-b))]:
            expected=scores.loc[(*key,scope)]
            actual=measures(r,b,years)
            for k,v in actual.items():
                assert_close(v,expected[k])
            assert_close(expected.source_replayed_fees,f.cost.sum(),5e-8)
            for a in ASSETS:
                assert_close(expected['actual_ledger_'+a],f['w_'+a].mean())
            if bps==10 and tier=='Raw' and mode=='regular':
                reported.setdefault(route,{})[scope]=actual
    allowed=sum(z['status']!='BLOCKED' for z in cuts.values())
    assert daily.groupby(attrs).ngroups==allowed*18
    assert len(serialized)==223 and serialized.reached_5pp.sum()==188 and serialized.zero.sum()==11
    nodes=pd.read_csv(out/'node_quantities_audit.csv')
    for k,a in {'D0':None,'D1':'GLD','D2':'IEF','D3':'BIL'}.items():
        if cuts[k]['status']=='BLOCKED':
            continue
        u=nodes[nodes.route.eq(k)].merge(serialized,on='signal_date',validate='one_to_one')
        assert len(u)==223
        target=np.zeros((len(u),6))
        if a:
            target[:,1]=-u.original_TLT_to_GLD
            target[:,ASSETS.index(a)]=u.original_TLT_to_GLD
        assert_close(u[['after_'+q for q in ASSETS]].to_numpy()-u[['before_'+q for q in ASSETS]].to_numpy(),target)
        q=orders.loc[orders.route.eq(k)&orders.bps.eq(10)&orders.tier.eq('Raw')&orders['mode'].eq('regular')&orders.monthly_order]
        g=q.merge(serialized,left_on='signal_date',right_on='signal_date',validate='one_to_one')
        assert len(g) in (222,223)
        intended=np.zeros((len(g),6))
        if a:
            intended[:,1]=-g.original_TLT_to_GLD
            intended[:,ASSETS.index(a)]=g.original_TLT_to_GLD
        assert_close(g[['node_local_delta_'+a for a in ASSETS]],intended)
    by=pd.read_csv(out/'attribution.csv')
    assert_close(by.linked_residual,0.,1e-11)
    keysum=by[['linked_actual_'+a for a in ASSETS]].sum(axis=1)+by.linked_actual_net_fee
    assert_close(keysum,by.raw_cumulative_difference,1e-10)
    receipt=dict(status='PASS',sessions_per_ledger=4654,ledgers=allowed*18,
       official_targets=223,max_fill_fee_residual_usd=fee_max,verification='independently derived NAV/risk and route weights from published CSV, fills from frozen market open, archived D0/D1 NAV, and linked sleeve sums',
       primary_10bp=reported)
    js(out/'independent_recheck.json',receipt)
    return receipt


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=archive.OUT/'dest-1')
    args=parser.parse_args()
    print(recheck(args.out)['status'])


if __name__=='__main__':
    main()
