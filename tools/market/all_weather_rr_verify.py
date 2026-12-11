"""Independently reconcile RR predictions, maturity, capital and risk identities."""
from argparse import ArgumentParser
from pathlib import Path
import json

import numpy as np
import pandas as pd

from tools.market import all_weather_rr as rr
from tools.market.all_weather_rr_forecast import FEATURES,features
from tools.market.all_weather_stage1r import js


def verify(out):
    def read(name):
        return pd.read_csv(out/(name+'.csv'))
    v=json.loads((out/'prediction_verdict.json').read_text('utf8'))
    m,bars=rr.inputs(out)
    ledger=read('walk_forward_predictions')
    valid=ledger.mature
    idx={d:i for i,d in enumerate(m.dates)}
    assert not ledger.duplicated(['origin','delay','asset','horizon']).any()
    assert all(ledger.origin.map(idx)-ledger.info_date.map(idx)==ledger.delay)
    assert all(ledger.loc[valid,'label_end'].map(idx)-ledger.loc[valid,'origin'].map(idx)==ledger.loc[valid,'horizon'])
    assert all(ledger.loc[valid,'trade_start'].map(idx)-ledger.loc[valid,'origin'].map(idx)==1)
    assert ledger.loc[~valid,'realized_excess'].isna().all()
    pred=ledger[valid]
    i=pred.origin.map(idx).to_numpy()
    j=pred.asset.map(dict(zip(rr.NAMES,range(7),strict=True))).to_numpy()
    h=pred.horizon.to_numpy()
    exact=bars['close'][i+h,j]/bars['open'][i+1,j]-m.bill_close[i+h]/m.bill_open[i+1]
    np.testing.assert_allclose(exact,pred.realized_excess,rtol=0.,atol=7e-15)
    e=pred.query('horizon == 63 and delay == 0 and asset != "Equity50"')
    assert e.origin.nunique()==v['primary_63_dates']
    periods=e[e.nonoverlap].origin.drop_duplicates().map(idx).to_numpy()
    assert len(periods)==v['independent_intervals'] and min(np.diff(periods))>=63
    mse={k:np.mean((e[k]-e.realized_excess)**2) for k in ('E1','I3','I5')}
    np.testing.assert_allclose([1.-mse['I5']/mse[k] for k in ('E1','I3')],
          [v['I5_MSE_gain_vs_E1'],v['I5_MSE_gain_vs_I3']],atol=1e-12,rtol=0.)
    rho=[]
    for day,z in e.groupby('origin'):
        a=z[['I3','I5','realized_excess']].rank().corr()
        rho.append(a.realized_excess[['I3','I5']].to_numpy())
    one,two=np.mean(rho,axis=0)
    np.testing.assert_allclose([two,two-one],[v['I5_mean_rank_IC'],v['I5_rank_IC_edge_vs_I3']],atol=1e-12,rtol=0.)
    folds=read('annual_training_folds')
    assert (folds.latest_maturity<folds.first_validation_origin).all()
    assert (pd.to_datetime(folds.last_training_origin)>=pd.to_datetime(folds.training_start)+pd.DateOffset(years=5)).all()
    z=read('marginal_risk_contribution').groupby(['anchor','origin']).agg(
         weight=('weight','sum'),v0=('variance_contribution','sum'),w0=('volatility_contribution','sum'),
         s=('risk_share','sum'),sigma=('portfolio_ann_vol','first'))
    np.testing.assert_allclose(z[['weight','s']],1.,rtol=0.,atol=1e-12)
    np.testing.assert_allclose(z.v0,z.sigma**2,rtol=0.,atol=1e-13)
    np.testing.assert_allclose(z.w0,z.sigma,rtol=0.,atol=1e-13)
    audited=pd.read_csv(rr.AWX/'hierarchical_allocation_audit.csv')
    actual=read('marginal_risk_contribution').query('asset=="SPY"')
    for k,a in rr.ANCHORS.items():
        x=actual[actual.anchor.eq(k)]
        y=audited[audited.route.eq(a)]
        assert x.origin.to_list()==y.date.to_list()
        np.testing.assert_allclose(x.equity_risk_share,y.target_equity_risk_share,rtol=0.,atol=2e-12)
    stable=read('local_transfer_diagnostics')
    assert not (set(stable.sender)|set(stable.recipient))&{'SPY','QQQ'}
    np.testing.assert_allclose(stable.amount,.01,rtol=0.,atol=1e-14)
    assert not stable.loc[~stable.feasible,'expected_sharpe_change'].notna().any()
    protocol=json.loads((rr.OUT/'protocol.json').read_text('utf8'))
    cols=[FEATURES.index(k) for k in protocol['models']['I5']]
    features0=features(m,bars,0)
    ref=[]
    targets=np.array(m.month_ends)
    observed=np.isfinite(features0).all(axis=(1,2))
    for chosen in ['2016-01-29','2020-04-30','2026-08-31']:
        actual=e[e.origin.eq(chosen)].set_index('asset')
        cut=idx[folds[(folds.delay==0)&(folds.horizon==63)&(folds.year==int(chosen[:4]))].first_validation_origin.iloc[0]]
        sample=targets[observed&(targets+63<cut)]
        now=np.flatnonzero(targets==idx[chosen])[0]
        for k,name in enumerate(rr.NAMES[:6]):
            x=features0[observed&(targets+63<cut),k][:,cols]
            response=bars['close'][sample+63,k]/bars['open'][sample+1,k]-m.bill_close[sample+63]/m.bill_open[sample+1]
            center=x.mean(axis=0)
            std=x.std(axis=0,ddof=1)
            std[std<=1e-13]=1.
            q=(x-center)/std
            penalty=np.vstack([q,np.eye(len(cols))])
            beta=np.linalg.lstsq(penalty,np.r_[response-response.mean(),np.zeros(len(cols))],rcond=None)[0]
            estimate=response.mean()+((features0[now,k,cols]-center)/std)@beta
            np.testing.assert_allclose(estimate,actual.loc[name,'I5'],rtol=0.,atol=5e-13)
            ref.append(abs(estimate-actual.loc[name,'I5']))
    verification=dict(status='PASS',prediction_rows=len(ledger),mature_labels=len(pred),verified_ridge_predictions=len(ref),
        max_ridge_solver_residual=max(ref),snapshot_dates=z.shape[0],paired_months=v['primary_63_dates'],
        nonoverlap=v['independent_intervals'],checks=['all label open and mature dates','annual purge and minimum training',
          'alternative ridge via augmented least squares','MSE and IC independently from serialized rows',
          'Euler and cash normalization','fixed AW-X anchor equity risk match','1pp feasibility isolation'])
    js(out/'independent_recheck.json',verification)
    return verification


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=rr.OUT)
    args=parser.parse_args()
    print(verify(args.out))


if __name__=='__main__':
    main()
