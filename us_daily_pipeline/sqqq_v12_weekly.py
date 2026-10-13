#!/usr/bin/env python3
"""SQQQ v12-parity research: SOXS v1.9 weekly asymmetric short + Trend-Risk.

User's SOXS v1.9 rules, NOT the old SQQQ static daily rebalancing.
All share quantities are fixed after a completed NYSE weekly close, executed
only at the next session open. PRICE-ONLY and research, never broker orders.
"""
import argparse
import datetime as dt
import json
import math
from pathlib import Path

from sqqq_research import INPUT, metric_summary, read_verified, event_diagnostics

VERSION = 'SQQQ_v12_parity_v1.1'
REFERENCE_TARGET = .625  # Historical SOXS anchor only; NOT a fixed SQQQ parameter
FEE_BPS = 3.6
RESTORE_SLIPPAGE_BPS = 25.0
EARLY_RISK = (.025, .05, .075)
LATE_RISK = (0.0, .025, .05)


def full_week_endpoints(bars):
    """Only fully completed XNYS weeks; one calendar lookup, not one per bar.

    Includes shortened weeks (holidays). Excludes start/end partial weeks.
    Source audit separately ensures every NYSE session is present.
    """
    import exchange_calendars as xc
    first, last = bars[0]['date'], bars[-1]['date']
    first_monday = first - dt.timedelta(days=first.weekday())
    last_friday = last + dt.timedelta(days=4-last.weekday())
    calendar = xc.get_calendar('XNYS')
    sessions = [x.date() for x in calendar.sessions_in_range(
        first_monday.isoformat(), last_friday.isoformat())]
    by_week = {}
    for date in sessions:
        key = date.isocalendar()[:2]
        by_week.setdefault(key, []).append(date)
    dates = {b['date']:i for i,b in enumerate(bars)}
    return {dates[week[-1]] for week in by_week.values()
            if week[0] >= first and week[-1] <= last and week[-1] in dates}


def risk_enter(prices):
    """User's 2-week + 1-week SOXS v1.9 trigger, applied to SQQQ weekly close."""
    if len(prices) < 9:
        return False
    r1 = prices[-1] / prices[-2] - 1
    r2 = prices[-1] / prices[-3] - 1
    return r2 >= .25 or (r1 >= .15 and r2 >= .15)


def risk_early(prices):
    """Rise versus current + prior 7 full week closes; <=30% = early stage."""
    if len(prices) < 8:
        raise ValueError('RISK_PHASE_NEEDS_EIGHT_COMPLETE_WEEKS')
    return prices[-1] / min(prices[-8:]) - 1 <= .30 + 1e-12


def _active_exposure(shares, price, equity):
    return shares * price / equity if equity > 0 else math.inf


def simulate(bars, target=REFERENCE_TARGET, borrow_pct=0, trend_risk=True,
             trade_bps=FEE_BPS, restore_slip_bps=RESTORE_SLIPPAGE_BPS,
             guard_schedule=None):
    """Cash-flow accounting with short shares; weekly signal -> next session open.

    Every buyback's share count derives exclusively from signal-day close.
    No forced 100%/62.5% cap. Above-target exposure is left untouched except
    user-defined Trend-Risk reductions or pending restoration.
    """
    if len(bars)<50 or not (0 <= target <= 1) or min(borrow_pct, trade_bps, restore_slip_bps) < 0:
        raise ValueError('INVALID_RESEARCH_INPUT')
    dates = [b['date'] for b in bars]
    if dates != sorted(set(dates)):
        raise ValueError('BAD_SOURCE_DATE_SEQUENCE')
    week_ends = full_week_endpoints(bars)
    equity = 1.0
    shares = 0.0
    paid_fee = paid_borrow = 0.0
    prev_price = prev_day = None
    pending = []
    ledger = []
    path = []
    exposure_path = []
    snapshots = []
    weekly_closes = []
    in_risk = False
    risk_count = 0
    risk_phase = None
    risk_high = None
    risk_entry_shares = 0.0
    restore_wait = None
    risk_entries = risk_exits = restorations = 0
    refills = 0
    max_exposure = 0.0
    no_risk_rising_no_covers = 0
    guard_reductions = guard_refills = 0
    ruined = False
    for i, bar in enumerate(bars):
        price = bar['SQQQ']
        close = bar['SQQQ_close']
        date = bar['date']
        if not (math.isfinite(price) and math.isfinite(close) and price > 0 and close > 0):
            raise ValueError('NONPOSITIVE_PRICE')
        if prev_price is not None:
            days = (date-prev_day).days
            carry = shares * prev_price * borrow_pct/100 * days/365.25
            equity += shares * (prev_price-price)-carry
            paid_borrow += carry
        if equity <= 0:
            ruined=True
            path.extend((b['date'], 0.0) for b in bars[i:])
            exposure_path.extend((b['date'], None) for b in bars[i:])
            break
        if i == 0 and target > 0:
            pending.append({'signal_date': None, 'type': 'INITIAL_SHORT',
                            'shares_delta': target / price, 'slip_bps': 0.0})
        # Execute last week's confirmed orders with quantities frozen at close.
        if pending:
            for instruction in pending:
                delta = instruction['shares_delta']
                if delta < 0:
                    delta = -min(shares, abs(delta))
                if abs(delta) <= 1e-14:
                    continue
                notional = abs(delta) * price
                effective_bps = trade_bps + instruction['slip_bps']
                fee = notional * effective_bps / 10000
                equity -= fee
                paid_fee += fee
                shares += delta
                typ = instruction['type']
                if typ == 'REFILL': refills += 1
                if typ == 'GUARD_REDUCE': guard_reductions += 1
                if typ == 'GUARD_REFILL': guard_refills += 1
                if typ == 'RESTORE': restorations += 1
                ledger.append({'signal_week_close': instruction['signal_date'],
                               'execution_open': date.isoformat(), 'action': typ,
                               'shares_delta': round(delta, 10), 'execution_open_price': price,
                               'fee': round(fee, 10), 'exposure_after': round(_active_exposure(shares, price, equity), 8)})
            pending=[]
        if equity <= 0:
            ruined=True
            path.extend((b['date'], 0.0) for b in bars[i:])
            exposure_path.extend((b['date'], None) for b in bars[i:])
            break
        exp=_active_exposure(shares,price,equity)
        max_exposure = max(max_exposure,exp)
        path.append((date,equity))
        exposure_path.append((date,exp))
        if i not in week_ends:
            prev_price, prev_day = price, date
            continue
        # Signals are computed after the CLOSE of a *complete* week; OPEN fill later.
        close_equity = equity + shares * (price-close)
        if close_equity <= 0:
            ruined=True
            path[-1] = (date, 0.0)
            path.extend((b['date'], 0.0) for b in bars[i+1:])
            exposure_path[-1] = (date, None)
            exposure_path.extend((b['date'], None) for b in bars[i+1:])
            break
        weekly_closes.append(close)
        px1 = weekly_closes[-2] if len(weekly_closes)>1 else None
        rising = px1 is not None and close > px1
        falling = px1 is not None and close < px1
        entry = risk_enter(weekly_closes) if trend_risk else False
        actions = []
        state_before = in_risk
        if in_risk and falling:
            in_risk = False
            risk_exits += 1
            qualified = close <= risk_high * .85
            restore_wait = {'entry_shares': risk_entry_shares, 'observation_weeks': 0,
                            'exit_signal': date.isoformat()} if qualified else None
            risk_count=0
        elif not in_risk and entry:
            in_risk = True
            risk_entries += 1
            risk_count=1
            risk_phase='EARLY' if risk_early(weekly_closes) else 'LATE'
            risk_high=close
            risk_entry_shares=shares
            restore_wait=None
            p = (EARLY_RISK if risk_phase=='EARLY' else LATE_RISK)[0]
            if rising and p>0 and shares>0:
                actions.append({'signal_date':date.isoformat(), 'type':'RISK_REDUCE',
                                'shares_delta':-shares*p, 'slip_bps':0.0})
        elif in_risk:
            risk_high=max(risk_high, close)
            if rising:
                risk_count+=1
                p=(EARLY_RISK if risk_phase=='EARLY' else LATE_RISK)[min(risk_count-1,2)]
                if p>0 and shares>0:
                    actions.append({'signal_date':date.isoformat(), 'type':'RISK_REDUCE',
                                    'shares_delta':-shares*p, 'slip_bps':0.0})
        # No refill during risk state. Normal state: refill only BELOW target.
        if not in_risk:
            close_short_notional=shares*close
            deficiency=max(0.0, target*close_equity-close_short_notional)
            refill_shares=deficiency/close
            if refill_shares > 1e-12:
                actions.append({'signal_date':date.isoformat(), 'type':'REFILL',
                                'shares_delta':refill_shares, 'slip_bps':0.0})
            # Exit week creates wait state; a subsequent complete risk-free week
            # qualifies for restoration to original entry share count.
            if restore_wait is not None and restore_wait['exit_signal'] != date.isoformat():
                restore_wait['observation_weeks'] += 1
                if restore_wait['observation_weeks'] >= 1:
                    restored_shares=max(0.0, restore_wait['entry_shares']-(shares+refill_shares))
                    if restored_shares>1e-12:
                        actions.append({'signal_date':date.isoformat(), 'type':'RESTORE',
                                        'shares_delta':restored_shares,
                                        'slip_bps':restore_slip_bps})
                    restore_wait = None
        elif restore_wait is not None:
            raise AssertionError('PENDING_RESTORE_MUST_CLEAR_DURING_RISK')
        # Independent QQQ weekly risk cover: completed-close signal, next-open fill.
        # Above-target shares are NOT covered in an ordinary non-risk week.
        guard = None
        if guard_schedule is not None:
            guard = guard_schedule.get(date.isoformat())
            if guard is None or 'cap' not in guard:
                raise ValueError('MISSING_QQQ_GUARD_AT_COMPLETE_WEEK:' + date.isoformat())
            cap = guard['cap']
            if cap is not None:
                if not 0 <= cap <= 1:
                    raise ValueError('INVALID_QQQ_GUARD_CAP')
                # Cancel residual restoration whenever a QQQ defence takes control.
                restore_wait = None
                maximum_shares = min(target, cap) * close_equity / close
                if in_risk:
                    actions = [a for a in actions if a['type'] == 'RISK_REDUCE']
                    projected = shares + sum(a['shares_delta'] for a in actions)
                    if projected > maximum_shares + 1e-12:
                        actions.append({'signal_date':date.isoformat(),
                                        'type':'GUARD_REDUCE',
                                        'shares_delta':-(projected-maximum_shares),
                                        'slip_bps':0.0})
                else:
                    actions = []
                    if shares > maximum_shares + 1e-12:
                        actions.append({'signal_date':date.isoformat(),
                                        'type':'GUARD_REDUCE',
                                        'shares_delta':-(shares-maximum_shares),
                                        'slip_bps':0.0})
                    elif shares < maximum_shares - 1e-12:
                        actions.append({'signal_date':date.isoformat(),
                                        'type':'GUARD_REFILL',
                                        'shares_delta':maximum_shares-shares,
                                        'slip_bps':0.0})
        if rising and not state_before and not in_risk and not actions:
            no_risk_rising_no_covers += 1
        if not in_risk and guard is None and any(x['shares_delta']<0 for x in actions):
            raise AssertionError('ASYMMETRIC_REBALANCE_VIOLATION')
        snapshots.append({'week_close':date.isoformat(), 'SQQQ_close': close,
                          'QQQ_close':bar['QQQ_close'],
                          'risk':in_risk, 'risk_entered':in_risk and not state_before,
                          'risk_exited':state_before and not in_risk,
                          'phase':risk_phase if in_risk else None,
                          'weekly_return':(close/px1-1) if px1 else None,
                          'exposure_close': _active_exposure(shares,close,close_equity),
                          'guard':guard['label'] if guard is not None else 'NONE',
                          'guard_cap':guard['cap'] if guard is not None else None,
                          'pending_actions':[x['type'] for x in actions],
                          'next_open_plan_shares':[x['shares_delta'] for x in actions]})
        pending=actions
        prev_price,prev_day=price,date
    # Final verified open terminal liquidation: no trade at a future price.
    if not ruined and shares>0:
        final_price=bars[-1]['SQQQ']
        fee=shares*final_price*trade_bps/10000
        paid_fee +=fee
        equity -=fee
        path[-1]=(path[-1][0], max(0.0, equity))
        ledger.append({'signal_week_close':None,
                       'execution_open':bars[-1]['date'].isoformat(),
                       'action':'TERMINAL_LIQUIDATION_RESEARCH_ONLY',
                       'shares_delta':round(-shares,10), 'fee':round(fee,10)})
    account={'ruin':ruined or path[-1][1]<=0,
             'transaction_cost_paid':round(paid_fee,10),
             'borrow_cost_paid':round(paid_borrow,10),
             'refills':refills, 'guard_reductions':guard_reductions,
             'guard_refills':guard_refills, 'risk_entries':risk_entries, 'risk_exits':risk_exits,
             'restorations':restorations,
             'max_actual_short_exposure':round(max_exposure,8),
             'weeks_observed':len(snapshots),
             'weekly_positive_nonrisk_untouched_count':no_risk_rising_no_covers,
             'orders_enabled':False}
    return path, account, ledger, snapshots, exposure_path


def drawdown_episodes(path, n=8):
    """Non-overlapping HWM episodes; unrecovered episodes remain labelled."""
    if not path: return []
    peak_val=path[0][1]
    peak_i=trough_i=0
    active=False
    events=[]
    for i,(_,equity) in enumerate(path[1:],1):
        if equity>=peak_val and peak_val>0:
            if active:
                events.append((peak_i,trough_i,i,path[trough_i][1]/peak_val-1))
            peak_val=equity; peak_i=trough_i=i; active=False
        elif equity<peak_val:
            if not active: active=True; trough_i=i
            elif equity<path[trough_i][1]: trough_i=i
    if active: events.append((peak_i,trough_i,None,path[trough_i][1]/peak_val-1))
    events.sort(key=lambda x:x[3])
    return [{'peak':path[p][0].isoformat(),'trough':path[t][0].isoformat(),
             'recovered':path[r][0].isoformat() if r is not None else None,
             'max_drawdown':round(dd,8), 'peak_to_trough_sessions':t-p,
             'underwater_sessions':r-p if r is not None else None}
            for p,t,r,dd in events[:n]]


def study(root=INPUT):
    bars, source=read_verified(root, min_sessions=252)
    specs=[('SOXS_V19_CORE_625',.625,True),
           ('ASYMMETRIC_REFILL_ONLY_625',.625,False),
           ('SOXS_V19_CORE_600',.60,True),
           ('SOXS_V19_CORE_500',.50,True)]
    results=[]
    traces={}
    for borrow in (0,5):
        for name,target,risk in specs:
            path,audit,ledger,weeks,exposure=simulate(
                bars,target=target,borrow_pct=borrow,trend_risk=risk)
            metrics=metric_summary(path)
            record={'candidate':name,'base_refill_target':target,
                    'borrow_assumption_annual_pct':borrow,
                    'oneway_trade_cost_bps':FEE_BPS,
                    'restore_slippage_bps':RESTORE_SLIPPAGE_BPS,
                    'nonrisk_rising_week_buyback':'FORBIDDEN',
                    'rebalance_frequency':'COMPLETED_NYSE_WEEK_NEXT_OPEN',
                    **metrics,**audit,'historical_windows':event_diagnostics(path),
                    'worst_drawdown_episodes':drawdown_episodes(path)}
            results.append(record)
            if borrow==5 and name in ('SOXS_V19_CORE_625','ASYMMETRIC_REFILL_ONLY_625'):
                traces[name]={'weekly_events':weeks,'trade_ledger':ledger,
                              'actual_open_exposure':[{'date':d.isoformat(),'value':round(e,8) if e is not None else None}
                                                      for d,e in exposure]}
    return {'schema':VERSION,'status':'PASS_PRICE_ONLY_RULE_PARITY_RESEARCH',
            'source':source,
            'original_sqqq_v1_static_daily_rebalance_is_not_the_user_strategy':True,
            'frozen_source':'SOXS v1.9 historical user-specified weekly asymmetric core',
            'historical_reference_target_not_locked':REFERENCE_TARGET,
            'risk_rules':{'enter':'2week>=25% OR (1week>=15% AND 2week>=15%)',
                          'phase':'current_week_close_vs_lowest_8_complete_week_closes <= 30% EARLY',
                          'early_risk_week_reduction_pct':[2.5,5,7.5],
                          'late_risk_week_reduction_pct':[0,2.5,5],
                          'exit':'first falling weekly close',
                          'qualify_restore':'risk peak weekly close to exit weekly close >=15% fall',
                          'v19_restore':'one subsequent fully completed no-risk week; next session open',
                          'refill':'nonrisk week close actual short notional below target equity: SELL_SHORT up to target',
                          'never_symmetric_buyback':'above target does NOT cause a reduction'},
            'assumptions_from_SOXS_v19':{'trade_cost_bps':FEE_BPS,
                                         'restore_extra_slip_bps':RESTORE_SLIPPAGE_BPS},
            'backtests':results,'v19_trace_5pct_borrow':traces,
            'hypotheses_confirmed':False,'economic_performance_verified':False,
            'alpha_claim_allowed':False,'automatic_orders_enabled':False,
            'limitations':['Price-only split-adjusted SIP: missing historical SQQQ short distribution liabilities.',
                           'Synthetic constant borrow assumptions, no financing, recall, forced liquidations.',
                           'No 2010-2015 coverage (SIP starts 2016).',
                           'Retrospective parameter transfer from SOXS; NOT calibrated or proven for SQQQ.',
                           'Next-open research execution assumes shares can be borrowed; not broker fills.',
                           'Signals use same-week completed close; no same-close fills or future open quantities.']}


def main():
    args=argparse.ArgumentParser()
    args.add_argument('--input-dir', type=Path, default=INPUT)
    opts=args.parse_args()
    out=opts.input_dir/'sqqq_v12_weekly_research.json'
    try:
        results=study(opts.input_dir)
    except Exception as exc:
        out.parent.mkdir(parents=True,exist_ok=True)
        out.write_text(json.dumps({'status':'BLOCKED','version':VERSION,
                   'type':type(exc).__name__, 'reason':str(exc),
                   'automatic_orders_enabled':False},indent=2)+'\n')
        raise
    out.write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':results['status'],'last':results['source']['last'],
                      'cases':len(results['backtests']), 'orders':False},ensure_ascii=False))
    return results


if __name__=='__main__':main()
