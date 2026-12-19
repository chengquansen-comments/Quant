"""Completed daily BTC cycle and independent ETH/SOL close-range signals."""
from collections import deque
from math import isfinite

from .aiyuan_btc_cycle_handoff import CASES, decision_variant


WINDOW = 20
LOW = .20
HIGH = .80


def cycle(daily):
    """Return the frozen BTC perpetual study's date-keyed cycle states."""
    ohlc = {}
    for day, opening, close in daily:
        # The historical cycle reads only the close from each four-field quote.
        ohlc[day.isoformat()] = (opening, max(opening, close), min(opening, close), close)
    decision = decision_variant(*CASES['floor_reentry_weight_10pp'])
    return decision(ohlc, {})


def zones(daily_closes):
    """Classify each completed close within its trailing 20 closes, including today."""
    result = {}
    window = deque(maxlen=WINDOW)
    previous_day = None
    for day, close in daily_closes.items():
        if previous_day is not None and day <= previous_day:
            raise ValueError(f'Daily closes must be in ascending date order at {day}')
        if not isfinite(close) or close <= 0:
            raise ValueError(f'Invalid closing price at {day}')
        previous_day = day
        window.append(close)
        if len(window) < WINDOW:
            continue
        bottom, top = min(window), max(window)
        position = (close - bottom) / (top - bottom) if top > bottom else .5
        zone = 'mid'
        if position >= HIGH:
            zone = 'high'
        elif position <= LOW:
            zone = 'low'
        result[day] = {'zone': zone, 'range_position': position}
    return result
