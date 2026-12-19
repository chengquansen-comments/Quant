"""Research the BTC trend reserve in JM7's ordinary bear regime."""
import datetime as dt
from functools import partial
from itertools import product
from pathlib import Path
from statistics import fmean
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm7_btc as study
from . import jm7_btc_trend as trend


class Rule(NamedTuple):
    days: int
    band: float
    cap: float

    def label(self):
        return f'bear-ma{self.days}-band{self.band:g}-cap{self.cap:g}'


def grid():
    rules = [Rule(days, band, cap) for days, band, cap in
             product((80, 90, 100, 110, 120, 140, 160), (0., .01, .02, .03, .04), (.25, .5))]
    return {r.label(): r for r in rules}


def build_targets(parent, states, prices, rule, *, blocked):
    closes = []
    active = False
    targets = {}
    for day, close in sorted(prices[study.BTC].items()):
        closes.append(close)
        if len(closes) >= rule.days:
            ratio = close / fmean(closes[-rule.days:])
            if ratio > 1. + rule.band:
                active = True
            elif ratio <= 1. - rule.band:
                active = False
        if day in parent:
            raw = parent[day]
            available = max(0., 1.5 - sum(raw.values()))
            btc = min(rule.cap, available) if active and states[day] == 'bear' and day not in blocked else 0.
            targets[day] = {**raw, study.BTC: btc}
    if targets.keys() != parent.keys():
        raise ValueError('BTC spot sessions are missing at a JM7 decision boundary')
    return targets


if __name__ == '__main__':
    folder = study.ROOT / ('bear_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    try:
        blocked, evidence = trend.top_protection()
        study.run(folder, cases=grid(), build=partial(build_targets, blocked=blocked), extra_evidence=evidence,
                  extra_code=(Path(__file__), Path(trend.__file__)))
    except Exception as error:
        if folder.is_dir():
            atomic_write(folder / 'failed_run.json', canonical(dict(error=repr(error))))
        raise
