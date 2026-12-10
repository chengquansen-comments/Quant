"""Reproduce and freeze the selected JM6 cash overlay and its validation protocol."""
import datetime as dt
import hashlib
import json
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from tools.soxs_template.backtest_catalog import catalog_lock
from . import jm5_semiconductor_top_2022 as core
from .jm5_semiconductor_top import BASE, BTC, COSTS, anchors, bollinger, hourly, jm5, prior, three


ID, NAME, VERSION = 'jm6', 'JM6', '1.0.0'
TITLE = 'JM6 多币共振高位清仓'
ROOT = jm5.ROOT
REGISTRATION = ROOT / 'research_champions' / f'{NAME}.json'
VALIDATION = REGISTRATION.with_name(f'{NAME}-validation.json')
SOURCE = core.ROOT / '20261127T082112_249400Z'
NEIGHBORS = core.ROOT / 'neighbors_20261127T082338_165212Z'
INTEGRATED = core.study.SOURCE
CASE = 'high210_max20'
VALIDATION_START = dt.datetime(2026, 11, 27, 20, tzinfo=UTC)
MIN_DAYS, MIN_STAGES = 90, 3
PARAMETERS = core.study.Case('both', high_days=210, volume=1.5, recovery_ma=20, max_days=20)
SOURCE_DIGESTS = {
    SOURCE: '1e2aa01115cf5e7e52b5e49571ff7ac5d4340a281d4e6831557930c5da32c441',
    NEIGHBORS: '4c802f1a061b9e95880851e0068eeaa1274b672867d55d8a11f1139aaeda0577',
    INTEGRATED: 'd60902ce64c7f348feade755f798f3e055207702492c3649a67c0573028bc33e',
}


def read_run(folder, evidence):
    result_file = folder / 'results.json'
    if prior.sha(result_file) != SOURCE_DIGESTS[folder]:
        raise ValueError(f'Frozen JM6 research result changed: {folder.name}')
    evidence[result_file.relative_to(ROOT).as_posix()] = SOURCE_DIGESTS[folder]
    result = json.loads(result_file.read_bytes())
    for n in ('protocol.json', 'targets.json', 'candidate.json', 'selection.json', 'events.json', 'states.json'):
        if n not in result['evidence_sha256']:
            continue
        path = folder / n
        digest = result['evidence_sha256'][n]
        if prior.sha(path) != digest:
            raise ValueError(f'Frozen research evidence changed: {path}')
        evidence[path.relative_to(ROOT).as_posix()] = digest
    protocol = json.loads((folder / 'protocol.json').read_bytes())
    if any(prior.sha(Path(__file__).with_name(n)) != h for n, h in protocol['code_sha256'].items()):
        raise ValueError(f'Archived implementation changed: {folder.name}')
    return protocol, result


def apply_exit(base, states, ohlcv):
    study = core.study
    signals = {s: study.features(rows, PARAMETERS.high_days) for s, rows in ohlcv.items()}
    flags, _ = study.warnings(ohlcv[BTC], {PARAMETERS.high_days: signals}, PARAMETERS)
    return study.protect(base, states, signals, flags, PARAMETERS)


def verify_replay():
    evidence = {}
    protocol, chosen = read_run(SOURCE, evidence)
    neighbors_protocol, neighbors = read_run(NEIGHBORS, evidence)
    base_protocol, _ = read_run(INTEGRATED, evidence)
    parent = json.loads(jm5.REGISTRATION.read_bytes())
    parent_sha = prior.sha(jm5.REGISTRATION)
    if parent_sha != base_protocol['baseline_registration_sha256']:
        raise ValueError('Registered JM5 differs from the research baseline')
    source_params = json.loads((SOURCE / 'candidate.json').read_bytes())
    if source_params['profile'] != CASE or source_params['parameters'] != PARAMETERS._asdict() or source_params['score_window'] != core.CORE:
        raise ValueError('JM6 parameters or scoring window differ from the selected run')
    latest = json.loads((INTEGRATED / 'candidate.json').read_bytes())
    archived = json.loads((SOURCE / 'targets.json').read_bytes())
    integrated = core.study.integrated
    if prior.sha(prior.btc.SPOT) != protocol['btc_spot_sha256']:
        raise ValueError('Frozen BTC history changed')
    four, funding = prior.inputs.load_market()
    hourly_bars, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Frozen ETH/SOL evidence changed')
    tape = list(anchors.tape(json.loads(prior.btc.SPOT.read_bytes())))
    daily = {s: list(bollinger.daily_bars(s, rows)) for s, rows in four.items()}
    ohlcv = core.study.signal_inputs(tape, four)
    settings = integrated.bear.Case(**latest['parameters']['bear'])
    shared = latest['merged_regime_parameters']
    pi_on = latest['parameters']['pi_enabled']
    base_days = tuple(archived[BASE])
    mother, states = integrated.build_targets(tape, base_days, daily, shared, settings, pi_on)
    targets, episodes = apply_exit(mother, states, ohlcv)
    selected_events = json.loads((SOURCE / 'events.json').read_bytes())[CASE]
    if (mother != archived[BASE] or targets != archived[CASE] or list(selected_events) != episodes
            or any(row[s] > mother[d][s] for d, row in targets.items() for s in core.study.SYMBOLS)):
        raise ValueError('JM6 targets or protection events differ from the selected account')
    cutoff = core.CORE_START[:10]
    prefix_tape = [r for r in tape if r[0].isoformat() < cutoff]
    prefix_daily = {s: [r for r in rows if r[0] < cutoff] for s, rows in daily.items()}
    prefix_ohlcv = {s: {d: value for d, value in rows.items() if d < cutoff} for s, rows in ohlcv.items()}
    prefix_base, prefix_states = integrated.build_targets(prefix_tape, tuple(d for d in base_days if d < cutoff),
                                                           prefix_daily, shared, settings, pi_on)
    if apply_exit(prefix_base, prefix_states, prefix_ohlcv)[0] != {d: row for d, row in targets.items() if d < cutoff}:
        raise ValueError('JM6 target prefix changes with later candles')
    options = dict(seed=protocol['seed_usdt'], fee=protocol['fee'], maintenance=protocol['maintenance'],
                   drift=protocol['drift'], drop=protocol['joint_hourly_drop'], **hourly.daily_anchors(four))
    metrics, ablations = {}, {}
    for window, dates in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, dates)
        series = {s: [row for row in rows if start <= row[0] < end] for s, rows in hourly_bars.items()}
        accounts = {BASE: {}, CASE: {}}
        metrics[window] = {}
        for c, slip in protocol['slippage'].items():
            for name, plan in ((BASE, mother), (CASE, targets)):
                account, _ = hourly.book.replay(series, plan, slip, **options)
                name_on_disk = f'{window}_{c}_{name}.json'
                path = SOURCE / name_on_disk
                digest = chosen['evidence_sha256'][name_on_disk]
                encoded = canonical(account)
                if account['status'] != 'complete' or hashlib.sha256(encoded).hexdigest() != digest or encoded != path.read_bytes():
                    raise ValueError(f'Historical account failed to reproduce: {name_on_disk}')
                evidence[path.relative_to(ROOT).as_posix()] = digest
                accounts[name][c] = account
                if name == CASE:
                    stats = three.shared.account_stats(account, start, end)
                    if stats != chosen['evaluation'][window][c][CASE]:
                        raise ValueError(f'Archived score differs: {name_on_disk}')
                    metrics[window][c] = stats
        if window in ('full', core.CORE):
            active = {d: row for d, row in mother.items() if dates[0][:10] <= d < dates[1][:10]}
            stages = jm5.strongest_spans(active, {d: targets[d] for d in active}, accounts[BASE], accounts[CASE])
            ablations[window] = []
            for stage in dict.fromkeys(stages.values()):
                plan = {**targets, **{d: mother[d] for d in stage}}
                values = {}
                for c, slip in protocol['slippage'].items():
                    account, _ = hourly.book.replay(series, plan, slip, **options)
                    stats = three.shared.account_stats(account, start, end)
                    values[c] = {'calmar': stats.get('metrics', {}).get('calmar'),
                                 'account_sha256': hashlib.sha256(canonical(account)).hexdigest()}
                ablations[window].append(dict(first=stage[0], last=stage[-1], scores=values))
    formal = {c: metrics['full'][c]['metrics']['calmar'] - parent['metrics']['full'][c]['metrics']['calmar'] for c in COSTS}
    latest_delta = {w: {c: metrics[w][c]['metrics']['calmar'] -
                            chosen['evaluation'][w][c][BASE]['metrics']['calmar'] for c in COSTS} for w in metrics}
    if min(formal.values()) < .1 or min(latest_delta['full'].values()) < .1:
        raise ValueError('JM6 does not meet the historical Calmar threshold')
    neighbor_scores = {n: {w: {c: row[c][n]['metrics']['calmar'] for c in COSTS}
                           for w, row in neighbors['evaluation'].items()}
                       for n in neighbors_protocol['adjacent_parameters'] if n != 'center'}
    stable = all(v is not None and v > chosen['evaluation'][w][c][BASE]['metrics']['calmar']
                 for scores in neighbor_scores.values() for w, row in scores.items() for c, v in row.items())
    stable = stable and all(row['scores'][c]['calmar'] is not None and
                            row['scores'][c]['calmar'] > chosen['evaluation'][w][c][BASE]['metrics']['calmar']
                            for w, rows in ablations.items() for row in rows for c in COSTS)
    parameters = {
        'parent_id': jm5.ID, 'integrated_parameter_sha256': latest['parameter_sha256'],
        'integrated': latest['parameters'], 'merged_regime_parameters': shared,
        'cash_overlay': PARAMETERS._asdict(), 'signal_scope': core.study.HOLD_REGIMES,
        'new_high_max_age_days': core.study.MAX_AGE, 'volume_high_days': core.study.HIGH_DAYS,
        'high_zone_floor': core.study.NEAR_HIGH, 'volume_average_days': core.study.VOLUME_DAYS,
        'recovery_confirmations': core.study.MIN_CONFIRM, 'daily_clock_utc': '20:00', 'each_leg_budget': prior.WEIGHT,
    }
    return {
        'id': ID, 'name': NAME, 'version': VERSION, 'title': TITLE, 'research_only': True,
        'status': 'USER_SELECTED_RESEARCH_CANDIDATE', 'selected_date': VALIDATION_START.date().isoformat(),
        'source_run': SOURCE.relative_to(ROOT).as_posix(), 'source_case': CASE, 'selection_window': core.CORE,
        'integrated_run': INTEGRATED.relative_to(ROOT).as_posix(), 'entry_point': 'tools.market.jm6',
        'parameters': parameters, 'parameter_sha256': hashlib.sha256(canonical(parameters)).hexdigest(),
        'parent_registration_sha256': parent_sha, 'metrics': metrics, 'annual_core': chosen['annual'][CASE],
        'evidence': evidence, 'core_stages': sum(d >= cutoff for d in episodes),
        'code_sha256': {**protocol['code_sha256'], **neighbors_protocol['code_sha256'], Path(__file__).name: prior.sha(__file__)},
        **{k: protocol[k] for k in ('windows', 'slippage', 'seed_usdt', 'fee', 'maintenance', 'drift', 'joint_hourly_drop')},
        'acceptance': {'historical_calmar': 'pass', 'minimum_delta': .10,
                       'full_delta_against_registered_jm5': formal, 'delta_against_integrated': latest_delta,
                       'replay': 'pass', 'robustness': 'pass_tested' if stable else 'fail',
                       'tested_neighbors': neighbor_scores, 'restored_stages': ablations, 'independent_validation': 'pending'},
    }


def validation_protocol(record):
    return {
        'status': 'PREREGISTERED', 'candidate_id': ID, 'candidate_version': VERSION,
        'candidate_parameter_sha256': record['parameter_sha256'], 'baseline_id': jm5.ID,
        'baseline_registration_sha256': record['parent_registration_sha256'],
        'diagnostic_baseline': {'run': record['integrated_run'],
                                'parameter_sha256': record['parameters']['integrated_parameter_sha256']},
        'start_utc': VALIDATION_START.isoformat(), 'earliest_end_utc': (VALIDATION_START + dt.timedelta(days=MIN_DAYS)).isoformat(),
        'minimum_calendar_days': MIN_DAYS, 'minimum_completed_episodes': MIN_STAGES,
        'end_rule': 'first common daily close meeting both minimums',
        'episode_rule': 'continuous days the combination exit changes the integrated target, start on or after validation start and completed',
        'score_rule': 'both daily-close Calmar readings above registered JM5, complete accounts without a margin event',
        'visibility': 'completed daily and hourly observations, historical data only for causal warmup before start',
        'starting_positions': 'flat', 'funding': 'actual exchange settlements',
        **{k: record[k] for k in ('slippage', 'seed_usdt', 'fee', 'maintenance', 'drift', 'joint_hourly_drop')},
    }


def register():
    record = verify_replay()
    protocol = canonical(validation_protocol(record))
    record['validation_protocol'] = VALIDATION.relative_to(ROOT).as_posix()
    record['validation_protocol_sha256'] = hashlib.sha256(protocol).hexdigest()
    encoded = canonical(record)
    REGISTRATION.parent.mkdir(parents=True, exist_ok=True)
    with catalog_lock(REGISTRATION.parent):
        for path, payload in ((VALIDATION, protocol), (REGISTRATION, encoded)):
            if path.exists() and path.read_bytes() != payload:
                raise ValueError(f'{path.name} already contains a different record')
        if not VALIDATION.exists():
            if dt.datetime.now(UTC) >= VALIDATION_START:
                raise ValueError('Preregistration must precede the validation window')
            atomic_write(VALIDATION, protocol)
        if not REGISTRATION.exists():
            atomic_write(REGISTRATION, encoded)
    return REGISTRATION


if __name__ == '__main__':
    print(register())
