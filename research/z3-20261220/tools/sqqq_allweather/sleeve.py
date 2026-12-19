"""Explicit cash-distribution variant of the frozen weekly research simulator.

Copied from sqqq_v12_weekly.simulate; historical source remains untouched.
New: ex-date dividend liability, daily close/high marks, optional liquidation.
Borrow collateral and short proceeds earn zero interest.
"""
import math
from tools.sqqq_research.study import full_week_endpoints
from sqqq_v12_weekly import (risk_enter, risk_early, _active_exposure,
    REFERENCE_TARGET, FEE_BPS, RESTORE_SLIPPAGE_BPS, EARLY_RISK, LATE_RISK)

def simulate(bars, target=REFERENCE_TARGET, borrow_pct=0, trend_risk=True,
             trade_bps=FEE_BPS, restore_slip_bps=RESTORE_SLIPPAGE_BPS,
             guard_schedule=None, liquidate=True):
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
    paid_fee = paid_borrow = paid_distributions = 0.0
    marks = []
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
            distribution = shares * bar.get("dividend", 0.0)
            if not math.isfinite(distribution) or distribution < 0:
                raise ValueError("INVALID_DISTRIBUTION")
            equity += shares * (prev_price-price)-carry-distribution
            paid_distributions += distribution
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
        close_nav = equity + shares * (price-close)
        low_nav = equity + shares * (price-bar.get("SQQQ_high", max(price,close)))
        marks.append({"date": date, "open_nav": equity, "close_nav": close_nav,
                      "low_nav": low_nav, "shares": shares,
                      "exposure_open": exp, "exposure_close": _active_exposure(shares,close,close_nav)})
        if min(close_nav, low_nav) <= 0:
            ruined = True
            if not liquidate:
                raise ValueError("SLEEVE_NONPOSITIVE_DAILY_EQUITY:"+date.isoformat())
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
    if liquidate and not ruined and shares>0:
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
             'orders_enabled':False, 'distribution_cost_paid': paid_distributions}
    return path, account, ledger, snapshots, exposure_path, marks

