"""Research a BTC trend sleeve funded by the unused JM7 portfolio budget."""
import datetime as dt
import json
from functools import partial
from itertools import product
from pathlib import Path
from statistics import fmean
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm7_btc as study


class Rule(NamedTuple):
    mode: str
    days: int
    exit_days: int
    scope: str
    cap: float

    def label(self):
        return f'{self.mode}-{self.days}-{self.exit_days}-{self.scope}-{self.cap:g}'


def grid():
    signals = [('ma', n, 0) for n in (20, 35, 50, 75, 100)] + [('channel', 20, 10), ('channel', 35, 15), ('channel', 55, 20)]
    rules = [Rule(*signal, scope, cap)
             for signal, scope, cap in product(signals, ('all', 'bull', 'bear', 'idle'), (.25, .5, .75))]
    return {r.label(): r for r in rules}


def build_targets(parent, states, prices, rule, *, blocked):
    history = []
    holding = False
    targets = {}
    for day, close in sorted(prices[study.BTC].items()):
        if rule.mode == 'channel':
            if len(history) >= rule.days:
                if close > max(history[-rule.days:]):
                    holding = True
                elif close < min(history[-rule.exit_days:]):
                    holding = False
            history.append(close)
        else:
            history.append(close)
            holding = len(history) >= rule.days and close > fmean(history[-rule.days:])
        if day not in parent:
            continue
        raw = parent[day]
        row = targets[day] = {**raw, study.BTC: 0.}
        if not holding or day in blocked or states[day] == 'cooldown':
            continue
        gross = sum(raw.values())
        active = (rule.scope == 'all' or (rule.scope == 'idle' and gross == 0.)
                  or (rule.scope == 'bull' and states[day] in study.RISK_ON)
                  or (rule.scope == 'bear' and states[day] == 'bear'))
        if active:
            row[study.BTC] = min(rule.cap, max(0., 1.5 - gross))
    if targets.keys() != parent.keys():
        raise ValueError('BTC spot sessions are missing at a JM7 decision boundary')
    return targets


def top_protection():
    jm6 = study.jm7.jm6
    record = json.loads(jm6.REGISTRATION.read_bytes())
    path = jm6.SOURCE / 'targets.json'
    name = path.relative_to(study.jm7.ROOT).as_posix()
    digest = study.sha(path)
    if digest != record['evidence'][name]:
        raise ValueError('Frozen JM6 portfolio protection changed')
    targets = json.loads(path.read_bytes())
    blocked = frozenset(d for d, row in targets[jm6.CASE].items() if row != targets['integrated'][d])
    return blocked, {name: digest}


if __name__ == '__main__':
    folder = study.ROOT / ('trend_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    try:
        blocked, evidence = top_protection()
        study.run(folder, cases=grid(), build=partial(build_targets, blocked=blocked), extra_evidence=evidence,
                  extra_code=(Path(__file__),))
    except Exception as error:
        if folder.is_dir():
            atomic_write(folder / 'failed_run.json', canonical(dict(error=repr(error))))
        raise
