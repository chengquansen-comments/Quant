"""Causal empirical limit fills in bounded windows of continuous native trading."""
from bisect import bisect_left
import math
from typing import NamedTuple

import numpy as np


MINUTE = 60_000
LOOKBACK = 55
TIME_TOLERANCE = 2 * 60 * MINUTE
DAY = 24 * 60 * MINUTE


class Fit(NamedTuple):
    path: np.ndarray
    before_settlement: bool
    pool: str


def _horizon(window):
    return (window['end'] - window['start']) // MINUTE


def _time_distance(end, start):
    gap = abs(end % DAY - start % DAY)
    return min(gap, DAY - gap)


def _observed(rows, times, window, anchor):
    start, end = window['start'], window['end']
    left, right = bisect_left(times, start), bisect_left(times, end)
    size = _horizon(window)
    if right - left != size or times[left] != start or times[right - 1] != end - MINUTE:
        raise ValueError(f'V3_ORDER_WINDOW_COVERAGE:{window["stage"]}:{start}:{end}')
    low, high = np.empty(size), np.empty(size)
    first_open = None
    for i, row in enumerate(rows[left:right]):
        if row['time'] != start + i * MINUTE:
            raise ValueError('V3_ORDER_WINDOW_MINUTE_ORDER')
        if row['trades'] > 0:
            low[i], high[i] = row['low'] / anchor, row['high'] / anchor
            if i == 0:
                first_open = row['open'] / anchor
        else:
            low[i], high[i] = np.inf, -np.inf
    return (first_open if first_open is not None else np.nan,
            np.minimum.accumulate(low), np.maximum.accumulate(high))


def _pool(history, window, minimum_history):
    start, phase = window['start'], window['phase']
    target_minutes = _horizon(window)
    candidates = [[(past, result) for past, result in completed
                   if past['phase'] == phase and past['end'] <= start and _horizon(past) >= target_minutes]
                  for completed in history[-LOOKBACK:]]
    selectors = (
        ('purpose', lambda past: past['purpose'] == window['purpose']),
        ('phase', lambda past: _time_distance(past['start'], start) <= TIME_TOLERANCE),
    )
    for label, matches in selectors:
        selected = []
        for daily in candidates:
            eligible = [(past, output) for past, output in daily if matches(past)]
            if eligible:
                _, output = min(eligible, key=lambda item: (
                    item[0]['stage'] != window['stage'], _horizon(item[0]) - target_minutes,
                    _time_distance(item[0]['start'], start)))
                selected.append(output)
        if len(selected) >= minimum_history:
            return selected, label
    return [], None


def fit_probabilities(minutes, windows_by_day, minimum_history=8):
    """Map asset, session and stage to a prior-session fill distribution (or None)."""
    if minimum_history < 1:
        raise ValueError('V3_ORDER_WINDOW_MIN_HISTORY')
    days = sorted(windows_by_day)
    result = {}
    for asset, sessions in minutes.items():
        asset_fits, history = {}, []
        for day in days:
            windows = windows_by_day[day]
            fits, outcomes = {}, []
            phases = {phase: (rows, [row['time'] for row in rows]) for phase, rows in sessions[day].items()
                      if phase in ('pre', 'regular')}
            for window in windows:
                stage, start, end = window['stage'], window['start'], window['end']
                anchor = window['anchors'][asset]
                if (stage in fits or start % MINUTE or end % MINUTE or end <= start
                        or not (math.isfinite(anchor) and anchor > 0)):
                    raise ValueError(f'V3_ORDER_WINDOW_INVALID:{day}:{stage}')
                settlement = window.get('settlement')
                size = _horizon(window)
                cutoff = min(size, max(0, (settlement - start) // MINUTE)) if settlement is not None else 0
                past, label = _pool(history, window, minimum_history)
                fits[stage] = (Fit(np.asarray([
                    (opening, low[size - 1], high[size - 1],
                     low[cutoff - 1] if cutoff else np.inf,
                     high[cutoff - 1] if cutoff else -np.inf)
                    for opening, low, high in past]), settlement is not None, label) if past else None)
                rows, times = phases[window['phase']]
                outcomes.append((window, _observed(rows, times, window, anchor)))
            history.append(outcomes)
            asset_fits[day] = fits
        result[asset] = asset_fits
    return result


def evaluate(fit, side, limit_ratio):
    """Return hit probability, mean fill/anchor when hit, count and pre-funding hit probability."""
    if fit is None:
        return None, None, 0, None
    if not (math.isfinite(limit_ratio) and limit_ratio > 0):
        raise ValueError('V3_ORDER_WINDOW_INVALID_LIMIT')
    if side == 'buy' or isinstance(side, (int, float)) and side > 0:
        opening, reach, before = fit.path[:, (0, 1, 3)].T
        hit, crosses_open, early = reach < limit_ratio, opening < limit_ratio, before < limit_ratio
    elif side == 'sell' or isinstance(side, (int, float)) and side < 0:
        opening, reach, before = fit.path[:, (0, 2, 4)].T
        hit, crosses_open, early = reach > limit_ratio, opening > limit_ratio, before > limit_ratio
    else:
        raise ValueError('V3_ORDER_WINDOW_INVALID_SIDE')
    mean_fill = float(np.where(crosses_open[hit], opening[hit], limit_ratio).mean()) if np.any(hit) else None
    return float(hit.mean()), mean_fill, len(hit), float(early.mean()) if fit.before_settlement else None


def check():
    minutes, windows = {}, {}
    for i in range(5):
        day, start = str(i), i * DAY
        rows = [dict(time=start, open=98., low=97., high=100., trades=1),
                dict(time=start+MINUTE, open=101., low=90., high=112., trades=1),
                dict(time=start+2*MINUTE, open=100., low=80., high=115., trades=0)]
        minutes[day] = {'regular': rows}
        windows[day] = [dict(stage='open', purpose='open', phase='regular', start=start,
                             end=start+3*MINUTE, settlement=start+MINUTE, anchors={'SOXS':100.})]
    fits = fit_probabilities({'SOXS':minutes}, windows, minimum_history=2)['SOXS']
    assert evaluate(fits['1']['open'], 'buy', .99) == (None, None, 0, None)
    fit = fits['2']['open']
    assert evaluate(fit, 'buy', .99) == (1., .98, 2, 1.)
    assert evaluate(fit, 'buy', .97) == (1., .97, 2, 0.)
    assert evaluate(fit, 'buy', .89) == (0., None, 2, 0.)
    assert evaluate(fit, -1, 1.12) == (0., None, 2, 0.)
    assert evaluate(fit, 'sell', 1.11) == (1., 1.11, 2, 0.)
    prefix = fit_probabilities({'SOXS':minutes}, {d: windows[d] for d in ('0','1','2')}, 2)
    assert np.array_equal(prefix['SOXS']['2']['open'].path, fit.path, equal_nan=True)
