"""Pure linear-short candidate replay, separate from historical ETF accounts."""
import datetime as dt
import math
import statistics

from .perp_funding import cashflow

MODELS = ('B0', 'B1', 'B2', 'C5')
DAY = 86_400_000


def finite(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def replay(events, model, *, fee=.00036, slippage=0., annual_funding_cost=0.):
    if model not in MODELS or any(not finite(x) or not 0 <= x < 1 for x in (fee, slippage, annual_funding_cost)):
        raise ValueError('INVALID_CANDIDATE_SPEC')
    wallet, q, entry, mark = 20000., 0., 0., None
    fees = funding = slip_cost = realized = 0.
    pending = dict(kind='TARGET', signal_time=None)
    cooldown = -1
    ledger, fills, signals, funding_rows = [], [], [], []
    max_exposure = max_daily_exposure = conservation_error = 0.
    failure = None
    previous_time = -1

    def equity(p):
        return wallet + q * (entry - p)

    def snapshot(t, p):
        e = equity(p)
        return dict(time=t, date=dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).date().isoformat(),
                    wallet=wallet, quantity=q, entry=entry, mark=p, equity=e,
                    exposure=q * p / e if e > 0 else None, fees=fees,
                    funding_cashflow=funding, slippage_cost=slip_cost, realized_pnl=realized)

    def inspect(t, p, stage):
        nonlocal max_exposure, failure
        e = equity(p)
        if e <= 0:
            failure = dict(time=t, stage=stage, observed_mark=p, observed_equity=e,
                           zero_equity_mark=entry + wallet / q if q else None,
                           exact_crossing_time_known=False, observation_time_known=stage != 'adverse')
            return False
        max_exposure = max(max_exposure, q * p / e)
        return True

    for event in events:
        t, kind = event['time'], event['kind']
        if type(t) is not int or t < previous_time:
            raise ValueError('UNSORTED_EVENT_TIME')
        previous_time = t
        if kind in ('mark', 'adverse'):
            p = event['price']
            if not finite(p) or p <= 0:
                raise ValueError('INVALID_MARK')
            if kind == 'mark':
                mark = p
            if not inspect(t, p, kind):
                # A bar high proves a crossing, not a fill at the high or its timestamp.
                failed_mark = entry + wallet / q if kind == 'adverse' and q else p
                failed_row = snapshot(t, failed_mark)
                if kind == 'adverse':
                    failed_row.update(equity=0., exposure=None)
                ledger.append({**failed_row, 'failure': failure})
                break
            continue
        if mark is None:
            raise ValueError('EVENT_BEFORE_FIRST_MARK')
        if kind == 'funding':
            p, rate = event['price'], event['rate']
            if not finite(p) or p <= 0 or not finite(rate):
                raise ValueError('INVALID_FUNDING_EVENT')
            amount = float(cashflow(-q * p, rate))
            wallet += amount
            funding += amount
            funding_rows.append(dict(time=t, quantity=q, mark=p, rate=rate, cashflow=amount))
        elif kind == 'proxy_funding':
            amount = -q * mark * annual_funding_cost / 365
            wallet += amount
            funding += amount
        elif kind == 'execution':
            p = event['price']
            if not finite(p) or p <= 0:
                raise ValueError('INVALID_EXECUTION_PRICE')
            if pending:
                before = equity(mark)
                if before <= 0:
                    raise ValueError('EXECUTION_AFTER_INSOLVENCY')
                reason = pending['kind']
                target_delta = .6 * before / mark - q
                delta = target_delta if reason == 'TARGET' else max(0., target_delta)
                if reason == 'COVER':
                    delta = -min(q, pending['cover_quantity'])
                if abs(delta) <= max(1e-12, 8 * math.ulp(q)):
                    delta = 0.
                if delta:
                    fill = p * (1 - slippage if delta > 0 else 1 + slippage)
                    charge = abs(delta) * fill * fee
                    if delta > 0:
                        entry = (q * entry + delta * fill) / (q + delta)
                    else:
                        pnl = -delta * (entry - fill)
                        wallet += pnl
                        realized += pnl
                    q += delta
                    wallet -= charge
                    fees += charge
                    slip_cost += abs(delta) * p * slippage
                    if q == 0:
                        entry = 0.
                    error = abs(equity(mark) - before - (delta * (fill - mark) - charge))
                    conservation_error = max(conservation_error, error)
                    if error > max(1e-7, 128 * math.ulp(abs(wallet)), 128 * math.ulp(abs(q * mark))):
                        raise ValueError('FILL_CONSERVATION_MISMATCH')
                    fills.append(dict(time=t, signal_time=pending['signal_time'], reason=reason,
                        delta=delta, price=fill, reference_price=p, mark=mark, equity_before=before,
                        equity_after=equity(mark), fee=charge, quantity_after=q))
                    if reason == 'COVER':
                        cooldown = pending['week'] + 8
                pending = None
        elif kind == 'signal':
            if pending:
                raise ValueError('SIGNAL_WITH_UNEXECUTED_ORDER')
            week = event['week']
            w = q * mark / equity(mark)
            if model == 'B1':
                pending = dict(kind='TARGET')
            elif model == 'C5' and week > cooldown and w > 1.2 + 8 * math.ulp(1.2):
                pending = dict(kind='COVER', cover_quantity=.15 * q, week=week)
            elif model in ('B2', 'C5') and (model != 'C5' or week > cooldown) and w < .6 - 8 * math.ulp(.6):
                pending = dict(kind='ADD')
            if pending:
                pending['signal_time'] = t
            signals.append(dict(time=t, week=week, exposure=w, cooldown_through_week=cooldown,
                                pending=dict(pending) if pending else None))
        elif kind == 'eod':
            current = snapshot(t, mark)
            if ledger and current['date'] <= ledger[-1]['date']:
                raise ValueError('DUPLICATE_EOD')
            ledger.append(current)
            max_daily_exposure = max(max_daily_exposure, current['exposure'])
        else:
            raise ValueError('UNKNOWN_EVENT_KIND')
        if not inspect(t, mark, kind):
            ledger.append({**snapshot(t, mark), 'failure': failure})
            break
    if not events or not ledger:
        raise ValueError('EMPTY_REPLAY')
    final = ledger[-1]
    reconciliation = abs(final['equity'] - (20000 + realized + q * (entry - final['mark']) + funding - fees))
    if reconciliation > max(1e-7, 128 * math.ulp(abs(wallet))):
        raise ValueError('ACCOUNT_RECONCILIATION')
    return dict(model=model, status='NONPOSITIVE_EQUITY' if failure else 'COMPLETE',
        ledger=ledger, fills=fills, signals=signals, funding_events=funding_rows,
        pending=None if failure else pending, failure=failure, max_event_exposure=None if failure else max_exposure,
        exposure_unbounded_before_failure=bool(failure and failure['stage'] == 'adverse'),
        max_observed_positive_exposure=max_exposure, max_daily_exposure=max_daily_exposure,
        max_fill_conservation_error=conservation_error, reconciliation_error=reconciliation)


def measure(account, start_ms, end_ms):
    rows = account['ledger']
    peak, mdd, previous = 20000., 0., 20000.
    returns = []
    for row in rows:
        if 'failure' in row:
            continue
        value = row['equity']
        peak = max(peak, value)
        mdd = min(mdd, value / peak - 1)
        returns.append(value / previous - 1)
        previous = value
    complete = account['status'] == 'COMPLETE'
    final_equity = rows[-1]['equity']
    cagr = (previous / 20000) ** (365.25 * DAY / (end_ms - start_ms)) - 1 if complete else None
    std = statistics.stdev(returns) if len(returns) > 1 else 0.
    return dict(final_equity=final_equity, net_pnl=final_equity - 20000, roi=final_equity / 20000 - 1,
        cagr=cagr, mdd=mdd, calmar=cagr / abs(mdd) if complete and mdd < 0 else None,
        failure_drawdown=final_equity / peak - 1 if not complete else None,
        sharpe=statistics.mean(returns) / std * math.sqrt(365) if complete and std else None,
        max_daily_exposure=account['max_daily_exposure'], max_event_exposure=account['max_event_exposure'],
        fills=len(account['fills']), fees=rows[-1]['fees'], funding_cashflow=rows[-1]['funding_cashflow'],
        slippage_cost=rows[-1]['slippage_cost'], through_date=rows[-1]['date'],
        failure=account['failure'], status=account['status'])
