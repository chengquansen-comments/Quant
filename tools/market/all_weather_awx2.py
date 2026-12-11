"""AW-X X2 diagnostic. Only the predeclared no-leverage frontier is replayed."""
import argparse
from dataclasses import replace
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_awx1 as x1
from tools.market.all_weather_stage1r import csv,js,md,sha,years
from tools.market.all_weather_v21 import engine,metrics


ROOT=Path(__file__).resolve().parents[2]
REPORT=ROOT/'reports/research/all-weather-excess-return'
OUT=REPORT/'x2-feasibility'
X1=REPORT/'x1-qqq'
PIN='cd8e2be4ddf7e458e1cfa70bc4c7f878a059c1be'
REVIEW='5114a6c6d08dda83057b94020c15190035582c5c'
X1_CLOSED='2770418aed3a5686322862466e9f7a9387136228'
BASELINE='ERC100-M4375@1.2.0'
VERSION='AW-X-X2@1.0.0'
ASSETS=x1.ASSETS
EQ=x1.EQ
PROBE=('A0','A4','A6')
EXTERNAL=('SPY','QQQ','BAL50')
COSTS=x1.COSTS
MODES=x1.MODES
STOCK_CAP=.50
DD_LIMIT=.157748
DEF_RATIOS=np.array([.20,2./15.,1./3.,1./3.])
CASH=.05
F2={f'F2-{eq}-{share}':(share/100.,mix) for share in (25,40,45,50) for eq,mix in [('SPY',0.),('MIX',.50)]}
MATCH={f'FC-{k}':k for k in PROBE}
INPUTS=('manifest.sha256.json','data_manifest.json','protocol.json','qqq_normalized_panel.csv.gz',
        'daily_ledger_10bp.csv.gz','full_comparison.csv','hierarchical_allocation_audit.csv','equity_matching.csv',
        'drawdown_attribution.csv','bootstrap_uncertainty.csv','verdicts.json')


def cash_weights(w):
    return np.r_[w,1.-w.sum()]


def balanced(equity,ratio,cash):
    w=np.r_[equity*(1.-ratio),(1.-cash-equity)*DEF_RATIOS,equity*ratio]
    assert w.min()>=0. and cash>=0. and (np.bincount(x1.GROUPS,weights=w,minlength=4)<=x1.CAPS+1e-12).all()
    return w


def preregister(out):
    path=out/'protocol.json'
    spec=dict(version=VERSION,research_chain='all-weather-excess-return',task_id='x2-feasibility',baseline=BASELINE,
       evidence_commit=PIN,planning_review=REVIEW,prior_closed_x1=X1_CLOSED,history=['2008-06-02','2026-11-30'],
       nyse_sessions=4654,months=223,costs_bps=COSTS,modes=MODES,stock_cap=STOCK_CAP,asset_group_caps=x1.CAPS.tolist(),
       drawdown_limit=DD_LIMIT,wealth_bridge='actual ledgers, exact reference-to-strategy return differences and multiplicative link with additive CAGR conversion. Hindsight average core weights only a reporting reference.',
       F1='All frozen original X1 strategies, strong match controls and external hold benchmarks. External references do not qualify under the target stock cap.',
       F2={k:dict(stock=v,QQQ_fraction_of_stock=q,cash=CASH,defensive_mix_TLT_IEF_GLD_DBC=DEF_RATIOS.tolist(),DBC_guard='original')
           for k,(v,q) in F2.items()},fixed_cash_controls=MATCH,
       F2_cap_policy='Frozen stock target at most 50%; regular monthly next-open and original DBC state only. Also flag postmark actual stock over 50%; strict feasibility counts only paths with no close mark over 50%. No daily stock guard is added.',
       F2_cash='Cash matched fixed-weight controls use the frozen A0/A4/A6 actual daily means; cash-only bisection to match realized lifetime mean BIL at 10bp, other holdings in fixed ratios, monthly trade calendar, intentionally no DBC timing. Retrospective exposure controls, not policy candidates.',
       F3={
        'O-DEF':'Base 40% 50/50 stocks; replace individually negative future month defensive sleeves with BIL if their mark is below BIL, using actual next-open execution and fee. Existing DBC rule unchanged.',
        'O-EQ':'Future month open-to-open: choose between frozen 25% and 50% balanced targets, same 50/50 equity split. Score with price realized that month; apply original DBC rule and actual costs.',
        'O-JOINT':'If future month SPY and combined Treasury or Treasury and GLD or GLD and DBC all fall, use frozen 25% equity balance and move next-month-losing defense components to BIL. Otherwise use 40% balance, fixed 50/50 and original DBC rule.',
        'O-PATH-ENVELOPE':'Fee-free perfect daily close-to-close selection within aggregate capital caps. Equity package fixed 50/50, bond package fixed TLT/IEF 60/40. Sort five packages including BIL and greedily fill. Allows all-cash. Upper envelope only for the defined relaxed close-return model; no fills and not global achievable upper bound.'},
       exposure_local='1pp transfer from BIL or from proportional nonrecipient legs by prior-close weights, constrained by capital and availability; observed-return and covariance diagnostic, no trading.',
       events='Event if at least three of SPY/Treasury/GLD/DBC group 20-session cumulative returns are negative on three consecutive closes. Adjacent qualifying runs merge across gaps at most 10 sessions. 21 sessions before onset and 21 after last event, clipped at nearest event boundary. BIL not a stress leg. Treasury daily package fixed 60/40.',
       lags='Covariance at prior close, 210 day shrink versus 21 day sample forecast. Future realized 21-session vol for diagnostic only, never policy. Use non-overlapping forecast error as a check.',
       hierarchy='Preserve actual A0, A4, A6 and X1 stock group construction. No new R3 guard or recovery path.',
       inference=dict(seed=20261211,draws=2000,blocks=[21,63,126],method='paired circular moving blocks within full window; historical multiplicity, signal/body diagnostics noncausal'),
       no_production_change=True,next_task=None,main_candidate=None,automated_handoff=False)
    spec=json.loads(json.dumps(spec))
    if path.exists():
        assert json.loads(path.read_text('utf8'))==spec,'X2 frozen protocol changed'
    else:
        js(path,spec)
    return spec


def load_frozen():
    man=json.loads((X1/'manifest.sha256.json').read_text('utf8'))
    for n in INPUTS[1:]:
        assert sha(X1/n)==man['files'][n],n
    for path,h in man['sources'].items():
        assert sha(ROOT/path)==h,path
    old,base,g,_,_=x1.s.frozen()
    q=pd.read_csv(X1/'qqq_normalized_panel.csv.gz',float_precision='round_trip')
    assert q.date.tolist()==old.dates
    close=np.c_[old.closes,q.close_index]
    m=replace(old,symbols=ASSETS[:-1],opens=np.c_[old.opens,q.open_index],closes=close,log_index=np.log(close),
        returns=np.r_[np.zeros((1,6)),close[1:]/close[:-1]-1.])
    return m,base,g[:,4]


def reproduce(out,m,base,guard):
    books,det,_=x1.construct(m,base.targets,guard)
    stage=pd.read_csv(X1/'hierarchical_allocation_audit.csv')
    assert det[['route','date']].equals(stage[['route','date']])
    np.testing.assert_allclose(det.select_dtypes('number'),stage.select_dtypes('number'),atol=3e-12,rtol=0.)
    arch=pd.read_csv(X1/'daily_ledger_10bp.csv.gz')
    comparison=pd.read_csv(X1/'full_comparison.csv')
    frozen=comparison.query('tier=="Raw" and scope=="original" and window=="全期"').set_index(['route','bps','mode'])
    confirmed={}
    rows=[]
    for k,book in books.items():
        for b in COSTS:
            frame,orders,packets,funds=x1.replay(m,k,book,guard,b)
            for mode in MODES:
                f,o,e=(frame,orders,funds) if mode=='regular' else (
                    lambda z:(z[0],z[1],z[3]))(x1.replay(m,k,book,guard,b,mode=mode,packets=packets))
                current=metrics.risk_metrics(metrics.returns(f),m.cash_returns[m.start:],years(f.date))
                ref=frozen.loc[(k,b,mode)]
                cols=('cagr','max_drawdown','volatility','sharpe','sortino','calmar','daily_es95')
                np.testing.assert_allclose([current[n] for n in cols],ref[list(cols)].astype(float),atol=2e-10,rtol=0.)
                np.testing.assert_allclose(f.cost.sum(),ref['fees'],atol=1e-7,rtol=0.)
                daily=arch[arch.route.eq(k)&arch.bps.eq(b)&arch.tier.eq('Raw')&arch['mode'].eq(mode)]
                nav_error=None
                if not daily.empty:
                    assert daily.date.tolist()==f.date.tolist()
                    numeric=['nav','cost','cash']+['w_'+a for a in ASSETS]
                    np.testing.assert_allclose(f[numeric],daily[numeric],atol=5e-8,rtol=0.)
                    nav_error=float(np.max(abs(f.nav.to_numpy()-daily.nav.to_numpy())))
                rows.append(dict(route=k,bps=b,mode=mode,nav_checked=not daily.empty,daily_nav_max_error=nav_error,
                    fees=float(f.cost.sum()),max_capital_error_usd=e))
                confirmed[k,b,mode]=(f,o)
    js(out/'baseline_reproduction.json',dict(status='PASS',source_commit=PIN,baseline=BASELINE,
             dates=len(m.dates)-m.start,months=len(m.month_ends),variant_cost_mode_checks=len(rows),
             daily_path_checks=sum(x['nav_checked'] for x in rows),checks=rows))
    print('M0 reproduced',len(rows),'frozen X1 ledgers',flush=True)
    return confirmed,det


def match_cash(m,guard,frame,k):
    actual=frame[['w_'+a for a in ASSETS]].mean().to_numpy()
    target=actual[-1]
    composition=actual[:-1]/(1.-target)
    bound=1.-np.min(x1.CAPS/np.bincount(x1.GROUPS,weights=composition,minlength=4))
    lo=max(0.,bound)
    hi=min(.50,max(target+.15,.12))
    def simulate(s):
        lookup={t:composition*(1.-s) for t in m.month_ends}
        return x1.replay(m,k,lookup,guard,10)[0].w_BIL.mean()-target
    a,d=simulate(lo),simulate(hi)
    if a*d<0.:
        for _ in range(21):
            mid=(lo+hi)*.5
            if simulate(mid)*a>0.:
                lo=mid
            else:
                hi=mid
        target_cash=(lo+hi)*.5
    else:
        target_cash=lo if abs(a)<=abs(d) else hi
    positions={t:composition*(1.-target_cash) for t in m.month_ends}
    return positions,dict(route=k,reference=MATCH[k],target_BIL=target_cash,reference_actual_BIL=target,
                          fit_economic_return=False)


def replay_book(m,k,book,flags,b,output):
    a,orders,packets,_=x1.replay(m,k,book,flags,b)
    output[k,b,'regular']=(a,orders)
    for mode in MODES[1:]:
        f,o,_,_=x1.replay(m,k,book,flags,b,mode,packets=packets)
        output[k,b,mode]=(f,o)


def frontiers(out,m,guard,replayed):
    tested={}
    fc=[]
    predeclared={k:{t:balanced(w,q,CASH) for t in m.month_ends} for k,(w,q) in F2.items()}
    zero=np.zeros(len(guard),dtype=bool)
    for k,anchor in MATCH.items():
        predeclared[k],row=match_cash(m,zero,replayed[anchor,10,'regular'][0],k)
        fc.append(row)
    for k,book in predeclared.items():
        for fee in COSTS:
            replay_book(m,k,book,zero if k in MATCH else guard,fee,tested)
    for row in fc:
        row['matched_actual_BIL']=tested[row['route'],10,'regular'][0].w_BIL.mean()
        row['residual']=(row['matched_actual_BIL']-row['reference_actual_BIL'])
    csv(out/'cash_matched_controls.csv',fc)
    # Genuine historical month-end orders priced under the frozen clock, but selected with future returns.
    oracle={k:{} for k in ('O-DEF','O-EQ','O-JOINT')}
    states=[]
    base=balanced(.40,.50,CASH)
    low=balanced(.25,.50,CASH)
    high=balanced(.50,.50,CASH)
    oo=np.c_[m.opens,m.bill_open]
    last=np.r_[m.closes[-1],m.bill_close[-1]]
    for i,t in enumerate(m.month_ends):
        if t+1>=len(oo):
            for k in oracle:oracle[k][t]=base
            continue
        next_tick=m.month_ends[i+1]+1
        result=(oo[next_tick] if next_tick<len(oo) else last)/oo[t+1]-1.
        mark=float((high-low)@(result[:-1]-result[-1]))
        for k in oracle:
            q=base.copy()
            bond=.6*result[1]+.4*result[2]
            joint=(result[0]<0. and bond<0.) or (bond<0. and result[3]<0.) or (result[3]<0. and result[4]<0.)
            if k=='O-EQ':
                q=high if mark>0. else low
            if k=='O-JOINT' and joint:
                q=low.copy()
            if k=='O-DEF' or k=='O-JOINT' and joint:
                for j in (1,2,3,4):
                    if result[j]<result[-1]:
                        q[j]=0.
            oracle[k][t]=q
            states.append(dict(route=k,signal_date=m.dates[t],would_execute=m.dates[t+1],future_month_known=True,
                     future_joint_loss=joint,stock_target=q[EQ].sum(),reserve_target=1.-q.sum()))
    oracle_paths={}
    for k,book in oracle.items():
        for fee in COSTS:
            replay_book(m,k,book,guard,fee,oracle_paths)
    csv(out/'oracle_decisions.csv',states)
    r=np.c_[m.returns[m.start:],m.cash_returns[m.start:]]
    mark=np.c_[(r[:,0]+r[:,5])*.50,r[:,1]*.60+r[:,2]*.40,r[:,3],r[:,4],r[:,-1]]
    caps=np.r_[x1.CAPS,1.]
    capacity_left=np.ones(len(mark))
    bound=np.zeros(len(mark))
    rank=np.argsort(-mark,axis=1,kind='stable')
    for j in range(5):
        c=rank[:,j]
        add=np.minimum(caps[c],capacity_left)
        bound+=add*mark[np.arange(len(mark)),c]
        capacity_left-=add
    assert np.abs(capacity_left).max()<1e-12
    return tested,oracle_paths,bound


def source_receipt(out):
    receipts=json.loads((X1/'manifest.sha256.json').read_text('utf8'))
    js(out/'data_manifest.json',dict(X1=PIN,x1_input_manifest_sha256=sha(X1/'manifest.sha256.json'),
        x1_inputs={k:receipts['files'][k] for k in INPUTS[1:]},
        frozen_common_panel=sha(x1.s.FROZEN/'normalized_total_return_panel.csv.gz'),
        qqq_normalized=sha(X1/'qqq_normalized_panel.csv.gz'),market_downloads=False,history='既往已见样本'))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',type=Path,default=OUT)
    ap.add_argument('--freeze-only',action='store_true')
    args=ap.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    spec=preregister(out)
    if args.freeze_only:return
    m,base,guard=load_frozen()
    source_receipt(out)
    replayed,d= reproduce(out,m,base,guard)
    tested,oracle,upper=frontiers(out,m,guard,replayed)
    from tools.market import all_weather_awx2_analysis as analysis
    analysis.study(out,m,replayed,tested,oracle,upper,d,guard,spec)

if __name__=='__main__':main()
