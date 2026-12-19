"""Pure completed-bar and release-lag macro features; no model fitting or I/O."""
import bisect
import calendar
import datetime as dt
import math

from .breadth_signals import _nyse_sessions, _rows, modeled_available_day as breadth_available_day
from .macro_signals import business_day, next_business

MODE = 'CURRENT_AND_ARCHIVE_VINTAGE_RELEASE_LAG_PROXY_NOT_PIT'
GROUPS = {
    '美债利率与期限结构': ('DGS3MO', 'DGS2', 'DGS5', 'DGS10', 'DGS30', 'T10Y2Y', 'T10Y3M'),
    '实际利率与通胀预期': ('DFII5', 'DFII10', 'T5YIE', 'T10YIE', 'T5YIFR'),
    '货币市场': ('EFFR', 'SOFR'), '信用': ('BAMLH0A0HYM2', 'BAA10Y', 'AAA10Y'),
    '美元与流动性': ('DTWEXBGS', 'WALCL', 'WTREGEN', 'RRPONTSYD', 'WRESBAL'),
    '金融压力': ('NFCI', 'NFCICREDIT', 'STLFSI4', 'VIXCLS'),
    '经济与通胀': ('ICSA', 'UNRATE', 'INDPRO', 'CPIAUCSL', 'PCEPI', 'PERMIT', 'HOUST', 'TCU'),
    '能源': ('DCOILWTICO', 'DCOILBRENTEU')}
CATALOG = {name: group for group, names in GROUPS.items() for name in names}
MONTHLY = {'UNRATE', 'INDPRO', 'CPIAUCSL', 'PCEPI', 'PERMIT', 'HOUST', 'TCU'}
WEEKLY = {'WALCL': 2, 'WTREGEN': 2, 'WRESBAL': 2, 'NFCI': 4, 'NFCICREDIT': 4,
          'STLFSI4': 4, 'ICSA': 5}
EXTENDED = MONTHLY | {'WALCL', 'WTREGEN', 'WRESBAL', 'NFCI', 'NFCICREDIT', 'ICSA',
                      'DCOILWTICO', 'DCOILBRENTEU'}
ACTIVATION = {'SOFR': '2018-04-03', 'STLFSI4': '2022-11-10'}
RATE_SOURCES = set(GROUPS['美债利率与期限结构'] + GROUPS['实际利率与通胀预期'] +
                   GROUPS['货币市场'] + GROUPS['信用'])
SIGNED_INDICES = {'NFCI', 'NFCICREDIT', 'STLFSI4'}
OIL = {'DCOILWTICO', 'DCOILBRENTEU'}
PRICE_SYMBOLS = ('SOXS', 'QQQ', 'SPY')
PRICE_FEATURES = ('return5', 'return20', 'return60', 'vol20', 'range20', 'gap1',
                  'close_vs_MA20', 'close_vs_MA60')


def _date(day):
    if not isinstance(day, str) or dt.date.fromisoformat(day).isoformat() != day:
        raise ValueError('INVALID_ML_FEATURE_DATE')
    return dt.date.fromisoformat(day)


def modeled_available_day(name, observation, extra_sessions=0):
    if name not in CATALOG or type(extra_sessions) is not int or extra_sessions not in (0, 1, 3, 5):
        raise ValueError('INVALID_ML_FEATURE_AVAILABILITY')
    day = _date(observation)
    if name in MONTHLY:
        if day.day != 1:
            raise ValueError('ML_MONTHLY_LABEL_NOT_MONTH_START')
        year, month = divmod(day.year * 12 + day.month - 1 + 2, 12)
        month += 1
        available = dt.date(year, month, calendar.monthrange(year, month)[1])
    elif name in ('WALCL', 'WTREGEN', 'WRESBAL'):
        return breadth_available_day('WRESBAL', observation, extra_sessions)
    elif name in ('NFCI', 'NFCICREDIT'):
        return breadth_available_day('NFCI', observation, extra_sessions)
    elif name == 'STLFSI4':
        available = day + dt.timedelta(days=7)
    elif name in ('DTWEXBGS', 'ICSA'):
        return breadth_available_day(name, observation, extra_sessions)
    elif name in OIL:
        monday = day-dt.timedelta(days=day.weekday())
        release = monday+dt.timedelta(days=9)
        if any(not business_day(monday+dt.timedelta(days=i)) for i in (7, 8, 9)):
            release += dt.timedelta(days=1)
        available = next_business(release)
    else:
        available = next_business(next_business(day))
    while not business_day(available):
        available += dt.timedelta(days=1)
    sessions = _nyse_sessions()
    index = bisect.bisect_left(sessions, available.isoformat()) + extra_sessions
    if available.isoformat() < sessions[0] or index >= len(sessions):
        raise ValueError('ML_FEATURE_CALENDAR_OUTSIDE_RANGE')
    return sessions[index]


def _policy(name, item):
    frequency = 'M' if name in MONTHLY else 'W' if name in WEEKLY else 'D'
    meta = item.get('metadata', {})
    if not isinstance(meta, dict) or meta.get('frequency_short', frequency) != frequency:
        raise ValueError('ML_MACRO_FREQUENCY_MISMATCH:' + name)
    transform = ('basis_point_change' if name in RATE_SOURCES else
                 'percentage_point_change' if name in ('UNRATE', 'TCU') else
                 'signed_index_change' if name in SIGNED_INDICES else
                 'signed_change_over_prior_abs_mean' if name in OIL else
                 'log1p_billions_change' if name == 'RRPONTSYD' else 'log_ratio')
    units = meta.get('units', 'Billions of US Dollars' if name == 'RRPONTSYD' else None)
    if name == 'RRPONTSYD' and units not in ('Billions of US Dollars', 'Billions of U.S. Dollars',
                                            'Millions of US Dollars', 'Millions of U.S. Dollars'):
        raise ValueError('ML_RRP_UNIT_UNKNOWN')
    return dict(tier='short_history_or_method' if name in ACTIVATION else
                'extended_proxy' if name in EXTENDED else 'core', frequency=frequency,
                transform=transform, change_observations={'D': 20, 'W': 4, 'M': 3}[frequency],
                rank_observations={'D': 252, 'W': 52, 'M': 12}[frequency],
                maximum_release_age=14 if name == 'DTWEXBGS' or name in OIL else {'D': 7, 'W': 14, 'M': 100}[frequency],
                observation_floor=ACTIVATION.get(name), input_units=units,
                historical_pit=False, visibility=MODE)


def _change(name, rows, index, policy):
    horizon = policy['change_observations']
    current, prior = rows[index][1], rows[index-horizon][1]
    kind = policy['transform']
    if kind == 'basis_point_change':
        return 100 * (current-prior)
    if kind in ('percentage_point_change', 'signed_index_change'):
        return current-prior
    if kind == 'signed_change_over_prior_abs_mean':
        scale = sum(abs(row[1]) / horizon for row in rows[index-horizon:index])
        return (current-prior) / scale if scale > 0 else None
    if kind == 'log1p_billions_change':
        factor = .001 if policy['input_units'].startswith('Millions') else 1.
        return math.log1p(current*factor)-math.log1p(prior*factor)
    return math.log(current)-math.log(prior) if current > 0 and prior > 0 else None


def _macro_events(name, item, policy, extra_sessions):
    original = _rows({name: item}, name)
    for day, value in original:
        if name in WEEKLY and _date(day).weekday() != WEEKLY[name]:
            raise ValueError('ML_MACRO_WEEK_LABEL_MISMATCH:' + name)
        if name in MONTHLY and _date(day).day != 1:
            raise ValueError('ML_MACRO_MONTH_LABEL_MISMATCH:' + name)
        if name == 'RRPONTSYD' and value < 0:
            raise ValueError('ML_NEGATIVE_RRP')
    rows = [(d, v) for d, v in original if not policy['observation_floor'] or d >= policy['observation_floor']]
    history, events = [], []
    for index in range(policy['change_observations'], len(rows)):
        score = _change(name, rows, index, policy)
        if score is not None and not math.isfinite(score):
            raise ValueError('NONFINITE_ML_MACRO_FEATURE:' + name)
        reference = history[-policy['rank_observations']:]
        rank = (bisect.bisect_right(sorted(reference), score) / len(reference)
                if score is not None and len(reference) == policy['rank_observations'] else None)
        events.append(dict(date=rows[index][0], available=modeled_available_day(name, rows[index][0], extra_sessions),
                           change=score, percentile=rank))
        if score is not None:
            history.append(score)
    policy.update(input_observations=len(original), admitted_observations=len(rows),
                  pre_activation_excluded=len(original)-len(rows),
                  undefined_change_observations=sum(e['change'] is None for e in events))
    return sorted(events, key=lambda e: (e['available'], e['date']))


def _price_features(symbol, bars):
    closes, logs, returns, output = [], [], [], {}
    previous = ''
    sessions = set(_nyse_sessions())
    for index, bar in enumerate(bars):
        day = bar.get('session', bar.get('date'))
        _date(day)
        if day <= previous or day not in sessions:
            raise ValueError('ML_PRICE_DUPLICATE_OR_INVALID_SESSION:' + symbol)
        values = [bar[k] for k in ('open', 'high', 'low', 'close')]
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
            raise ValueError('NONFINITE_ML_PRICE:' + symbol)
        o, h, low, close = values
        if not 0 < low <= min(o, close) <= max(o, close) <= h:
            raise ValueError('INVALID_ML_PRICE_OHLC:' + symbol)
        log_close = math.log(close)
        closes.append(close)
        logs.append(log_close)
        row = {name: None for name in PRICE_FEATURES}
        if index:
            returns.append(log_close-logs[-2])
            row['gap1'] = math.log(o)-logs[-2]
        for horizon in (5, 20, 60):
            if index >= horizon:
                row['return'+str(horizon)] = log_close-logs[-1-horizon]
        if index >= 20:
            recent = returns[-20:]
            average = sum(recent)/20
            row['vol20'] = math.sqrt(sum((v-average)**2 for v in recent)/20)
        for horizon in (20, 60):
            if index+1 >= horizon:
                row['close_vs_MA'+str(horizon)] = log_close-math.log(sum(v/horizon for v in closes[-horizon:]))
        if index >= 19:
            window = bars[index-19:index+1]
            row['range20'] = sum((math.log(b['high'])-math.log(b['low']))/20 for b in window)
            if symbol == 'SOXS':
                trough, rise = logs[-20], 0.
                for value in logs[-20:]:
                    trough = min(trough, value)
                    rise = max(rise, value-trough)
                row.update(adverse_rise20=rise, distance_high20=log_close-math.log(max(b['high'] for b in window)))
        elif symbol == 'SOXS':
            row.update(adverse_rise20=None, distance_high20=None)
        if any(v is not None and not math.isfinite(v) for v in row.values()):
            raise ValueError('NONFINITE_ML_PRICE_FEATURE:' + symbol)
        output[day] = {symbol+'_'+name: value for name, value in row.items()}
        previous = day
    return output


def build_features(days, prices, series, extra_sessions=0):
    """Construct causal raw features; fold-specific imputation/scaling belongs to training."""
    if not isinstance(prices, dict) or not isinstance(series, dict) or type(extra_sessions) is not int or extra_sessions not in (0, 1, 3, 5):
        raise ValueError('INVALID_ML_FEATURE_INPUT')
    sessions = set(_nyse_sessions())
    if days != sorted(set(days)) or any(day not in sessions for day in days):
        raise ValueError('INVALID_ML_FEATURE_SESSION_CALENDAR')
    rows, columns, policies = {day: {} for day in days}, {}, {}
    for symbol in PRICE_SYMBOLS:
        bars = prices.get(symbol, [])
        if not isinstance(bars, list):
            raise ValueError('INVALID_ML_PRICE_ROWS:' + symbol)
        stream = _price_features(symbol, bars)
        names = (*PRICE_FEATURES, 'adverse_rise20', 'distance_high20') if symbol == 'SOXS' else PRICE_FEATURES
        for name in names:
            columns[symbol+'_'+name] = dict(group='价格与波动', source=symbol, tier='core')
        for day in days:
            if day not in stream:
                raise ValueError('ML_PRICE_SESSION_MISSING:' + symbol + ':' + day)
            rows[day].update(stream[day])
    for name, group in CATALOG.items():
        item = series.get(name, {})
        if not isinstance(item, dict):
            raise ValueError('INVALID_ML_MACRO_SOURCE:' + name)
        policy = _policy(name, item)
        events = _macro_events(name, item, policy, extra_sessions)
        policies[name] = policy
        for suffix in ('change', 'percentile'):
            columns[name+'_'+suffix] = dict(group=group, source=name, tier=policy['tier'])
        cursor, latest = 0, None
        for day in days:
            while cursor < len(events) and events[cursor]['available'] <= day:
                latest = events[cursor]
                cursor += 1
            known = latest and (_date(day)-_date(latest['available'])).days <= policy['maximum_release_age']
            rows[day][name+'_change'] = latest['change'] if known else None
            rows[day][name+'_percentile'] = latest['percentile'] if known else None
    return dict(rows=rows, columns=columns, admission=dict(sources=policies, visibility=MODE,
        historical_pit=False, extra_sessions=extra_sessions, fold_scaling_performed=False, completed_daily_bars_only=True,
        release_proxies=dict(oil='Observation-week Monday+9 days; release-week early Fed holiday adds one day; next Fed business close, then NYSE delay',
                             STLFSI4='Observation Friday+7 days, Fed holiday roll, then NYSE delay'),
        excluded={'volume': 'Raw/split volume consistency is not established by this pure input contract.'},
        limitations=['Current/archived vintages and modelled release days are not historical PIT.',
                     'Monthly month+2-end clocks are background proxies; revisions are not removed.',
                     'EIA uses a conservative following-week batch clock; actual historical release times remain unverified.']))
