"""Selected two-close QQQ regime for the independent V2 and V3 research books."""
import argparse
import datetime as dt
import hashlib
from pathlib import Path
from types import SimpleNamespace

from tools.data_center.storage import UTC, canonical
from . import weather_independent_v2_study as v2, weather_independent_v3_study as v3
from .outer_research_study import save, sha


POINTERS = {name: v2.REGISTRY / f'active_independent_confirm2_{name}.json'
            for name in ('v2', 'v3')}
CONFIRMATION_CLOSES = 2
REGIME_BAND = .01


def confirmation_signals(bundle, sessions):
    days, signals = bundle['days'], bundle['signals']
    closes = [bundle['market']['QQQ'][d]['close'] for d in days]
    bull = True
    above = below = 0
    result = {}
    for i in range(199, len(days)):
        day = days[i]
        gap = closes[i] / (sum(closes[i - 199:i + 1]) / 200) - 1
        above = above + 1 if gap > REGIME_BAND else 0
        below = below + 1 if gap < -REGIME_BAND else 0
        previous = bull
        if above >= sessions:
            bull = True
        elif below >= sessions:
            bull = False
        if day in signals:
            result[day] = {s: {**row, 'bull': bull, 'flip': bull != previous}
                           for s, row in signals[day].items()}
    assert list(result) == list(signals)
    return result


def apply_confirmation(bundle):
    return {**bundle, 'signals': confirmation_signals(bundle, CONFIRMATION_CLOSES)}


def load_bundle():
    return apply_confirmation(v2.load_bundle())


VERSIONS = {
    name: SimpleNamespace(VERSION=f'{parent}-qqq-confirm2',
        PARAMETERS={**study.PARAMETERS, 'qqq_regime_confirmation_closes': CONFIRMATION_CLOSES,
                    'qqq_regime_band': REGIME_BAND},
        load_bundle=load_bundle, scenario_inputs=study.scenario_inputs, fixed_replay=study.fixed_replay)
    for name, parent, study in (('v2', v2.engine.VERSION, v2), ('v3', v3.VERSION, v3))
}


def run(select=False):
    from .current_independent_monitor import load_record

    parents = {}
    for name, path in (('v2', v3.PREVIOUS), ('v3', v2.ACTIVE)):
        record, _, record_path = load_record(path.parent, v2.three.read(path))
        assert VERSIONS[name].VERSION == record['id'] + '-qqq-confirm2'
        parents[name] = (record, record_path)

    original = v2.load_bundle()
    assert confirmation_signals(original, 1) == original['signals']
    bundle = apply_confirmation(original)
    first = next(d for d in bundle['sample'] if bundle['signals'][d] != original['signals'][d])
    first_index = bundle['days'].index(first)
    prefix = {**original, 'days': bundle['days'][:first_index + 1],
              'signals': {d: rows for d, rows in original['signals'].items() if d <= first}}
    assert confirmation_signals(prefix, 2) == {d: bundle['signals'][d] for d in prefix['signals']}
    windows = dict(full=(bundle['start'], bundle['end']), since2024=('2024-01-01', bundle['end']))
    results = {name: {} for name in VERSIONS}
    main_books = {}
    for scenario in v2.base.SCENARIOS:
        old = v2.scenario_inputs(original, scenario)
        new = v2.scenario_inputs(bundle, scenario)
        assert all(old[k] == new[k] for k in ('short', 'status', 'blocked', 'deploy'))
        for name, version in VERSIONS.items():
            baseline = version.fixed_replay(original, old)
            book = version.fixed_replay(bundle, new)
            assert [r for r in baseline['ledger'] if r['date'] <= first] == [
                r for r in book['ledger'] if r['date'] <= first]
            results[name][scenario] = {label: v2.mix.measure(book['ledger'], *dates)
                                       for label, dates in windows.items()}
            if scenario == 'main':
                assert baseline['ledger'] == v2.three.read(Path(parents[name][0]['ledger']))['ledger']
                snapshot = v2.terminal_state(bundle, new, book)
                main_books[name] = book, {**snapshot, 'strategy_id': version.VERSION,
                                          'parameters': version.PARAMETERS}
        print(scenario, 'complete', flush=True)

    folder = v2.three.ROOT / 'research' / dt.datetime.now(UTC).strftime('weather_qqq_confirm2_%Y%m%dT%H%M%S_%fZ')
    pointers = {}
    for name, version in VERSIONS.items():
        book, snapshot = main_books[name]
        output = folder / name
        save(output, 'state.json', snapshot)
        save(output, 'ledger.json', book)
        save(output, 'results.json', results[name])
        record_path = v2.REGISTRY / f'{version.VERSION}_{folder.name.removeprefix("weather_qqq_confirm2_")}.json'
        record = dict(id=version.VERSION, parent_id=parents[name][0]['id'], research_only=True,
            parameters=version.PARAMETERS, parameter_sha256=hashlib.sha256(canonical(version.PARAMETERS)).hexdigest(),
            inputs={**bundle['hashes'], str(Path(__file__)): sha(__file__),
                    str(parents[name][1]): sha(parents[name][1])},
            evidence={str(p): sha(p) for p in (output / 'state.json', output / 'ledger.json', output / 'results.json')},
            snapshot=str(output / 'state.json'), ledger=str(output / 'ledger.json'),
            from_date=bundle['start'], through_date=bundle['end'], scenarios=results[name])
        save(record_path.parent, record_path.name, record)
        pointer = dict(id=version.VERSION, record=record_path.name, sha256=sha(record_path), research_only=True)
        load_record(record_path.parent, pointer)
        pointers[name] = pointer
    if select:
        for name, path in POINTERS.items():
            save(path.parent, path.name, pointers[name])
    print('COMPLETE', folder, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--select', action='store_true')
    run(parser.parse_args().select)
