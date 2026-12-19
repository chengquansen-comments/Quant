"""Pure source-observation features and prior-window ranks; no historical PIT claim."""
import bisect
import datetime as dt
import math
from functools import lru_cache

from .macro_signals import business_day, modeled_available_day as original_available_day

MODE = 'CURRENT_AND_ARCHIVE_VINTAGE_RELEASE_LAG_PROXY_NOT_PIT'
MODELS = ('nominal', 'curve', 'real', 'credit', 'dollar', 'reserves', 'stress', 'growth')
SOURCES = dict(nominal='DGS10', curve='DGS10', real='DFII10', credit='BAMLH0A0HYM2',
               dollar='DTWEXBGS', reserves='WRESBAL', stress='NFCI', growth='ICSA')
WEEKDAYS = {'WRESBAL': 2, 'NFCI': 4, 'ICSA': 5}


def _date(value):
    if not isinstance(value, str) or dt.date.fromisoformat(value).isoformat() != value:
        raise ValueError('INVALID_BREADTH_DATE')
    return dt.date.fromisoformat(value)


@lru_cache(maxsize=1)
def _nyse_sessions():
    import exchange_calendars as xc
    calendar = xc.get_calendar('XNYS', start='1990-01-01', end='2040-12-31')
    return tuple(day.date().isoformat() for day in calendar.sessions)


def modeled_available_day(name, observation, extra_sessions=0):
    if type(extra_sessions) is not int or extra_sessions not in (0, 1, 3, 5):
        raise ValueError('INVALID_BREADTH_DELAY')
    day = _date(observation)
    if name in WEEKDAYS and day.weekday() != WEEKDAYS[name]:
        raise ValueError('INVALID_BREADTH_WEEK_LABEL:' + name)
    if name == 'WRESBAL':
        available = day + dt.timedelta(days=5)
    elif name == 'ICSA':
        available = day + dt.timedelta(days=6)
    else:
        available = _date(original_available_day(name, observation))
    while not business_day(available):
        available += dt.timedelta(days=1)
    sessions = _nyse_sessions()
    if available.isoformat() < sessions[0]:
        raise ValueError('BREADTH_CALENDAR_OUTSIDE_RANGE')
    index = bisect.bisect_left(sessions, available.isoformat()) + extra_sessions
    if index >= len(sessions):
        raise ValueError('BREADTH_CALENDAR_OUTSIDE_RANGE')
    return sessions[index]


def _rows(series, name):
    item = series.get(name, {})
    if not isinstance(item, dict):
        raise ValueError('INVALID_BREADTH_SERIES:' + name)
    data = item.get('data', item)
    if not isinstance(data, dict) or not isinstance(data.get('rows', []), list):
        raise ValueError('INVALID_BREADTH_ROWS:' + name)
    rows = []
    previous = ''
    for row in data.get('rows', []):
        day, value = row['date'], row['value']
        observed = _date(day)
        if day <= previous:
            raise ValueError('DUPLICATE_OR_UNSORTED_BREADTH:' + name)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError('NONFINITE_OR_INVALID_BREADTH_VALUE:' + name)
        if name in ('DTWEXBGS', 'WRESBAL', 'ICSA') and value <= 0:
            raise ValueError('NONPOSITIVE_BREADTH_LOG_INPUT:' + name)
        if name in WEEKDAYS and observed.weekday() != WEEKDAYS[name]:
            raise ValueError('INVALID_BREADTH_WEEK_LABEL:' + name)
        rows.append((day, float(value)))
        previous = day
    return rows


def _features(model, inputs):
    source = SOURCES[model]
    rows = inputs[source]
    if model == 'curve':
        short = dict(inputs['DGS2'])
        rows = [(day, value, short[day]) for day, value in rows if day in short]
    horizon = 16 if model == 'growth' else 4 if model in ('reserves', 'stress') else 20
    result = []
    for index in range(horizon, len(rows)):
        day, value = rows[index][:2]
        prior = rows[index-horizon][1]
        direction = True
        if model == 'growth':
            recent = sum(row[1] / 4 for row in rows[index-3:index+1])
            earlier = sum(row[1] / 4 for row in rows[index-16:index-12])
            score = math.log(recent) - math.log(earlier)
        elif model == 'curve':
            score = (prior-rows[index-horizon][2]) - (value-rows[index][2])
            direction = rows[index][2] - rows[index-horizon][2] > 0
        elif model in ('dollar', 'reserves'):
            score = (math.log(value)-math.log(prior)) * (-1 if model == 'reserves' else 1)
        else:
            score = value-prior
        if not math.isfinite(score):
            raise ValueError('NONFINITE_BREADTH_FEATURE:' + model)
        result.append((day, score, direction))
    return result


def _events(model, features, extra_sessions):
    weekly = model in ('reserves', 'stress', 'growth')
    reference_size, turn = (52, 1) if weekly else (252, 5)
    history = []
    events = []
    for day, score, direction in features:
        reference = history[-reference_size:]
        percentile = (bisect.bisect_right(sorted(reference), score) / reference_size
                      if len(reference) == reference_size else None)
        events.append(dict(observation_date=day,
            modeled_available_date=modeled_available_day(SOURCES[model], day, extra_sessions),
            score=score, percentile=percentile, direction=direction,
            turn=len(history) >= turn and score <= history[-turn],
            reference_observations=len(reference)))
        history.append(score)
    return sorted(events, key=lambda row: (row['modeled_available_date'], row['observation_date']))


def build_signals(days, series, extra_sessions=0):
    """Accept existing rows or breadth catalogue data.rows, and a genuine ETF session list."""
    if not isinstance(series, dict) or type(extra_sessions) is not int or extra_sessions not in (0, 1, 3, 5):
        raise ValueError('INVALID_BREADTH_INPUT')
    if days != sorted(set(days)):
        raise ValueError('DUPLICATE_OR_UNSORTED_BREADTH_SESSIONS')
    sessions = set(_nyse_sessions())
    for day in days:
        _date(day)
        if day not in sessions:
            raise ValueError('BREADTH_ETF_DAY_NOT_NYSE_SESSION')
    inputs = {name: _rows(series, name) for name in {*SOURCES.values(), 'DGS2'}}
    output = {}
    for model in MODELS:
        events = _events(model, _features(model, inputs), extra_sessions)
        maximum_age = 14 if model in ('dollar', 'reserves', 'stress', 'growth') else 7
        cursor, latest = 0, None
        stream = {}
        for day in days:
            while cursor < len(events) and events[cursor]['modeled_available_date'] <= day:
                latest = events[cursor]
                cursor += 1
            known = bool(latest and latest['percentile'] is not None and
                         (_date(day)-_date(latest['modeled_available_date'])).days <= maximum_age)
            stream[day] = dict(known=known,
                trigger=known and latest['score'] > 0 and latest['percentile'] >= .8 and latest['direction'],
                clear=known and latest['turn'], reset=known and latest['score'] <= 0,
                score=latest['score'] if latest else None,
                percentile=latest['percentile'] if latest else None,
                observation_date=latest['observation_date'] if latest else None,
                modeled_available_date=latest['modeled_available_date'] if latest else None,
                reference_observations=latest['reference_observations'] if latest else 0,
                visibility=MODE, historical_pit=False)
        output[model] = stream
    return output
