"""Causal weather-inspired research signals; not a reproduction of the source strategy."""
import datetime as dt
import math

from .ml_features import MODE, modeled_available_day


NAMES = ('relative126', 'trend200', 'bubble504', 'bubble_trend', 'price_combined',
         'sahm_trend', 'macro_combined', 'deep_repair_combined')


def _date(value):
    if not isinstance(value, str) or dt.date.fromisoformat(value).isoformat() != value:
        raise ValueError('INVALID_WEATHER_DATE')
    return dt.date.fromisoformat(value)


def _number(value, positive=False):
    return (not isinstance(value, bool) and isinstance(value, (float, int)) and
            math.isfinite(value) and (value > 0 if positive else 0 <= value <= 100))


def _or(left, right):
    if left is True or right is True:
        return True
    return None if left is None or right is None else False


def _monthly_events(unrate_rows, end, extra_sessions):
    values = {}; previous = ''
    for row in unrate_rows:
        date = row['date']; day = _date(date); value = row['value']
        if day.day != 1 or date <= previous or not _number(value):
            raise ValueError('INVALID_WEATHER_UNRATE')
        values[day.year*12+day.month-1] = value
        previous = date
    if not values:
        return []
    end_date = _date(end); events = []; last_actual = None
    # Missing calendar months remain missing, including the latest scheduled observation.
    for month in range(min(values), end_date.year*12+end_date.month):
        year, offset = divmod(month, 12)
        date = dt.date(year, offset+1, 1).isoformat()
        available = modeled_available_day('UNRATE', date, extra_sessions)
        if available > end:
            break
        if month in values:
            last_actual = available
        window = [values.get(m) for m in range(month-14, month+1)]
        complete = all(value is not None for value in window)
        value = (math.fsum(window[-3:])/3 -
                 min(math.fsum(window[i:i+3])/3 for i in range(12))) if complete else None
        events.append(dict(date=date, available=available, value=value,
                           last_actual_available=last_actual,
                           missing_months=sum(v is None for v in window)))
    return events


def build(days, soxx, qqq, spy, unrate_rows, extra_sessions=0):
    """Return completed-session states; order timing and monthly re-entry belong to callers."""
    if type(extra_sessions) is not int or extra_sessions not in (0, 1, 3, 5):
        raise ValueError('INVALID_WEATHER_DELAY')
    if not days or list(days) != sorted(set(days)):
        raise ValueError('INVALID_WEATHER_SESSIONS')
    for day in days:
        _date(day)
    for name, values in (('SOXX', soxx), ('QQQ', qqq), ('SPY', spy)):
        if set(values) != set(days) or any(not _number(values[d], positive=True) for d in days):
            raise ValueError('INVALID_WEATHER_PRICES:'+name)
    events = _monthly_events(unrate_rows, days[-1], extra_sessions)
    rows = {}; risks = {name: {} for name in NAMES}; cursor = -1
    sx = []; nq = []; repair_yesterday = False
    armed = True; entry = None; expiry = None
    bubble_entries = []; missing_dates = []; stale_dates = []
    for i, day in enumerate(days):
        sx.append(soxx[day]); nq.append(qqq[day]); ready = i >= 199
        ma20 = math.fsum(sx[-20:])/20 if i >= 19 else None
        ma200 = math.fsum(sx[-200:])/200 if ready else None
        qqq_ma200 = math.fsum(nq[-200:])/200 if ready else None
        relative = (soxx[day]/soxx[days[i-126]] - spy[day]/spy[days[i-126]]) if i >= 126 else None
        relative_risk = ready and qqq[day] > qqq_ma200 and relative < 0
        trend_risk = ready and soxx[day] < ma200
        bubble_ready = i >= 1260
        raw = (soxx[day]/soxx[days[i-504]] >= 2 and
               soxx[day]/soxx[days[i-504]] - spy[day]/spy[days[i-504]] >= 1 and
               soxx[day]/soxx[days[i-1260]] >= 1.5) if bubble_ready else False
        active = expiry is not None and i < expiry
        entered = False
        if not active and bubble_ready:
            if not raw:
                armed = True
            elif armed:
                entry = day; expiry = i+504; active = True; armed = False; entered = True
                bubble_entries.append(dict(date=day, index=i, expiry_index=expiry))
        bubble_trend = active and trend_risk
        price_risk = relative_risk or bubble_trend
        while cursor+1 < len(events) and events[cursor+1]['available'] <= day:
            cursor += 1
        event = events[cursor] if cursor >= 0 else None
        available = event['available'] if event else None
        last_actual = event['last_actual_available'] if event else None
        stale = last_actual is None or (_date(day)-_date(last_actual)).days > 100
        sahm = event['value'] if event and not stale else None
        known = sahm is not None
        if not known:
            missing_dates.append(day)
        if stale:
            stale_dates.append(day)
        sahm_risk = (sahm >= .5 if known else None) if trend_risk else False
        macro_risk = _or(price_risk, sahm_risk)
        dd252 = soxx[day]/max(sx[-252:])-1 if i >= 251 else None
        rebound = i >= 19 and soxx[day] > ma20 and soxx[day] > soxx[days[i-5]]
        repair = (ready and not active and known and sahm < .5 and dd252 is not None and
                  dd252 <= -.3+1e-12 and rebound and repair_yesterday)
        repair_yesterday = rebound
        daily = dict(relative126=relative_risk, trend200=trend_risk, bubble504=active,
                     bubble_trend=bubble_trend, price_combined=price_risk,
                     sahm_trend=sahm_risk, macro_combined=macro_risk,
                     deep_repair_combined=False if repair else price_risk)
        for name, value in daily.items():
            risks[name][day] = value
        rows[day] = dict(date=day, ready=ready,
                        evaluation='EVALUATED' if ready else 'NOT_EVALUATED_WARMUP',
                        relative126=relative, relative126_risk=relative_risk,
                        ma20=ma20, ma200=ma200, qqq_ma200=qqq_ma200,
                        bubble_ready=bubble_ready, bubble_raw=raw, bubble_active=active,
                        bubble_entered=entered, bubble_entry=entry, bubble_expiry_index=expiry,
                        bubble_armed=armed,
                        bubble_evaluation='EVALUATED' if bubble_ready else 'NOT_EVALUATED_WARMUP',
                        sahm=sahm, sahm_date=event['date'] if event else None,
                        sahm_available=available, sahm_known=known,
                        sahm_last_actual_available=last_actual, sahm_stale=stale,
                        sahm_missing_months=event['missing_months'] if event else None,
                        drawdown252=dd252, repair=repair, rebound_today=rebound,
                        risks=daily)
    return dict(rows=rows, risks=risks, audit=dict(
        definition='WEATHER_INSPIRED_TRANSFER_NOT_ORIGINAL_STRATEGY',
        visibility=MODE, extra_sessions=extra_sessions, sessions=len(days),
        first_price_ready=next((d for d in days if rows[d]['ready']), None),
        first_bubble_ready=next((d for d in days if rows[d]['bubble_ready']), None),
        first_sahm_known=next((d for d in days if rows[d]['sahm_known']), None),
        bubble_entries=bubble_entries, sahm_unknown_dates=missing_dates,
        sahm_stale_dates=stale_dates,
        risk_unknown_dates={name: [d for d in days if risks[name][d] is None] for name in NAMES},
        bubble_expiry='Exclusive session index; active for entry through entry+503. No rolling reset.',
        warmup='False during incomplete price warmup is not evidence of safety.',
        macro='Current-vintage UNRATE; modeled release lag, not SAHMREALTIME or historical PIT.'))
