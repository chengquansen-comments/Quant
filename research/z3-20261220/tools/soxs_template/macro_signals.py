"""Pure, explicitly retrospective release-lag macro features; never historical PIT."""
import bisect
import datetime as dt
import math
from functools import lru_cache

from pandas.tseries.holiday import USFederalHolidayCalendar

MODELS = ('rates_dollar', 'nfci', 'rates_or_nfci', 'credit', 'credit_or_rates')


@lru_cache(maxsize=1)
def holidays():
    return set(d.date() for d in USFederalHolidayCalendar().holidays('1990-01-01', '2040-12-31'))


def business_day(day):
    return day.weekday() < 5 and day not in holidays()


def next_business(day):
    day += dt.timedelta(days=1)
    while not business_day(day):
        day += dt.timedelta(days=1)
    return day


def modeled_available_day(series, observation):
    """Schedule plus conservative embargo, not verified historical first availability."""
    day = dt.date.fromisoformat(observation)
    if series in ('DFII10', 'DGS2', 'DGS10', 'BAMLH0A0HYM2'):
        return next_business(next_business(day)).isoformat()
    monday = day - dt.timedelta(days=day.weekday())
    if series == 'DTWEXBGS':
        release = monday + dt.timedelta(days=7)
        while not business_day(release):
            release += dt.timedelta(days=1)
        return next_business(release).isoformat()
    if series == 'NFCI':
        if day.weekday() != 4:
            raise ValueError('NFCI_OBSERVATION_NOT_FRIDAY')
        release = monday + dt.timedelta(days=9)
        if any(monday + dt.timedelta(days=i) in holidays() for i in (7, 8, 9)):
            release += dt.timedelta(days=1)
        return release.isoformat()
    raise ValueError('UNKNOWN_MACRO_SERIES')


def series_features(days, rows, name, extra_sessions=0):
    if extra_sessions < 0 or days != sorted(set(days)):
        raise ValueError('INVALID_SIGNAL_CALENDAR')
    if [r['date'] for r in rows] != sorted({r['date'] for r in rows}):
        raise ValueError('DUPLICATE_OR_UNSORTED_MACRO')
    events = []
    for row in rows:
        value = row['value']
        if not math.isfinite(value):
            raise ValueError('NONFINITE_MACRO')
        available = modeled_available_day(name, row['date'])
        index = bisect.bisect_left(days, available) + extra_sessions
        if index < len(days):
            events.append((days[index], row['date'], value))
    events.sort()
    visible = {}; available_dates = {}; cursor = 0; output = {}
    horizon = 4 if name == 'NFCI' else 20
    maximum_release_age = 14 if name in ('NFCI', 'DTWEXBGS') else 7
    for day in days:
        while cursor < len(events) and events[cursor][0] <= day:
            available, observation, value = events[cursor]
            visible[observation] = value
            available_dates[observation] = available
            cursor += 1
        dates = sorted(visible)
        row = dict(known=False, observation_date=dates[-1] if dates else None)
        if len(dates) > horizon:
            last, prior = visible[dates[-1]], visible[dates[-1-horizon]]
            age = (dt.date.fromisoformat(day)-dt.date.fromisoformat(dates[-1])).days
            release_age = (dt.date.fromisoformat(day)-dt.date.fromisoformat(available_dates[dates[-1]])).days
            if name == 'DTWEXBGS' and (last <= 0 or prior <= 0):
                raise ValueError('NONPOSITIVE_DOLLAR_INDEX')
            row.update(known=release_age <= maximum_release_age, value=last, change=last/prior-1 if name == 'DTWEXBGS' else last-prior,
                       age_calendar_days=age, modeled_available_date=available_dates[dates[-1]],
                       age_since_modeled_release=release_age,horizon_observations=horizon)
        output[day] = row
    return output


def build_signals(days, series, extra_sessions=0):
    streams = {name: series_features(days, series.get(name, {}).get('rows', []), name, extra_sessions)
               for name in ('DFII10', 'DTWEXBGS', 'NFCI', 'BAMLH0A0HYM2')}
    result = {model: {} for model in MODELS}
    for day in days:
        real, dollar, nfci, credit = (streams[n][day] for n in streams)
        components = {}
        known = real['known'] and dollar['known']
        components['rates_dollar'] = dict(known=known,
            trigger=known and real['change'] >= .25 and dollar['change'] >= .02,
            clear=known and (real['change'] <= 0 or dollar['change'] <= 0))
        known = nfci['known']
        components['nfci'] = dict(known=known, trigger=known and nfci['value'] > 0 and nfci['change'] >= .15,
                                   clear=known and (nfci['value'] <= 0 or nfci['change'] <= 0))
        known = credit['known']
        components['credit'] = dict(known=known, trigger=known and credit['change'] >= .50,
                                     clear=known and credit['change'] <= 0)
        for model, names in (('rates_or_nfci', ('rates_dollar', 'nfci')),
                             ('credit_or_rates', ('credit', 'rates_dollar'))):
            known = all(components[n]['known'] for n in names)
            components[model] = dict(known=known, trigger=known and any(components[n]['trigger'] for n in names),
                                     clear=known and all(components[n]['clear'] for n in names))
        for model in MODELS:
            result[model][day] = {**components[model], 'inputs': {n: s[day] for n, s in streams.items()}}
    return result
