"""Reproduce the user-selected read-only model with its original research engine."""
from pathlib import Path
import hashlib
import json

import numpy as np

from . import z8_jyp_lock as source
from .backtest_catalog import read_json
from tools.market.jm8_v11 import write_frozen

KEY = 'JYP06'
ID = 'Z8.JYP06@0.1.0'
SPEC = dict(parent='JYP04', semi=31, smooth=True, h=12, line=.90)
SCENARIOS = ('normal', 'stuck', 'single', 'half', 'half3', 'exOil', 'native')
PROOF = source.registration.REG / 'JYP06-replay-v0.1.0.json'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def compare(current, archived):
    require(set(current) == set(archived), '复算字段不一致')
    for key, target in archived.items():
        value = np.asarray(current[key])
        require(value.shape == target.shape, f'{key} 维度不一致')
        if target.dtype.kind in 'UOSb':
            np.testing.assert_array_equal(value, target, err_msg=key)
        else:
            require(np.isfinite(target).all() and np.isfinite(value).all(), f'{key} 存在非有限值')
            np.testing.assert_allclose(value, target, atol=1e-8, rtol=1e-10, err_msg=key)


def replay():
    require(__debug__ and source.roster[KEY] == ID and source.choices[KEY] == SPEC, '复算实现与登记不一致')
    require(source.d34[0] == '2021-10-06' and source.d34[-1] == '2026-12-10', '历史窗口不一致')
    source.boot()
    paths = []
    for scenario in SCENARIOS:
        if scenario == 'native':
            source.nt.prepare_native()
        for cost in ('main', 'stress'):
            frozen = source.read5(cost, KEY, scenario)
            current = source.sim5(cost, KEY, scenario)
            compare(current, frozen)
            n = 94 if scenario == 'native' else 1300
            require(len(current['nav']) == n+1 and len(current['decision']) == n, '缺少决策')
            path = (source.X if scenario not in ('normal', 'native', 'stuck') else source.L) / f'{scenario}-{cost}-{KEY}.npz'
            row = dict(case=scenario, cost=cost, count=n, fields=sorted(frozen),
                       archive=path.relative_to(source.R).as_posix(),
                       sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            if scenario == 'stuck' and cost == 'stress':
                i = source.d34.index('2026-04-28')
                before, after, floor, _, ratio = current['decision'][i, 1:6]
                require(before >= 1 and after <= .900001 and floor <= ratio < 1, '阻塞压力反例不一致')
                row['blocked_replay'] = dict(day=source.d34[i], before=float(before), after=float(after),
                                             ratio=float(ratio), approved=float(current['limits'][i, 4]))
            paths.append(row)
            print(scenario, cost, n, flush=True)
    return dict(strategy=ID, spec=SPEC, archive_end=source.d34[-1], paths=paths,
                read_only=True, orders_enabled=False, history_only=True, qualified=False)


if __name__ == '__main__':
    result = replay()
    if PROOF.exists():
        require(read_json(PROOF) == result, '归档复算结果发生变化')
    write_frozen(PROOF, result)
    print(json.dumps(dict(strategy=ID, paths=len(result['paths']), verified=True)))

