"""DEST-1 dose, frozen-execution and risk-matched ledger adapters (research only)."""
import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_dest0 as archive
from tools.market.all_weather_stage1r import BASELINE, csv, js, s, sha, years
from tools.market.all_weather_stage1r_recovery import risk_matched
from tools.market.all_weather_v21 import engine, metrics

ROOT=Path(__file__).resolve().parents[2]
OUT=archive.OUT/'dest-1'
DEST0='98fa872b115d2b80f2402c5a2538a03aba5bea04'
AUTH='13161dc498afecb0ea65dcc3147cf2f3c089c004'
TIME='f586971d78b0876d0180384b59f6dd19f4d52b93'
VERSION='AW-NG-DEST@1.0.0'
ROUTES=('D0','D1','D2','D3')
ROUTE_IDS=dict(D0='NO-GOLD@stage0-1.0.0',D1='ERC100-M4375@1.2.0',D2='aw-ng-dest1-ief@1.0.0',D3='aw-ng-dest1-bil@1.0.0')
ASSETS=archive.ASSETS
P=archive.P
MODES=('regular','delay_A_frozen_requested_shares','delay_B_frozen_target_resized')
BLOCKS=(63,21,126)
SEED=20261211
DRAWS=2000
EPS=1e-10


def freeze_protocol(out,dose_sha):
    path=out/'dest1_protocol.json'
    protocol=dict(research_version=VERSION,stage='DEST-1',planning_decision='AW-NG-DEST-PLANNING-ADVANCE@1.0.0',
       authorization_commit=AUTH,prior_evidence=DEST0,time0_closure=TIME,baseline=BASELINE,
       route_versions=ROUTE_IDS,history=[s.old.START,s.old.END],history_class='already seen',
       original_windows=s.old.WINDOWS,dates=4654,targets=223,assets=ASSETS,costs_bps=s.FEES,
       start_capital_usd=engine.CAPITAL,frozen_original_parameters=asdict(P),
       dose_definition='D1 original constrained amount before RV10. D2, D3 cannot raise this dose.',
       dose_sha256=dose_sha,exec_modes=MODES,
       frozen_delay_A='Freeze original regular decision book and requested target shares, then execute one open later subject to the same fill and available cash.',
       frozen_delay_B='Freeze original regular target weights, use pre-delayed-open previous regular close equity/quotes to resize shares. No further policy decisions.',
       origin='XNYS regular close data available, next XNYS regular open for original execution. Cash is BIL and accrues overnight and intraday.',
       realized_vol_matching='Shared full-period minimum feasible volatility for each fee, delay and raw/ex-ante cohort; r=BIL+k*(strategy-BIL), k within [0,1]. Constant scales also evaluated on subwindows.',
       ex_ante_matching='Use own original regular 252-session visible returns shadow; at month-end cap risk capital to min(1, 8% / forecast vol). No cap until 252 observed days. Re-simulate capital & fees; defense/reserve differences may persist.',
       funds='No short or leverage. Posthoc BIL mixing is a diagnostic, not actual account positions or trade fees.',
       bootstrap=dict(draws=DRAWS,seed=SEED,blocks=BLOCKS,method='paired common circular moving blocks; full length and same annualization; tail/MDD intervals on primary matched comparison'),
       sensitivity=dict(years='all calendar years, including partial edges; 2008-2015/2016-2020/2021-2026',
                      remove='exclude maximum signed paired matched log-return contribution year and frozen stress window; remaining realized daily return attribution, not new replay'),
       decisions=dict(growth='matched CAGR advantage >= 0.003 at 10bp',defense='matched CAGR noninferior, matched drawdown improvement >=0.01 and relative ES improvement >=0.05 at 10bp',
       cost_delay_stability='20bp and both frozen delays preserve direction of primary objective; positive directions in at least two frozen segments; leave-outs keep CAGR direction; no sign reversal in ex-ante8 where meaningful',
       recession='2008 financial crisis and 2020 acute shock. Paired loss is significant when 95% upper bound is negative with at least three 21-session blocks; shorter windows explicitly low-information.',
       exposure='Report actual weights, equal-risk equivalent weights, covariance/Euler, TLT duration proxy, realized risk residual and interaction. Do not infer a risk-independent economic alpha from an unmatched exposure shift.',
       uncertainty='Primary relevant paired 63-day interval must exclude zero for a PASS; at most PROVISIONAL if primary point gates pass but uncertainty crosses zero. D0 evaluated separately.'),
       no_production_change=True,no_dest2=True,no_parameter_search=True)
    if path.is_file():
        old=json.loads(path.read_text('utf-8'))
        assert old==json.loads(json.dumps(protocol,default=lambda v:v.item())), 'frozen protocol changed'
    else:
        js(path,protocol)


def prepare(out):
    m,base,guard,_,_=s.frozen()
    old,stage,orders,gold_signals=archive.inputs()
    existing,raw,gold,dose,_,_,_,_=archive.market_books(m,base,guard,orders,gold_signals)
    rows=[]
    for t in m.month_ends:
        w=raw[t]
        amount=min(.05,float(w[1]),max(0.,.30-float(w[3])))
        np.testing.assert_allclose(amount,dose[t],rtol=0.,atol=2e-12)
        rows.append(dict(signal_date=m.dates[t],t=t,original_pre_transfer_TLT=w[1],original_GLD_headroom=max(.30-w[3],0.),
            original_TLT_to_GLD=amount,same_TLT_dose_for_D2_and_D3=amount,
            reached_5pp=bool(abs(amount-.05)<=EPS),zero=bool(abs(amount)<=EPS)))
    schedule=pd.DataFrame(rows)
    assert len(schedule)==223 and int(schedule.reached_5pp.sum())==188 and int(schedule.zero.sum())==11
    assert int((~schedule.reached_5pp).sum())==35
    np.testing.assert_allclose(schedule.original_TLT_to_GLD.mean(),.04507523024670231,atol=1e-11,rtol=0.)
    path=out/'common_transfer_schedule.csv'
    new=schedule.to_csv(index=False).encode()
    if path.exists():
        assert path.read_bytes()==new,'common actual dose changed after freeze'
    else:
        path.write_bytes(new)
    freeze_protocol(out,sha(path))
    return m,base,guard,existing,raw,dose,old,stage,orders


def build_routes(m,base,guard,existing,raw,dose):
    books={k:existing[k] for k in ('D0','D1')}
    failed={}
    node={'D0':raw,'D1':{t:s.leg.stress.transfer(raw[t],'TLT',{'GLD':1.},.05) for t in m.month_ends}}
    obs=s.rv.observations(m,126)
    for k,a in [('D2','IEF'),('D3','BIL')]:
        initial={}
        invalid=[]
        for t in m.month_ends:
            w=raw[t]
            q=s.leg.stress.transfer(w,'TLT',{a:1.},dose[t])
            d=s.old.cash_weight(q)-s.old.cash_weight(w)
            goal=np.zeros(6)
            goal[1]=-dose[t]
            goal[ASSETS.index(a)]=dose[t]
            if not np.allclose(d,goal,atol=1e-11,rtol=0.) or np.any(q<-EPS) or q.sum()>1.+EPS:
                invalid.append(dict(date=m.dates[t],required=float(dose[t]),possible=float(-d[1])))
            initial[t]=q
        if invalid:
            failed[k]=invalid
            continue
        node[k]=initial
        targets=s.rv.new_book(initial,obs,'relative_high_vol',P.rv_budget,guard)
        books[k]=s.leg.build_protected(m,k,targets,{'MA':guard},archive.GUARD)
        for t in m.month_ends:
            np.testing.assert_allclose(targets[t].sum(),initial[t].sum(),atol=1e-12,rtol=0.)
            engine.verify_target(targets[t],0.)
            assert np.all(np.bincount(s.leg.GROUP,weights=targets[t])<=s.leg.CAPS+EPS)
    return books,node,failed


def timeline(m,regular,orders):
    t_by_date=dict(zip(m.dates,range(len(m.dates)),strict=True))
    close_equity=dict(zip(regular.date,regular.nav,strict=True))
    packets={}
    for row in orders:
        t=t_by_date[row['signal_date']]
        d=t_by_date[row['execution_date']]
        assert d==t+1 and t not in packets
        w=np.array([row['target_'+a] for a in ASSETS[:-1]],dtype=float)
        n=close_equity.get(row['signal_date'],engine.CAPITAL)
        packets[t]=(w,n*w/m.closes[t])
    return packets


def delayed(m,packets,case,bps,mode):
    rate=bps/10000.
    cash=previous=engine.CAPITAL
    shares=np.zeros(5)
    rows,orders=[],[]
    if mode not in MODES[1:]:
        raise ValueError(mode)
    for t in range(m.start,len(m.dates)):
        o,c=m.opens[t],m.closes[t]
        interest=cash*(m.bill_open[t]/m.bill_close[t-1]-1.)
        cash+=interest
        pnl=shares*(o-m.closes[t-1])
        cost=notional=0.
        signal=''
        if t-2 in packets:
            target,precalc=packets[t-2]
            signal=m.dates[t-2]
            wanted=precalc if mode==MODES[1] else previous*target/m.closes[t-1]
            filled,cash,notional,cost=engine.fill(shares,cash,wanted,o,rate,rate,False)
            engine.verify_target(target,0.)
            orders.append(dict(case=case,bps=bps,signal_date=signal,execution_date=m.dates[t],
                transaction=bool(notional>1e-8),cost=cost,notional=notional,
                **dict(zip(['target_'+k for k in ASSETS],s.old.cash_weight(target),strict=True)),
                **dict(zip(['shares_delta_'+k for k in ASSETS[:-1]],filled-shares,strict=True))))
            shares=filled
        inner=cash*(m.bill_close[t]/m.bill_open[t]-1.)
        cash+=inner
        interest+=inner
        pnl+=shares*(c-o)
        cur=float(cash+shares@c)
        assert cur>0 and cash>=0 and shares.min()>=0 and abs(cur-previous-(pnl.sum()+interest-cost))<1e-7
        w=np.r_[shares*c,cash]/cur
        rows.append(dict(date=m.dates[t],t=t,nav=cur,cash=cash,turnover=notional/previous,cost=cost,reserve_pnl=interest,
                signal_date=signal,**dict(zip(['w_'+a for a in ASSETS],w,strict=True)),
                **dict(zip(['pnl_'+a for a in ASSETS[:-1]],pnl,strict=True))))
        previous=cur
    assert len(orders)==len([a for a in packets if m.start<=a+2<len(m.dates)])
    assert len({o['execution_date'] for o in orders})==len(orders)
    return pd.DataFrame(rows),orders


def assert_prefix(m,books,node,guard,runs):
    rows=[]
    for cutoff in ('2009-03-12','2018-02-06','2022-06-14','2025-04-09'):
        end=m.dates.index(cutoff)+1
        fields=('dates','opens','closes','log_index','returns','bill_open','bill_close','cash_returns','elapsed')
        part=replace(m,**{k:getattr(m,k)[:end] for k in fields},month_ends=[t for t in m.month_ends if t<end])
        old=s.tuning.build(part,{'D0':replace(P,gold_shift=0.),'D1':P})
        g=old['D1'][1]
        np.testing.assert_array_equal(g,guard[:end])
        raw={}
        dose={}
        for t in part.month_ends:
            cov=archive.pipe_a.estimate(part.returns,t)
            core=archive.RP.cap_weights(archive.RP.risk_parity(cov))
            sign=np.sign(part.log_index[t-21]-part.log_index[t-210])
            raw[t]=archive.RP.cap_weights(core*(1.+P.momentum*sign))
            gold=s.leg.stress.transfer(raw[t],'TLT',{'GLD':1.},.05)
            dose[t]=float(raw[t][1]-gold[1])
        prior={k:v[0] for k,v in old.items()}
        q,nd,failed=build_routes(part,prior['D1'],g,prior,raw,dose)
        for k,book in books.items():
            assert k not in failed
            for t in part.month_ends:
                np.testing.assert_allclose(q[k].targets[t],book.targets[t],atol=1e-12,rtol=0.)
                np.testing.assert_allclose(nd[k][t],node[k][t],atol=1e-12,rtol=0.)
            f,o=s.replay(part,q[k],10,audit=True)
            for mode in MODES:
                got=f if mode=='regular' else delayed(part,timeline(part,f,o),k,10,mode)[0]
                ref=runs[k,10,'Raw',mode][0].nav.iloc[:len(got)]
                err=float(np.max(abs(got.nav-ref)))
                np.testing.assert_allclose(got.nav,ref,atol=2e-7,rtol=0.)
                rows.append(dict(route=k,mode=mode,cutoff=cutoff,prefix_sessions=len(got),max_error_in_usd=err,passed=True))
    return rows


def check_ledger(m,f,o,cost,case,mode):
    pos={d:i for i,d in enumerate(m.dates)}
    np.testing.assert_allclose(f[['w_'+x for x in ASSETS]].sum(axis=1),1.,atol=1e-12,rtol=0.)
    assert f[['w_'+x for x in ASSETS]].min().min()>=-EPS and f.cash.min()>=0.
    prev=np.r_[engine.CAPITAL,f.nav.to_numpy()[:-1]]
    equity_delta=f.nav.to_numpy()-prev
    pnl=f[['pnl_'+a for a in ASSETS[:-1]]].sum(axis=1)+f.reserve_pnl-f.cost
    np.testing.assert_allclose(equity_delta,pnl,atol=1e-7,rtol=0.)
    max_fee=0.
    by=f.set_index('date')
    lag=1 if mode=='regular' else 2
    for row in o:
        t=pos[row['execution_date']]
        assert t-pos[row['signal_date']]==lag
        filled=np.array([row['shares_delta_'+a] for a in ASSETS[:-1]])*m.opens[t]
        gross=float(np.abs(filled).sum()+abs(filled.sum()))
        max_fee=max(max_fee,abs(gross*cost/10000.-row['cost']))
        np.testing.assert_allclose(row['notional'],gross,atol=1e-8,rtol=1e-12)
        assert abs(by.loc[row['execution_date'],'cost']-row['cost'])<1e-10
    assert max_fee<5e-9,(case,cost,mode,max_fee)
    assert len({v['signal_date'] for v in o})==len(o)
    return dict(route=case,mode=mode,bps=cost,max_funds_residual_usd=float(abs(equity_delta-pnl).max()),
                max_fee_residual_usd=max_fee,minimum_BIL_dollars=float(f.cash.min()))


def all_paths(m,books,anchors):
    runs={}
    checks=[]
    forecast=[]
    for k,sp in books.items():
        for bps in s.FEES:
            f,o=anchors[k,bps] if k in ('D0','D1') else s.replay(m,sp,bps,audit=True)
            volatility=s.series_from_frame(f,m)*np.sqrt(252.)
            for t in m.month_ends:
                v=volatility[t]
                forecast.append(dict(route=k,bps=bps,signal_date=m.dates[t],lagged_visible_observations=min(252.,t-m.start+1),
                     shadow_volatility_at_close=v if np.isfinite(v) else np.nan,
                     exante_exposure_scalar=min(1.,.08/v) if np.isfinite(v) and v>0 else 1.,
                     completed_full_warmup=bool(np.isfinite(v) and v>0)))
            g,orders=risk_matched(m,sp,f,bps,'regular')
            for tier,a,b in [('Raw',f,o),('ExAnte8',g,orders)]:
                runs[k,bps,tier,'regular']=(a,b)
                packet=timeline(m,a,b)
                for mode in MODES[1:]:
                    x,y=delayed(m,packet,k,bps,mode)
                    runs[k,bps,tier,mode]=(x,y)
                for mode in MODES:
                    u,v=runs[k,bps,tier,mode]
                    row=check_ledger(m,u,v,bps,k,mode)
                    row.update(tier=tier,executed_orders=len(v),unexecuted_orders_at_right_edge=len(b)-len(v))
                    checks.append(row)
    return runs,checks,forecast


def decision_weights(m,books,node,guard):
    dates=np.arange(m.start,len(m.dates))
    ticks=np.array(m.month_ends)
    anchor=ticks[np.searchsorted(ticks,dates,side='left')-1]
    result={}
    for k,sp in books.items():
        levels=[]
        for t,obs in zip(anchor,dates,strict=True):
            u=sp.targets[t].copy()
            if guard[obs-1,4]:
                u[4]*=1.-P.dbc_cut
            levels.append([s.old.cash_weight(v) for v in (node['D0'][t],node[k][t],sp.targets[t],u)])
        result[k]=np.array(levels)
    return result


def audit_orders(out,m,books,node,dose,guard,runs,checks,forecast):
    rows=[]
    node_rows=[]
    for k,book in books.items():
        for t in m.month_ends:
            original=s.old.cash_weight(node['D0'][t])
            after=s.old.cash_weight(node[k][t])
            rv=s.old.cash_weight(book.targets[t])
            protection=book.targets[t].copy()
            if guard[t,4]:
                protection[4]*=1.-P.dbc_cut
            final=s.old.cash_weight(protection)
            node_rows.append(dict(route=k,signal_date=m.dates[t],
                planned_open=m.dates[t+1] if t+1<len(m.dates) else None,common_D1_node_amount=dose[t],
                **{f'{name}_{a}':values[j] for name,values in
                    [('before',original),('after',after),('RV10',rv),('post_DBC',final)] for j,a in enumerate(ASSETS)}))
    pos={d:i for i,d in enumerate(m.dates)}
    official=set(m.month_ends)
    for (k,bps,tier,mode),(f,o) in runs.items():
        by=f.set_index('date')
        for item in o:
            td=item['signal_date']
            exe=item['execution_date']
            t=pos[td]
            day=pos[exe]
            x=by.loc[exe]
            after_close_w=np.array([x['w_'+a] for a in ASSETS])
            open_hold=after_close_w[:-1]*x.nav/m.closes[day]*m.opens[day]
            cash_open=x.cash*m.bill_open[day]/m.bill_close[day]
            opened=np.r_[open_hold,cash_open]/(open_hold.sum()+cash_open)
            assert abs(opened.sum()-1.)<EPS
            rows.append(dict(**{a:v for a,v in item.items() if a!='delay'},route=k,tier=tier,mode=mode,
                  monthly_order=t in official,
                  common_D1_node_amount=dose[t] if t in official else np.nan,
                  actual_route_node_TLT_decrement=node['D0'][t][1]-node[k][t][1] if t in official else np.nan,
                  before_RV10_TLT=node[k][t][1] if t in official else np.nan,
                  after_RV10_TLT=books[k].targets[t][1] if t in official else np.nan,
                  **({f'node_local_delta_{a}':s.old.cash_weight(node[k][t])[j]-s.old.cash_weight(node['D0'][t])[j]
                      for j,a in enumerate(ASSETS)} if t in official else {}),
                  **({f'RV10_delta_{a}':s.old.cash_weight(books[k].targets[t])[j]-s.old.cash_weight(node[k][t])[j]
                      for j,a in enumerate(ASSETS)} if t in official else {}),
                  **{f'executed_open_weight_{a}':opened[j] for j,a in enumerate(ASSETS)},
                  **{f'drift_to_close_{a}':after_close_w[j]-opened[j] for j,a in enumerate(ASSETS)}))
    csv(out/'transfer_execution_audit.csv',rows)
    csv(out/'node_quantities_audit.csv',node_rows)
    csv(out/'ledger_checks.csv',checks)
    csv(out/'ante8_risk_schedule.csv',forecast)
    registered=[p[0][['date','nav','turnover','cost','cash','signal_date']+['w_'+a for a in ASSETS]].assign(
                    route=k,bps=b,tier=t,mode=m) for (k,b,t,m),p in runs.items()]
    csv(out/'daily_nav_and_holdings.csv.gz',pd.concat(registered,ignore_index=True))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=OUT)
    parser.add_argument('--anchors-only',action='store_true')
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    m,base,guard,existing,raw,dose,old,stage,orders=prepare(out)
    replay,verification=archive.replay_existing(m,{k:existing[k] for k in ('D0','D1')},old,stage,orders)
    js(out/'baseline_reproduction.json',dict(status='PASS',baseline=BASELINE,prior_evidence=DEST0,
       sessions=4654,common_targets=223,common_schedule_sha256=sha(out/'common_transfer_schedule.csv'),
       common_mean=float(np.mean(list(dose.values()))),full_dose=188,capped=35,zero=11,anchors=verification))
    print('D0/D1 matched stored NAV, original orders, targets and fees at 5/10/20 bp',flush=True)
    if args.anchors_only:
        return
    anchors={k:(f,o.to_dict('records')) for k,(f,o) in replay.items()}
    books,node,failed=build_routes(m,base,guard,existing,raw,dose)
    for t in m.month_ends:
        for k in books.keys()-{'D0'}:
            assert abs(node['D0'][t][1]-node[k][t][1]-dose[t])<=EPS
    print('Capital and common local dose verified',sorted(books),'blocked',sorted(failed),flush=True)
    runs,checks,forecast=all_paths(m,books,anchors)
    print('Cash, holdings and fees balanced for',len(runs),'paths',flush=True)
    csv(out/'prefix_checks.csv',assert_prefix(m,books,node,guard,runs))
    audit_orders(out,m,books,node,dose,guard,runs,checks,forecast)
    from tools.market import all_weather_dest1_analysis as analysis

    d,windows=analysis.slices(m)
    bank,scale,match=analysis.cohort(m,runs)
    df,lookup=analysis.tables(out,m,runs,bank,scale,match,forecast,windows)
    parts=analysis.wealth_parts(out,m,runs,decision_weights(m,books,node,guard),windows)
    analysis.regimes(out,m,df,bank)
    b,i,r=analysis.robustness(out,d,windows,bank,set(books))
    verdict=analysis.verdicts(lookup,b,i,r,failed)
    js(out/'verdicts.json',verdict)
    print('Completed attribution and bootstrap', {k:v['status'] for k,v in verdict.items()},flush=True)
    from tools.market import all_weather_dest1_report as report

    report.render(out,m,df,parts,b,i,r,verdict,runs,bank)
    from tools.market import all_weather_dest1_verify as verify

    verify.recheck(out)
    report.index(out)


if __name__=='__main__':
    main()
