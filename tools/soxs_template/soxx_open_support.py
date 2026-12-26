"""Outcome-blind inventory of weekly breadth and momentum regimes."""
from datetime import date
from collections import defaultdict
import numpy as np


def week_ends(days):
    weeks = [date.fromisoformat(d).isocalendar()[:2] for d in days]
    return [i for i in range(len(days)-1) if weeks[i] != weeks[i+1]]


def rank(panel, i, lookback):
    if i < lookback:
        raise ValueError("Insufficient warm-up")
    window = panel.closes[i-lookback:i+1]
    eligible = panel.members[i] & np.all(np.isfinite(window) & (window > 0), axis=0)
    gains = np.log(window[-1] / window[0])
    if not np.isfinite(gains[0]):
        raise ValueError("Missing SOXX")
    leaders = np.flatnonzero(eligible & (gains > max(gains[0], 0.)))
    return float(gains[0]), sorted(leaders, key=lambda j: (-gains[j], panel.symbols[j]))


def support(panel, start, end):
    counts = {}
    for horizon in (42, 63, 84):
        previous = {}
        for i in week_ends(panel.days):
            if not start <= panel.days[i] < end:
                continue
            gain, leaders = rank(panel, i, horizon)
            for label, state in [('sector', gain > 0)] + [
                    (f'qualified_{n}', len(leaders) >= n) for n in (4, 6, 8)]:
                key = f'{horizon}_{label}'
                entry = counts.setdefault(key, defaultdict(lambda: dict(
                    on=0, off=0, on_runs=0, off_runs=0)))
                side = 'on' if state else 'off'
                for period in ('all', panel.days[i][:4]):
                    entry[period][side] += 1
                    entry[period][side+'_runs'] += int(previous.get(key) != state)
                previous[key] = state
    return counts


if __name__ == '__main__':
    import json
    from .soxx_open_inputs import load_inputs
    p = load_inputs()
    print(json.dumps(support(p, '2022-05-31', '2026-07-28')))
