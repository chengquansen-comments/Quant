"""Reproduce and freeze the selected JM5 research candidate and its validation protocol."""
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from tools.soxs_template.backtest_catalog import catalog_lock
from . import jm4
from . import jm4_decline_guard as decline
from . import jm4_decline_guard_audit as audit
from . import jm4_decline_guard_sensitivity as sensitivity
from . import jm4_left_exit as left
from . import jm4_left_exit_robustness as episodes
from .jm4_decline_guard import BTC, ETH, SOL, anchors, bollinger, hourly, prior, sizing, top_exit


ID, NAME, VERSION = 'jm5', 'JM5', '1.0.0'
TITLE = 'JM5 左侧背离与相对弱势限仓'
ROOT = jm4.ROOT
SOURCE = audit.SOURCE
CASE = audit.PICK
LEFT_SOURCE = left.ROOT / '20261127T035958_935567Z'
AUDIT_SOURCE = decline.ROOT / 'audit_20261127T043305_555753Z'
REGISTRATION = ROOT / 'research_champions' / f'{NAME}.json'
VALIDATION = REGISTRATION.with_name(f'{NAME}-validation.json')
VALIDATION_START = dt.datetime(2026, 11, 27, 20, tzinfo=UTC)
MIN_VALIDATION_DAYS, MIN_VALIDATION_EPISODES = 90, 3
SOURCE_DIGESTS = {
    SOURCE: '0688c1ae5219f3bf63312c323bd99e5b8cc4f65649da9cf29613d42a0e0d79b3',
    LEFT_SOURCE: '72a7128e4b2423e1b008bced428c162d2fa8d2d12c4e6ab1165186b13e2d3a64',
    AUDIT_SOURCE: '0f2a48aac964ad5480286b29c66069df7d81e23014ff2f5dea2ec256b76f4a14',
}
CAP, RECOVERY = .5, 2
RELATIVE = {ETH: .03, SOL: .05}
FLOOR_SIGNAL = top_exit.timing.Params(30, 55, 1, 0.)
LEFT_CASE = left.Case('rsi', (ETH, SOL), 2., 0.)


def plans(base, cycle, daily, btc):
    floor = {day for day in base if cycle[day]['reason'] == 'floor'}
    normal = {day for day in base if cycle[day]['target'] == 'normal'} - floor
    caps = {}
    for symbol, bars in daily.items():
        decisions = {day: {'cycle': 'normal' if day in floor and row[symbol] > 0 else 'cash'}
                     for day, row in base.items()}
        flags = left.reversal.features(bars)
        days, _ = top_exit.timing.active_dates(decisions, flags, 'high', FLOOR_SIGNAL)
        caps[symbol] = dict.fromkeys(days, 0.)
    floor_plan = top_exit.apply_caps(base, caps)
    divergence = {s: episodes.rsi_readings(bars, left.THRESHOLDS[s].divergence) for s, bars in daily.items()}
    left_plan, _ = left.build_targets(floor_plan, normal, divergence, LEFT_CASE)
    prices = {s: {day: close for day, close, *_ in bars} for s, bars in daily.items()}
    prices[BTC] = btc
    weights = CAP * prior.WEIGHT
    for s in prior.SYMBOLS:
        allowed = {day for day in normal if left_plan[day][s] > weights}
        flags = sensitivity.relative_readings(prices, s, RELATIVE[s])
        dates = decline.trend_limits(flags, allowed, 'relative', RECOVERY)
        caps[s] = dict.fromkeys(dates, weights)
    return floor_plan, left_plan, top_exit.apply_caps(left_plan, caps)


def read_verified(folder, evidence):
    filename = folder / 'results.json'
    digest = SOURCE_DIGESTS[folder]
    if prior.sha(filename) != digest:
        raise ValueError(f'Frozen research result changed: {folder}')
    evidence[filename.relative_to(ROOT).as_posix()] = digest
    result = json.loads(filename.read_bytes())
    for name in ('protocol.json', 'targets.json'):
        path = folder / name
        digest = result['evidence_sha256'][name]
        if prior.sha(path) != digest:
            raise ValueError(f'Frozen research evidence changed: {path}')
        evidence[path.relative_to(ROOT).as_posix()] = digest
    return result


def calmar_by_cost(evaluation, key):
    return {c: evaluation['full'][c][key]['metrics']['calmar'] for c in decline.COSTS}


def strongest_spans(base, target, base_accounts, new_accounts):
    stages = episodes.changed_episodes(base, target)
    contributions = {}
    for c in decline.COSTS:
        before, after = [{r['date']: r['nav'] for r in row[c]['ledger']} for row in (base_accounts, new_accounts)]
        def impact(stage):
            first = stage[0]
            final = (dt.date.fromisoformat(stage[-1]) + dt.timedelta(days=1)).isoformat()
            if first not in before or final not in before:
                return -math.inf
            return math.log(after[final] / after[first]) - math.log(before[final] / before[first])
        strongest = tuple(max(stages, key=impact))
        contributions[c] = strongest
    return contributions


def verify_replay():
    parent = jm4.verify_replay()
    if canonical(parent) != jm4.REGISTRATION.read_bytes():
        raise ValueError('JM4 registration differs from its replay')
    evidence = {}
    source, left_result, audit_result = [read_verified(folder, evidence) for folder in SOURCE_DIGESTS]
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    audit_protocol = json.loads((AUDIT_SOURCE / 'protocol.json').read_bytes())
    code = audit_protocol['code_sha256']
    for name, digest in code.items():
        if prior.sha(Path(__file__).with_name(name)) != digest:
            raise ValueError(f'Frozen research implementation changed: {name}')
    if protocol['refinement_parameters'][CASE][:5] != [CAP, CAP, RELATIVE[ETH], RELATIVE[SOL], RECOVERY]:
        raise ValueError('Declared JM5 parameters differ from source')
    if prior.sha(prior.btc.SPOT) != protocol['btc_spot_sha256']:
        raise ValueError('Frozen BTC tape changed')
    four, funding = prior.inputs.load_market()
    markets, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Frozen market evidence changed')
    tape = list(anchors.tape(json.loads(prior.btc.SPOT.read_bytes())))
    cycle = anchors.cycle_with_line(tape, anchors.levels(tape)[sizing.QUANTILE])
    btc = {d.isoformat(): close for d, _, close, *_ in tape}
    daily = {s: list(bollinger.daily_bars(s, bars)) for s, bars in four.items()}
    base = json.loads((jm4.SOURCE / 'target_weights.json').read_bytes())[jm4.CASE]
    floor_plan, left_plan, target = plans(base, cycle, daily, btc)
    earlier = json.loads((LEFT_SOURCE / 'targets.json').read_bytes())
    chosen = json.loads((SOURCE / 'targets.json').read_bytes())
    if (floor_plan != earlier['floor_next_cash'] or left_plan != earlier[decline.BASE]
            or target != chosen[CASE] or target != json.loads((AUDIT_SOURCE / 'targets.json').read_bytes())[CASE]):
        raise ValueError('JM5 daily targets do not reproduce')
    cutoff = protocol['windows']['since2024'][0][:10]
    prefixed = plans({d: row for d, row in base.items() if d < cutoff}, cycle,
                     {s: [row for row in bars if row[0] < cutoff] for s, bars in daily.items()},
                     {d: close for d, close in btc.items() if d < cutoff})
    if prefixed != tuple({d: row for d, row in plan.items() if d < cutoff} for plan in (floor_plan, left_plan, target)):
        raise ValueError('JM5 uses future bars in the prefix')

    settings = dict(seed=protocol['seed_usdt'], fee=protocol['fee'], maintenance=protocol['maintenance'],
                    drift=protocol['drift'], drop=protocol['joint_hourly_drop'], **hourly.daily_anchors(four))
    metrics, new_accounts, base_accounts = {}, {}, {}
    for label, dates in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, dates)
        bars = {s: [row for row in rows if start <= row[0] < end] for s, rows in markets.items()}
        metrics[label] = {}
        for c, slip in protocol['slippage'].items():
            account, _ = hourly.book.replay(bars, target, slip, **settings)
            encoded = canonical(account)
            name = f'{label}_{c}_{CASE}.json'
            for folder, comparison in ((SOURCE, source), (AUDIT_SOURCE, audit_result)):
                path = folder / name
                digest = comparison['evidence_sha256'][name]
                if hashlib.sha256(encoded).hexdigest() != digest or path.read_bytes() != encoded:
                    raise ValueError(f'JM5 ledger differs from research evidence: {path}')
                evidence[path.relative_to(ROOT).as_posix()] = digest
            summary = hourly.four_hour.risk_metrics(account, start, end)
            if summary['status'] != 'complete' or summary['metrics'] != source['evaluation'][label][c][CASE]['metrics']:
                raise ValueError(f'JM5 metrics differ from archive: {label}/{c}')
            metrics[label][c] = summary
            if label == 'full':
                new_accounts[c] = account
                base_accounts[c] = json.loads((jm4.SOURCE / f'full_{c}_{jm4.CASE}.json').read_bytes())
    baseline = {c: row['metrics']['calmar'] for c, row in parent['metrics']['full'].items()}
    benefit = {c: row['metrics']['calmar'] - baseline[c] for c, row in metrics['full'].items()}
    if min(benefit.values()) < left.SCORE_GATE:
        raise ValueError('JM5 does not meet the full-window Calmar threshold')
    start, end = map(bollinger.to_stamp, protocol['windows']['full'])
    bars = {s: [row for row in rows if start <= row[0] < end] for s, rows in markets.items()}
    restored = {}
    for stages in dict.fromkeys(strongest_spans(base, target, base_accounts, new_accounts).values()):
        restored_target = {**target, **{day: base[day] for day in stages}}
        restored[f'{stages[0]} to {stages[-1]}'] = {}
        for c, slip in protocol['slippage'].items():
            account, _ = hourly.book.replay(bars, restored_target, slip, **settings)
            row = hourly.four_hour.risk_metrics(account, start, end)
            restored[f'{stages[0]} to {stages[-1]}'][c] = row.get('metrics', {}).get('calmar')

    neighbors = {'relative_4_6': calmar_by_cost(source['evaluation'], 'relative_half'),
                 'relative_5_7': calmar_by_cost(source['evaluation'], 'relative_5_7'),
                 'relative_2_4': calmar_by_cost(audit_result['evaluation'], 'relative_2_4')}
    tested = all(v is not None and v > baseline[c] for row in [*neighbors.values(), *restored.values()]
                 for c, v in row.items())
    left_reference = calmar_by_cost(left_result['evaluation'], decline.BASE)
    relative_restore = calmar_by_cost(audit_result['evaluation'], 'restore_best_main')
    params = {
        'parent_id': jm4.ID, 'parent_parameter_sha256': parent['parameter_sha256'],
        'daily_close_utc': '20:00', 'weight_each': prior.WEIGHT,
        'floor_exit': {'adx_below': FLOOR_SIGNAL.adx, 'rsi_above': FLOOR_SIGNAL.rsi,
                       'confirmation_days': FLOOR_SIGNAL.days, 'cap_per_leg': FLOOR_SIGNAL.leverage},
        'left_exit': {'minimum_gearing': LEFT_CASE.minimum, 'cap_per_leg': LEFT_CASE.cap,
                      'lookback_for_high_days': left.HIGH_DAYS, 'near_high_ratio': left.NEAR,
                      'mean_days': 20, 'reference_day_lags': [30, 5], 'reference_rsi_minimum': left.PRIOR_RSI,
                      'rsi_differences': {s: left.THRESHOLDS[s].divergence for s in prior.SYMBOLS},
                      'maximum_days': left.HOLD,
                      'release_rally': {s: left.THRESHOLDS[s].continuation for s in prior.SYMBOLS}},
        'weakness_cap': {'cap_per_leg': CAP, 'recovery_days': RECOVERY, 'ema_days': {s: decline.EMA[s] for s in prior.SYMBOLS},
                         'relative_days': {s: decline.RELATIVE[s][0] for s in prior.SYMBOLS}, 'relative_drop': RELATIVE},
    }
    return {
        'id': ID, 'name': NAME, 'version': VERSION, 'title': TITLE, 'research_only': True,
        'status': 'USER_SELECTED_RESEARCH_CANDIDATE', 'selected_date': VALIDATION_START.date().isoformat(),
        'source_run': SOURCE.relative_to(ROOT).as_posix(), 'source_case': CASE, 'entry_point': 'tools.market.jm5',
        'parameters': params, 'parameter_sha256': hashlib.sha256(canonical(params)).hexdigest(),
        'parent_registration_sha256': prior.sha(jm4.REGISTRATION), 'evidence': evidence,
        'code_sha256': {**code, Path(__file__).name: prior.sha(__file__)},
        'windows': protocol['windows'], 'slippage': protocol['slippage'], 'seed_usdt': protocol['seed_usdt'],
        'fee': protocol['fee'], 'maintenance': protocol['maintenance'], 'drift': protocol['drift'],
        'joint_hourly_drop': protocol['joint_hourly_drop'], 'metrics': metrics,
        'acceptance': {'historical_calmar': 'pass', 'minimum_delta': left.SCORE_GATE, 'full_calmar_delta': benefit,
                       'replay': 'pass', 'robustness': 'pass_tested' if tested else 'fail',
                       'neighbors_against_jm4': neighbors, 'restored_against_jm4': restored,
                       'left_reference_calmar': left_reference, 'largest_weakness_episode_removed_calmar': relative_restore,
                       'relative_layer_robustness': 'pass' if all(relative_restore[c] > left_reference[c]
                                                                  for c in decline.COSTS) else 'fail',
                       'independent_validation': 'pending'},
    }


def validation_protocol(record):
    earliest = VALIDATION_START + dt.timedelta(days=MIN_VALIDATION_DAYS)
    return {
        'candidate_id': ID, 'candidate_version': VERSION, 'candidate_parameter_sha256': record['parameter_sha256'],
        'baseline_id': jm4.ID, 'baseline_registration_sha256': record['parent_registration_sha256'],
        'start_utc': VALIDATION_START.isoformat(), 'earliest_end_utc': earliest.isoformat(),
        'minimum_calendar_days': MIN_VALIDATION_DAYS, 'minimum_completed_episodes': MIN_VALIDATION_EPISODES,
        'end_rule': 'first shared daily close meeting both minimums',
        'episode_rule': 'consecutive daily targets differing from JM4, begun on or after the start and completed by the end',
        'score_rule': 'strictly higher daily close Calmar in both costs, complete accounts and no margin event',
        'visibility': 'frozen historical warmup, then completed daily and hourly bars visible at execution',
        'starting_positions': 'flat', 'funding': 'actual exchange settlements',
        **{k: record[k] for k in ('slippage', 'seed_usdt', 'fee', 'maintenance', 'drift', 'joint_hourly_drop')},
        'status': 'PREREGISTERED',
    }


def register():
    result = verify_replay()
    protocol = canonical(validation_protocol(result))
    result['validation_protocol'] = VALIDATION.relative_to(ROOT).as_posix()
    result['validation_protocol_sha256'] = hashlib.sha256(protocol).hexdigest()
    record = canonical(result)
    REGISTRATION.parent.mkdir(parents=True, exist_ok=True)
    with catalog_lock(REGISTRATION.parent):
        for path, data in ((VALIDATION, protocol), (REGISTRATION, record)):
            if path.exists() and path.read_bytes() != data:
                raise ValueError(f'{path.name} already has a different frozen record')
        if not VALIDATION.exists():
            if dt.datetime.now(UTC) >= VALIDATION_START:
                raise ValueError('The independent validation start must follow preregistration')
            atomic_write(VALIDATION, protocol)
        if not REGISTRATION.exists():
            atomic_write(REGISTRATION, record)
    return REGISTRATION


if __name__ == '__main__':
    print(register())
