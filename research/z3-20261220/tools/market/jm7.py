"""Freeze the selected normal-regime, five-day single-leg reduction on JM6."""
import datetime as dt
import hashlib
import json
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from tools.soxs_template.backtest_catalog import catalog_lock
from . import jm6_v7 as study
from .jm6_v7 import CORE, COSTS, SYMBOLS, hourly, jm5, jm6, prior, three


ID, NAME, VERSION = 'jm7', 'JM7', '1.0.0'
TITLE = 'JM7 牛市常规单腿破位限仓'
ROOT = jm6.ROOT
REGISTRATION = ROOT / 'research_champions' / f'{NAME}.json'
VALIDATION = REGISTRATION.with_name(f'{NAME}-validation.json')
SOURCE = study.ROOT / 'refine_20261127T103121_188841Z'
SOURCE_SHA = 'ba276d868959190f49c6206bb13622607c3960152a6d7d354f0fcab0234b6a04'
CASE, PARENT = 'normal_only', 'jm6'
VALIDATION_START = dt.datetime(2026, 11, 27, 20, tzinfo=UTC)
MIN_DAYS, MIN_STAGES, MIN_GAIN = 90, 3, .10
CUTS = {jm5.ETH: study.Cut(.88, 1.15, .5, 5), jm5.SOL: study.Cut(.86, 1.15, .5, 5)}


def apply_cut(base, states, daily):
    normal = {d: 'normal' if states[d] == 'normal' else 'out' for d in base}
    legs, events = {}, {}
    for s, rule in CUTS.items():
        weights = {d: row[s] for d, row in base.items()}
        legs[s], events[s] = study.cap_breaks(weights, normal, study.break_features(daily[s]), rule)
    return {d: {s: legs[s][d] for s in SYMBOLS} for d in base}, events


def verify_replay():
    result_file = SOURCE / 'results.json'
    if prior.sha(result_file) != SOURCE_SHA:
        raise ValueError('Frozen JM7 study changed')
    archived = json.loads(result_file.read_bytes())
    evidence = {result_file.relative_to(ROOT).as_posix(): SOURCE_SHA}
    for n in ('protocol.json', 'targets.json'):
        p = SOURCE / n
        digest = archived['evidence_sha256'][n]
        if prior.sha(p) != digest:
            raise ValueError(f'Frozen JM7 evidence changed: {n}')
        evidence[p.relative_to(ROOT).as_posix()] = digest
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    if any(prior.sha(Path(__file__).with_name(n)) != h for n, h in protocol['code_sha256'].items()):
        raise ValueError('Frozen research implementation changed')
    params = {s: p._asdict() for s, p in CUTS.items()}
    if protocol['refinement_parameters']['reference_cuts'] != params or CASE not in protocol['refinement_parameters']['cases']:
        raise ValueError('JM7 cut parameters differ from the selected research')
    parent = json.loads(jm6.REGISTRATION.read_bytes())
    parent_sha = prior.sha(jm6.REGISTRATION)
    if parent_sha != protocol['jm6_registration_sha256'] or parent['windows'] != protocol['windows']:
        raise ValueError('Frozen JM6 baseline differs')
    if prior.sha(prior.btc.SPOT) != protocol['btc_spot_sha256']:
        raise ValueError('Frozen BTC data changed')
    latest_state = jm6.INTEGRATED / 'states.json'
    parent_targets = jm6.SOURCE / 'targets.json'
    for p in (latest_state, parent_targets):
        key = p.relative_to(ROOT).as_posix()
        digest = parent['evidence'][key]
        if prior.sha(p) != digest:
            raise ValueError(f'Frozen parent evidence changed: {key}')
        evidence[key] = digest
    states = json.loads(latest_state.read_bytes())['integrated']
    base = json.loads(parent_targets.read_bytes())[jm6.CASE]
    old_targets = json.loads((SOURCE / 'targets.json').read_bytes())
    if base != old_targets[PARENT]:
        raise ValueError('Parent weights differ from the experiment')
    four, funding = prior.inputs.load_market()
    markets, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Frozen ETH/SOL history changed')
    daily = {s: list(jm6.bollinger.daily_bars(s, rows)) for s, rows in four.items()}
    targets, events = apply_cut(base, states, daily)
    if (targets != old_targets[CASE] or
            any(row[s] > base[d][s] for d, row in targets.items() for s in SYMBOLS) or
            any(row != base[d] for d, row in targets.items() if states[d] != 'normal')):
        raise ValueError('JM7 changes a target outside the selected reductions')
    cutoff = protocol['windows'][CORE][0][:10]
    prefix_base = {d: row for d, row in base.items() if d < cutoff}
    prefix_daily = {s: [row for row in rows if row[0] < cutoff] for s, rows in daily.items()}
    if apply_cut(prefix_base, states, prefix_daily)[0] != {d: targets[d] for d in prefix_base}:
        raise ValueError('JM7 prefix readings change when later bars are read')
    kwargs = dict(seed=protocol['seed_usdt'], fee=protocol['fee'], maintenance=protocol['maintenance'],
                  drift=protocol['drift'], drop=protocol['joint_hourly_drop'], **hourly.daily_anchors(four))
    metrics, test_statistics = {}, {}
    for w, dates in protocol['windows'].items():
        start, stop = map(jm6.bollinger.to_stamp, dates)
        bars = {s: [r for r in rows if start <= r[0] < stop] for s, rows in markets.items()}
        metrics[w], accounts = {}, {PARENT: {}, CASE: {}}
        for c, slip in protocol['slippage'].items():
            for n, plan in ((PARENT, base), (CASE, targets)):
                account, _ = hourly.book.replay(bars, plan, slip, **kwargs)
                payload = canonical(account)
                name = f'{w}_{c}_{n}.json'
                path = SOURCE / name
                digest = archived['evidence_sha256'][name]
                if account['status'] != 'complete' or hashlib.sha256(payload).hexdigest() != digest or path.read_bytes() != payload:
                    raise ValueError(f'Historical JM7 account differs: {name}')
                evidence[path.relative_to(ROOT).as_posix()] = digest
                accounts[n][c] = account
                if n == CASE:
                    row = three.shared.account_stats(account, start, stop)
                    if row != archived['evaluation'][w][c][n]:
                        raise ValueError(f'Archived risk metrics changed: {name}')
                    metrics[w][c] = row
        if w in ('full', CORE):
            active = {d: row for d, row in base.items() if dates[0][:10] <= d < dates[1][:10]}
            spans = jm5.strongest_spans(active, {d: targets[d] for d in active}, accounts[PARENT], accounts[CASE])
            test_statistics[w] = []
            for stage in dict.fromkeys(spans.values()):
                restored = {**targets, **{d: base[d] for d in stage}}
                scores = {}
                for c, slip in protocol['slippage'].items():
                    account, _ = hourly.book.replay(bars, restored, slip, **kwargs)
                    stats = three.shared.account_stats(account, start, stop)
                    scores[c] = dict(calmar=stats.get('metrics', {}).get('calmar'),
                                     account_sha256=hashlib.sha256(canonical(account)).hexdigest())
                test_statistics[w].append(dict(first=stage[0], last=stage[-1], scores=scores))
    differences = {w: {c: row[c]['metrics']['calmar'] - parent['metrics'][w][c]['metrics']['calmar'] for c in COSTS}
                   for w, row in metrics.items()}
    historical_pass = min(differences['full'].values()) >= MIN_GAIN
    parameters = dict(cuts=params, parent_id=jm6.ID, parent_parameter_sha256=parent['parameter_sha256'],
                      scope='normal', daily_clock_utc='20:00', each_leg_budget=prior.WEIGHT,
                      lowest_close_days=5, mean_days=10, high_days=20, turnover_days=20,
                      z_days=10, z_below=-1., minimum_z_drop=.15, release='close above rising ten-day mean')
    return {
        'id': ID, 'name': NAME, 'version': VERSION, 'title': TITLE, 'research_only': True,
        'status': 'USER_SELECTED_RESEARCH_CANDIDATE', 'selected_date': VALIDATION_START.date().isoformat(),
        'source_run': SOURCE.relative_to(ROOT).as_posix(), 'source_case': CASE, 'entry_point': 'tools.market.jm7',
        'parameters': parameters, 'parameter_sha256': hashlib.sha256(canonical(parameters)).hexdigest(),
        'parent_registration_sha256': parent_sha, 'metrics': metrics, 'evidence': evidence,
        'events_by_leg': {s: [d for d in ds if d >= cutoff] for s, ds in events.items()},
        'code_sha256': {**protocol['code_sha256'], Path(__file__).name: prior.sha(__file__)},
        **{k: protocol[k] for k in ('windows', 'slippage', 'seed_usdt', 'fee', 'maintenance', 'drift', 'joint_hourly_drop')},
        'acceptance': {'historical_calmar': 'pass' if historical_pass else 'fail', 'minimum_delta': MIN_GAIN,
                       'calmar_delta_against_jm6': differences, 'replay': 'pass',
                       'restored_stages': test_statistics, 'independent_validation': 'pending',
                       'formal_promotion': 'pending_validation' if historical_pass else 'blocked_historical_calmar'},
    }


def validation_protocol(record):
    return {
        'status': 'PREREGISTERED', 'purpose': 'prospective verification of the frozen research candidate',
        'candidate_id': ID, 'candidate_version': VERSION, 'candidate_parameter_sha256': record['parameter_sha256'],
        'baseline_id': jm6.ID, 'baseline_registration_sha256': record['parent_registration_sha256'],
        'historical_acceptance': record['acceptance']['historical_calmar'],
        'start_utc': VALIDATION_START.isoformat(), 'earliest_end_utc': (VALIDATION_START + dt.timedelta(days=MIN_DAYS)).isoformat(),
        'minimum_calendar_days': MIN_DAYS, 'minimum_completed_episodes': MIN_STAGES,
        'end_rule': 'first common daily close meeting both minimums',
        'episode_rule': 'continuous changed targets from normal-regime cuts, begun on or after start and completed',
        'score_rule': 'both Calmar readings above JM6 with complete accounts and no margin event',
        'visibility': 'completed bars, historical inputs only for causal warmup',
        'starting_positions': 'flat', 'funding': 'actual exchange settlements',
        **{k: record[k] for k in ('slippage', 'seed_usdt', 'fee', 'maintenance', 'drift', 'joint_hourly_drop')},
    }


def register():
    record = verify_replay()
    protocol = canonical(validation_protocol(record))
    record['validation_protocol'] = VALIDATION.relative_to(ROOT).as_posix()
    record['validation_protocol_sha256'] = hashlib.sha256(protocol).hexdigest()
    payload = canonical(record)
    REGISTRATION.parent.mkdir(parents=True, exist_ok=True)
    with catalog_lock(REGISTRATION.parent):
        for p, contents in ((VALIDATION, protocol), (REGISTRATION, payload)):
            if p.exists() and p.read_bytes() != contents:
                raise ValueError(f'{p.name} already contains a different frozen record')
        if not VALIDATION.exists():
            if dt.datetime.now(UTC) >= VALIDATION_START:
                raise ValueError('Preregistration must precede the validation window')
            atomic_write(VALIDATION, protocol)
        if not REGISTRATION.exists():
            atomic_write(REGISTRATION, payload)
    return REGISTRATION


if __name__ == '__main__':
    print(register())
