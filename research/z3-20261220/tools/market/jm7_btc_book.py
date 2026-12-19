"""Extend the frozen JM7 hourly replay to price and settle a third linear leg."""
import inspect
from types import FunctionType, SimpleNamespace

from . import eth_sol_hourly_book as original
from . import jm7_v1_1 as baseline
from .jm7_btc_inputs import BTC
from .jm7_full_drawdown_intraday import IntradayRisk


ALTS = original.SYMBOLS
SYMBOLS = (*ALTS, BTC)


def make_replay():
    source = inspect.getsource(original.replay)
    patches = (
        ('*, seed, fee, maintenance, drift,', '*, parent_targets, seed, fee, maintenance, drift,'),
        ('first_market, second_market = (markets[s] for s in SYMBOLS)',
         'series = [markets[s] for s in SYMBOLS]'),
        ('first = first_market[0][0]', 'first = series[0][0][0]'),
        ('len(first_market) != len(second_market)', 'len({len(rows) for rows in series}) != 1'),
        ('zip(first_market, second_market, strict=True)', 'zip(*series, strict=True)'),
        ('raw = targets[_date(stamp)]', 'day = _date(stamp)\n            raw = targets[day]\n            parent = parent_targets[day]'),
        ('all(raw[s] == 1.5 for s in SYMBOLS)', 'all(parent[s] == 1.5 for s in ALTS)'),
        ('dict.fromkeys(SYMBOLS, EMERGENCY_CAP / 2)', '{**dict.fromkeys(ALTS, EMERGENCY_CAP / 2), BTC: 0.}'),
        ('last_returns = {s: closes[s] / marks[s] - 1 for s in SYMBOLS}',
         'last_returns = {s: closes[s] / marks[s] - 1 for s in ALTS}'),
    )
    for before, after in patches:
        if source.count(before) != 1:
            raise ValueError(f'Frozen hourly replay fragment changed: {before!r}')
        source = source.replace(before, after)
    joint = original._joint_orders
    order_solver = FunctionType(joint.__code__, {**joint.__globals__, 'SYMBOLS': SYMBOLS})
    replay_namespace = {**original.replay.__globals__, 'ALTS': ALTS, 'SYMBOLS': SYMBOLS,
                        'BTC': BTC, '_joint_orders': order_solver}
    replay = FunctionType(original.replay.__code__, replay_namespace)
    builder = baseline.hourly_risk.make_replay
    # Reuse the v1.1 overlay compiler against the three-leg replay source.
    engine = FunctionType(builder.__code__, {**builder.__globals__, 'Risk': IntradayRisk,
                          'original': SimpleNamespace(replay=replay),
                          'inspect': SimpleNamespace(getsource=lambda fn: source)})
    return engine(baseline.RULE, ())
