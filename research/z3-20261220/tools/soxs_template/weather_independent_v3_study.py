"""Freeze the user-selected independent 60/40 research champion."""
import argparse
import datetime as dt
import hashlib
import math
from pathlib import Path
from types import FunctionType

from tools.data_center.storage import UTC, atomic_write, canonical
from . import weather_independent_v2_study as v2
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


VERSION = 'soxs-soxl-independent-shared-soxx-low38-v3'
PARAMETERS = {**v2.PARAMETERS, 'leg_weights': [.60, .40]}
PREVIOUS = v2.REGISTRY / 'active_independent_v2.json'
SOURCE = v2.three.ROOT / 'research/weather_v2_stress_20261107T105515_991272Z'
REFERENCE = {
    str(SOURCE / 'protocol.json'): '7769f507a14581fea409ad36666af8604f758a8d58982aa9ede769f2fa77ac79',
    str(SOURCE / 'results.json'): '98ecd1af1abfd1238bc0eab89517f18d509e13df9c383aacab4a914eadf0440b',
    str(SOURCE / 'accounts/base60.json'): 'd0994d707f1a9c06c6a53e26c9464583f1668220d85209673b5987e3eb3a94a7',
}
load_bundle = v2.load_bundle
scenario_inputs = v2.scenario_inputs

_portfolio = FunctionType(v2.engine.portfolio_replay.__code__,
                          {**v2.engine.portfolio_replay.__globals__, 'GOAL': tuple(PARAMETERS['leg_weights'])})


def fixed_replay(bundle, inputs):
    sleeves = inputs['short_series'] + [inputs['new_long'][s]['ledger'] for s in v2.three.SYMBOLS]
    return _portfolio(bundle['sample'], sleeves, inputs['blocked'], inputs['deploy'], inputs['fees'])


def activate(folder, previous):
    from .current_independent_monitor import load_record

    if PREVIOUS.exists() and v2.three.read(PREVIOUS) != previous:
        raise ValueError('INDEPENDENT_V2_ARCHIVE_CONFLICT')
    if not PREVIOUS.exists():
        save(v2.REGISTRY, PREVIOUS.name, previous)
    protocol = v2.three.read(folder / 'protocol.json')
    evidence = {str(p): sha(p) for p in (folder / 'protocol.json', folder / 'results.json',
        folder / 'state.json', folder / 'accounts/fixed.json')}
    name = VERSION + '_' + folder.name.removeprefix('weather_independent_v3_') + '.json'
    record = dict(id=VERSION, status='USER_SELECTED_RESEARCH_CHAMPION', research_only=True, parent_id=previous['id'],
        parameters=PARAMETERS, parameter_sha256=hashlib.sha256(canonical(PARAMETERS)).hexdigest(),
        inputs=protocol['inputs'], evidence=evidence, snapshot=str(folder / 'state.json'),
        ledger=str(folder / 'accounts/fixed.json'), from_date=protocol['start'], through_date=protocol['end'],
        scenarios=v2.three.read(folder / 'results.json')['scenarios'])
    path = v2.REGISTRY / name
    if path.exists() and v2.three.read(path) != record:
        raise ValueError('INDEPENDENT_V3_IMMUTABLE_RECORD_EXISTS')
    save(v2.REGISTRY, name, record)
    pointer = dict(id=VERSION, record=name, sha256=sha(path), research_only=True)
    load_record(v2.REGISTRY, pointer)
    if v2.three.read(v2.ACTIVE) != previous:
        raise ValueError('INDEPENDENT_ACTIVE_CHANGED_DURING_REGISTRATION')
    save(v2.REGISTRY, v2.ACTIVE.name, pointer)


def run(register=False):
    from .current_independent_monitor import load_record
    from .weather_v2_execution_study import WINDOWS, verify_base

    previous = v2.three.read(v2.ACTIVE)
    active, _, _ = load_record(v2.REGISTRY, previous)
    if register and active['id'] == VERSION:
        folder = Path(active['ledger']).parents[1]
        print('ALREADY_REGISTERED ' + str(folder), flush=True)
        return folder
    if active['id'] not in (v2.engine.VERSION, VERSION):
        raise ValueError('INDEPENDENT_V3_BASELINE_INVALID')

    verify_hashes(REFERENCE)
    expected = v2.three.read(SOURCE / 'results.json')
    expected_ledger = v2.three.read(SOURCE / 'accounts/base60.json')['ledger']
    bundle = load_bundle()
    scenarios = {}
    for scenario in v2.base.SCENARIOS:
        inputs = scenario_inputs(bundle, scenario)
        book = fixed_replay(bundle, inputs)
        stats = {name: v2.mix.measure(book['ledger'], *window) for name, window in WINDOWS.items()}
        for name, values in stats.items():
            reference = expected[scenario]['base60']['metrics'][name]
            assert all(math.isclose(value, reference[k], rel_tol=1e-11, abs_tol=1e-12)
                       if isinstance(value, float) else value == reference[k] for k, value in values.items())
        if scenario == 'main':
            error = verify_base(book['ledger'], expected_ledger)
            main_book = book
            snapshot = {**v2.terminal_state(bundle, inputs, book), 'strategy_id': VERSION, 'parameters': PARAMETERS}
        scenarios[scenario] = stats
        print(scenario + ' complete', flush=True)

    evidence_inputs = {**bundle['hashes'], **REFERENCE, str(Path(__file__)): sha(__file__)}
    verify_hashes(evidence_inputs)
    folder = v2.three.ROOT / 'research' / ('weather_independent_v3_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=evidence_inputs, start=bundle['start'], end=bundle['end'],
        strategy_id=VERSION, parameters=PARAMETERS, reference_ledger_max_abs_error=error))
    save(folder, 'results.json', dict(scenarios=scenarios))
    save(folder, 'state.json', snapshot)
    save(folder, 'accounts/fixed.json', main_book)
    lines = ['# 半导体晴雨独立时机 v3', '',
             f"回放 {bundle['start']} 至 {bundle['end']}，共 {len(main_book['ledger']):,} 个交易日。",
             '空腿／长腿资本 60%／40%，每腿三等分，沿用独立时机 v2 的开盘再平衡和双腿风控。', '',
             '| 情景 | 年化 | 最大收盘回撤 | Calmar |', '|---|---:|---:|---:|']
    for scenario, stats in scenarios.items():
        full = stats['full']
        lines.append(f"| {scenario} | {full['cagr']:.2%} | {full['drawdown']:.2%} | {full['calmar']:.3f} |")
    lines += ['', f'60/40 参考账本逐日复核最大绝对差 {error:.3g}。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    if register:
        activate(folder, previous)
    print('COMPLETE ' + str(folder), flush=True)
    return folder


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--register', action='store_true')
    run(parser.parse_args().register)
