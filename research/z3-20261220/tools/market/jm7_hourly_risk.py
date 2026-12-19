"""Research-only hourly reduction overlay on the existing perpetual replay."""
import inspect
import math
from functools import partial
from typing import NamedTuple

from . import eth_sol_hourly_book as original


class Rule(NamedTuple):
    source: str
    loss: float
    cap: float
    hold: int = 12
    minimum_gross: float = 1.7
    delay: int = 0


def cap_weights(weights, maximum):
    total = math.fsum(weights.values())
    return {s: v * maximum / total for s, v in weights.items()} if total > maximum else weights


class Risk:
    def __init__(self, rule, omit=()):
        self.rule = rule
        self.omit = frozenset(omit)
        self.until = self.pending = None
        self.gross, self.loss = 0., 0.

    def observe(self, opening, closing):
        self.gross = opening['gross_leverage']
        self.loss = 1 - closing['equity'] / opening['equity']

    def step(self, stamp, daily, previous_returns):
        policy = self.rule
        if policy is None:
            return math.inf, False
        if self.omit:
            session = (stamp - original.OFFSET) // original.DAY * original.DAY + original.OFFSET
            if original._date(session) in self.omit:
                self.pending = self.until = None
                return math.inf, False
        if daily and self.until is not None and stamp >= self.until:
            self.until = None
        if previous_returns is not None and self.gross >= policy.minimum_gross:
            limit = self.loss >= policy.loss if policy.source == 'account' else (
                all(move <= -policy.loss for move in previous_returns.values()))
            if limit and self.pending is None:
                self.pending = stamp + policy.delay * original.HOUR
        fired = self.pending is not None and stamp >= self.pending
        if fired:
            self.pending = None
            self.until = stamp + policy.hold * original.HOUR
        return policy.cap if self.until is not None else math.inf, fired


def make_replay(rule, omit=()):
    source = inspect.getsource(original.replay)
    patches = (
        ('    last_gross = 0.\n',
         '    last_gross = 0.\n    extra = risk_factory()\n'),
        ('        opening = snapshot(marks)\n',
         '        cap, new_cut = extra.step(stamp, daily, last_returns)\n'
         '        forced = min(EMERGENCY_CAP, cap) if reasons else cap\n'
         '        if new_cut:\n'
         "            reasons.append('research_hour_cut')\n"
         '        opening = snapshot(marks)\n'),
        ('            equity = opening[\'equity\']\n',
         '            weights = cap_weights(weights, cap)\n'
         '            equity = opening[\'equity\']\n'),
        ('        elif reasons and opening[\'gross_leverage\'] > EMERGENCY_CAP:\n',
         '        elif reasons and opening[\'gross_leverage\'] > forced:\n'),
        ('fill({s: EMERGENCY_CAP * amounts[s] / gross for s in SYMBOLS}',
         'fill({s: forced * amounts[s] / gross for s in SYMBOLS}'),
        ('        closing = snapshot(closes)\n',
         '        closing = snapshot(closes)\n'
         '        if extra.rule is not None:\n'
         '            extra.observe(snapshot(marks), closing)\n'),
    )
    for old, new in patches:
        if source.count(old) != 1:
            raise ValueError(f'Archived replay fragment differs: {old!r}')
        source = source.replace(old, new)
    namespace = {**original.replay.__globals__, 'risk_factory': partial(Risk, rule, omit),
                 'cap_weights': cap_weights}
    exec(compile(source, '<research hourly risk>', 'exec'), namespace)
    return namespace['replay']
