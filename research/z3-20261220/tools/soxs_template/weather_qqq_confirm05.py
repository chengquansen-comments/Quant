"""Promote the two-close, 0.5% QQQ band on the independent V2/V3 research books."""
import argparse
import datetime as dt
import hashlib
from pathlib import Path
from types import FunctionType, SimpleNamespace

from tools.data_center.storage import UTC, canonical
from . import weather_qqq_confirm2 as previous
from .outer_research_study import save, sha


v2 = previous.v2
REGIME_BAND = .005
ACTIVE = v2.REGISTRY / 'active_independent_champions.json'
REFERENCE = v2.three.ROOT / 'research/weather_qqq_confirm2_sensitivity_20261112T131657_880975Z/results.json'
_signal = previous.confirmation_signals
confirmation_signals = FunctionType(_signal.__code__, {**_signal.__globals__, 'REGIME_BAND': REGIME_BAND})


def load_bundle():
    bundle = v2.load_bundle()
    return {**bundle, 'signals': confirmation_signals(bundle, previous.CONFIRMATION_CLOSES)}


VERSIONS = {
    name: SimpleNamespace(**{**vars(parent), 'VERSION': parent.VERSION + '-band05', 'load_bundle': load_bundle,
                             'PARAMETERS': {**parent.PARAMETERS, 'qqq_regime_band': REGIME_BAND}})
    for name, parent in previous.VERSIONS.items()
}


def run(select=False):
    from .current_independent_monitor import load_active, load_record

    parents = {name: load_active(path, version=previous.VERSIONS[name].VERSION)
               for name, path in previous.POINTERS.items()}
    reference = v2.three.read(REFERENCE)
    assert reference['cases']['band05']['qqq_regime_band'] == REGIME_BAND
    bundle = load_bundle()
    windows = {name: reference['windows'][name] for name in ('full', 'since2024')}
    assert tuple(windows['full']) == (bundle['start'], bundle['end'])
    results = {name: {} for name in VERSIONS}
    main = {}
    for scenario in v2.base.SCENARIOS:
        inputs = v2.scenario_inputs(bundle, scenario)
        for name, version in VERSIONS.items():
            book = version.fixed_replay(bundle, inputs)
            metrics = {label: v2.mix.measure(book['ledger'], *dates) for label, dates in windows.items()}
            expected = reference['results'][scenario][name]['band05']['metrics']
            assert all(stats == expected[label] for label, stats in metrics.items())
            results[name][scenario] = metrics
            if scenario == 'main':
                state = v2.terminal_state(bundle, inputs, book)
                main[name] = book, {**state, 'strategy_id': version.VERSION, 'parameters': version.PARAMETERS}
        print(scenario, 'complete', flush=True)

    stamp = dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    folder = v2.three.ROOT / 'research' / ('weather_qqq_confirm05_' + stamp)
    selections = {}
    for name, version in VERSIONS.items():
        parent, _, parent_path = parents[name]
        book, state = main[name]
        output = folder / name
        save(output, 'state.json', state)
        save(output, 'ledger.json', book)
        save(output, 'results.json', results[name])
        record_path = v2.REGISTRY / f'{version.VERSION}_{stamp}.json'
        record = dict(id=version.VERSION, parent_id=parent['id'], research_only=True,
            status='USER_SELECTED_RESEARCH_CHAMPION' if select else 'RESEARCH_CANDIDATE',
            parameters=version.PARAMETERS, parameter_sha256=hashlib.sha256(canonical(version.PARAMETERS)).hexdigest(),
            inputs={**bundle['hashes'], str(Path(__file__)): sha(__file__), str(REFERENCE): sha(REFERENCE),
                    str(parent_path): sha(parent_path), str(Path(previous.__file__)): sha(previous.__file__)},
            evidence={str(p): sha(p) for p in (output / 'state.json', output / 'ledger.json', output / 'results.json')},
            snapshot=str(output / 'state.json'), ledger=str(output / 'ledger.json'),
            from_date=bundle['start'], through_date=bundle['end'], scenarios=results[name])
        save(record_path.parent, record_path.name, record)
        pointer = dict(id=version.VERSION, record=record_path.name, sha256=sha(record_path), research_only=True)
        load_record(record_path.parent, pointer)
        selections[name] = pointer
    if select:
        save(ACTIVE.parent, ACTIVE.name, selections)
    print('COMPLETE', folder, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--select', action='store_true')
    run(parser.parse_args().select)
