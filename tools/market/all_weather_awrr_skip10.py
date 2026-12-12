"""AW-RR-LOOP-002. Replay the frozen S95-RB40 monthly order and optional skip rule."""
import argparse
import json

import numpy as np
import pandas as pd

from tools.market import all_weather_rr2c as core
from tools.market.all_weather_dest1_analysis import PERIODS, STRESS, slices
from tools.market.all_weather_stage1r import js, sha, years
from tools.market.all_weather_v21 import engine, metrics


BASE = 'S95-RB40'
VARIANT = 'S95-RB40-SKIP10'
RISK = core.dr.ASSETS[:-1]
ARCHIVE = core.OUT/'fixed-scale'/'paths'
OUTPUT = core.OUT.parent/'codex-loops'/'002'
COSTS = (10, 20)


def replay(m, guard, book, covariances, equity_limits, bps, filter_routine):
    """Decisions may only use the just-completed close. Commit the combined order once."""
    from tools.market.all_weather_awrr_skip_support import classify, forced_weights

    units = np.zeros(len(RISK))
    nav = cash = engine.CAPITAL
    rate = bps / 10000.
    pending = None
    opening_dbc = None
    daily, orders, decisions = [], [], []
    for t in range(m.start-1,len(m.dates)):
        if t >= m.start:
            previous = nav
            o, c = m.opens[t], m.closes[t]
            overnight = cash * (m.bill_open[t]/m.bill_close[t-1]-1.)
            cash += overnight
            pnl = units * (o-m.closes[t-1])
            fee = notional = 0.
            decision_date = reason = ''
            if pending is not None:
                signal, goal, planned, reason = pending
                assert t == signal+1
                new, cash, notional, fee = engine.fill(units,cash,planned,o,rate,rate,False)
                change = new-units
                actual_trade = change*o
                expected_fee = (np.abs(actual_trade).sum()+abs(actual_trade.sum()))*rate
                np.testing.assert_allclose(fee,expected_fee,atol=1e-8,rtol=0.)
                decision_date = m.dates[signal]
                orders.append((decision_date,m.dates[t],fee,notional,reason,*goal,*planned,*change))
                units = new
                pending = None
            intraday = cash * (m.bill_close[t]/m.bill_open[t]-1.)
            cash += intraday
            pnl += units*(c-o)
            nav = float(cash+units@c)
            reserve = overnight+intraday
            assert cash>=0. and units.min()>=0. and nav>0.
            np.testing.assert_allclose(nav-previous,pnl.sum()+reserve-fee,atol=2e-7,rtol=0.)
            held = units*c/nav
            daily.append((m.dates[t],nav,fee,notional/previous,cash,reserve,decision_date,
                          *held,cash/nav,*pnl))
        else:
            held = np.zeros(len(RISK))
        if t == len(m.dates)-1:
            break
        guard_flip = guard[t]!=guard[t-1]
        if t in book:
            first = opening_dbc is None
            opening_dbc = float(book[t][4])
            goal = book[t].copy()
            if guard[t]:
                goal[4] *= .5
            reason = 'INITIAL' if first else 'MONTHLY'
            if filter_routine and not first:
                forced = forced_weights(held,opening_dbc,guard[t],guard[t-1],month_end=True)
                test = classify(forced,goal,covariances[t],equity_limits[t],.10)
                full_held=np.r_[forced,1.-forced.sum()]
                full_goal=np.r_[goal,1.-goal.sum()]
                decisions.append(dict(signal_date=m.dates[t],execution_open=m.dates[t+1],
                    bps=bps,guard_change=bool(guard_flip),guard_active=bool(guard[t]),
                    forced_delta_DBC=forced[4]-held[4],
                    **{'held_after_DBC_'+k:v for k,v in zip(core.dr.ASSETS,full_held,strict=True)},
                    **{'full_target_'+k:v for k,v in zip(core.dr.ASSETS,full_goal,strict=True)},**test))
                if test['skip']:
                    if forced[4]==held[4]:
                        continue
                    goal = forced
                    reason = 'DBC_ONLY_AFTER_SKIP'
        elif guard_flip and opening_dbc>0.:
            goal = forced_weights(held,opening_dbc,guard[t],guard[t-1])
            reason = 'DBC'
        else:
            continue
        assert goal.min()>=-1e-12 and goal.sum()<=1.+2e-9
        planned = nav*goal/m.closes[t]
        if reason == 'DBC_ONLY_AFTER_SKIP':
            other = np.arange(len(RISK))!=4
            planned[other] = units[other]
        pending = (t,goal,planned,reason)
    cols = ['date','nav','cost','turnover','cash','reserve_pnl','signal_date',
            *['w_'+k for k in core.dr.ASSETS],*['pnl_'+k for k in RISK]]
    f = pd.DataFrame(daily,columns=cols)
    cols = ['signal_date','execution_date','fee','notional','reason',
            *[f'{kind}_{symbol}' for kind in ('target','planned_shares','shares_delta') for symbol in RISK]]
    o = pd.DataFrame(orders,columns=cols)
    assert o.execution_date.is_unique and abs(o.fee.sum()-f.cost.sum())<1e-7
    return f,o,pd.DataFrame(decisions)


def check_baseline(f,o,bps,ref,orig_orders):
    prior = ref.loc[(ref.bps==bps)&(ref['mode']=='regular')].reset_index(drop=True)
    original = orig_orders.loc[(orig_orders.bps==bps)&(orig_orders['mode']=='regular')].reset_index(drop=True)
    assert f.date.tolist()==prior.date.tolist()
    assert o.execution_date.tolist()==original.execution_date.tolist()
    assert o.signal_date.tolist()==original.signal_date.tolist()
    residuals = {}
    for key,lhs,rhs,columns,tol in (
        ('NAV_usd',f,prior,['nav'],1e-6),
        ('actual_weight',f,prior,['w_'+a for a in core.dr.ASSETS],1e-12),
        ('fee_and_notional_usd',o,original,['fee','notional'],1e-6),
        ('trade_and_planned_shares',o,original,[k for k in o if k.startswith(('planned_shares_','shares_delta_'))],1e-8),
    ):
        err=float(np.abs(lhs[columns].to_numpy()-rhs[columns].to_numpy()).max())
        assert err<tol,(key,err,tol)
        residuals[key]=err
    return dict(bps=bps,dates=len(f),matched_fills=len(o),**residuals)


def decompose(f,c):
    """Exact daily gross/fee bridge; BIL carry is part of gross holdings PnL."""
    parts = {}
    for k,frame in [('base',f),('candidate',c)]:
        previous = np.r_[engine.CAPITAL,frame.nav.to_numpy()[:-1]]
        net = frame.nav.to_numpy()/previous
        cost = frame.cost.to_numpy()/previous
        gross = net+cost
        parts[k] = (np.log(gross),np.log(net/gross),np.log(net))
    hold,fee,net = np.array(parts['candidate'])-np.array(parts['base'])
    np.testing.assert_allclose(hold+fee,net,atol=8e-16,rtol=0.)
    return pd.DataFrame(dict(date=f.date,holdings_log_edge=hold,fees_log_edge=fee,net_log_edge=net))


def main():
    from tools.market.all_weather_awrr_skip_support import load_inputs

    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('stage',choices=['baseline','candidate'])
    ap.add_argument('--out',type=type(OUTPUT),default=OUTPUT)
    args=ap.parse_args()
    out=args.out
    out.mkdir(parents=True,exist_ok=True)
    use_filter=args.stage=='candidate'
    if use_filter:
        gate=json.loads((out/'support_gate.json').read_text('utf8'))
        if gate['pass_gate'] is not True:
            raise SystemExit('Support gate failed; candidate replay is not eligible.')
    prior=json.loads((core.OUT/'manifest.sha256.json').read_text('utf8'))['files']
    for name in (BASE+'.csv.gz',BASE+'-orders.csv.gz',BASE+'-targets.csv'):
        file=ARCHIVE/name
        assert sha(file)==prior[file.relative_to(core.OUT).as_posix()]
    archived=pd.read_csv(ARCHIVE/(BASE+'.csv.gz'),float_precision='round_trip')
    fills=pd.read_csv(ARCHIVE/(BASE+'-orders.csv.gz'),float_precision='round_trip')
    m,g,book,cov,limit=load_inputs()
    dates,windows=slices(m)
    rf=m.cash_returns[m.start:]
    span=years(dates)
    checks,comparison,segmented,removed=[],[],[],[]
    for cost in COSTS:
        base,o,_=replay(m,g,book,cov,limit,cost,False)
        checks.append(check_baseline(base,o,cost,archived,fills))
        core.save(out/f'base_{cost}bp.csv.gz',base)
        core.save(out/f'base_orders_{cost}bp.csv.gz',o)
        if not use_filter:
            continue
        candidate,trades,signals=replay(m,g,book,cov,limit,cost,True)
        core.save(out/f'candidate_{cost}bp.csv.gz',candidate)
        core.save(out/f'candidate_orders_{cost}bp.csv.gz',trades)
        core.save(out/f'decisions_{cost}bp.csv',signals)
        bridge=decompose(base,candidate)
        core.save(out/f'log_attribution_{cost}bp.csv.gz',bridge)
        for key,frame in [(BASE,base),(VARIANT,candidate)]:
            r=metrics.returns(frame)
            stats=metrics.risk_metrics(r,rf,span)
            comparison.append(dict(route=key,version=key+('@1.0.0' if key==BASE else '@0.1.0'),
                bps=cost,fees_usd=frame.cost.sum(),turnover=frame.turnover.iloc[1:].sum()/span,**stats))
            for period in PERIODS:
                mask=windows[period][0]
                duration=years(dates[mask])
                local=metrics.risk_metrics(r[mask],rf[mask],duration)
                turnover=frame.loc[mask & frame.date.ne(frame.date.iloc[0]),'turnover'].sum()/duration
                segmented.append(dict(route=key,bps=cost,period=period,fees_usd=frame.cost[mask].sum(),
                                      turnover=turnover,**local))
        for group,labels in [('year',dates.str[:4].unique()),('stress',STRESS)]:
            for label in labels:
                mask=windows[label][0]
                removed.append(dict(bps=cost,group=group,label=label,log_edge=bridge.net_log_edge[mask].sum(),
                    remaining_log_edge=bridge.net_log_edge[~mask].sum()))
    js(out/'baseline_reproduction.json',checks)
    if use_filter:
        core.save(out/'comparison.csv',pd.DataFrame(comparison))
        core.save(out/'segments.csv',pd.DataFrame(segmented))
        core.save(out/'period_influence.csv',pd.DataFrame(removed))


if __name__=='__main__':
    main()
