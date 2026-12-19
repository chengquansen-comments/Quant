"""Freeze JM7 v1.1 with the selected supplemental intraday reduction."""
import datetime as dt
import hashlib
import json
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from tools.soxs_template.backtest_catalog import catalog_lock
from . import jm7
from . import jm7_full_drawdown_intraday as intraday
from .jm7_full_drawdown import hourly_risk
from .jm7 import CORE, COSTS, ROOT, hourly, jm6, prior, three


ID, NAME, VERSION = jm7.ID, jm7.NAME, '1.1.0'
TITLE = 'JM7 单腿破位与盘中双跌保护'
REGISTRATION = jm7.REGISTRATION.with_name(f'{NAME}-v{VERSION}.json')
VALIDATION = REGISTRATION.with_name(f'{NAME}-v{VERSION}-validation.json')
ACTIVE = REGISTRATION.with_name('active_jm7.json')
SOURCE = intraday.study.ROOT / 'intraday_20261127T113207_140027Z'
SOURCE_SHA = '9a3958b9f032ab90340c1fb5d43d194104e6559824c17402a472607d5a629177'
PARENT_SHA = 'a6d0a214f306e283ac4dd79dbdc9dec9ef9b6a1d821812830f1eba6505f34a4e'
CASE, PARENT = intraday.FOCUS, intraday.BASE
RULE = hourly_risk.Rule('joint', .055, 1.2, 6, 2.5)
VALIDATION_START = dt.datetime(2026, 11, 27, 20, tzinfo=UTC)


def verify_replay():
    if prior.sha(jm7.REGISTRATION) != PARENT_SHA or prior.sha(SOURCE / 'results.json') != SOURCE_SHA:
        raise ValueError('Frozen parent registration or selected research changed')
    parent = json.loads(jm7.REGISTRATION.read_bytes())
    if prior.sha(jm7.VALIDATION) != parent['validation_protocol_sha256']:
        raise ValueError('Previous JM7 validation protocol changed')
    archive = json.loads((SOURCE / 'results.json').read_bytes())
    evidence = {(SOURCE / 'results.json').relative_to(ROOT).as_posix(): SOURCE_SHA,
                jm7.REGISTRATION.relative_to(ROOT).as_posix(): PARENT_SHA,
                jm7.VALIDATION.relative_to(ROOT).as_posix(): parent['validation_protocol_sha256']}
    for n in ('protocol.json', 'candidate.json', 'events.json'):
        file = SOURCE / n
        digest = archive['evidence_sha256'][n]
        if prior.sha(file) != digest:
            raise ValueError(f'Frozen research evidence changed: {n}')
        evidence[file.relative_to(ROOT).as_posix()] = digest
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    if any(prior.sha(Path(__file__).with_name(n)) != h for n, h in protocol['code_sha256'].items()):
        raise ValueError('Archived implementation changed')
    candidate = json.loads((SOURCE / 'candidate.json').read_bytes())
    if (candidate['profile'] != CASE or candidate['parameters'] != RULE._asdict()
            or protocol['intraday_conditions'][CASE] != RULE._asdict()
            or candidate['new_order_at_daily_rebalance']
            or protocol['jm7_registration_sha256'] != PARENT_SHA or protocol['windows'] != parent['windows']):
        raise ValueError('JM7 v1.1 parameters differ from selected research')
    target_path = jm7.SOURCE / 'targets.json'
    key = target_path.relative_to(ROOT).as_posix()
    if prior.sha(target_path) != parent['evidence'][key]:
        raise ValueError('Frozen JM7 daily targets changed')
    evidence[key] = parent['evidence'][key]
    targets = json.loads(target_path.read_bytes())[jm7.CASE]
    four, funding = prior.inputs.load_market()
    markets, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('Frozen hourly candles or funding changed')
    options = dict(seed=protocol['seed_usdt'], fee=protocol['fee'], maintenance=protocol['maintenance'],
                   drift=protocol['drift'], drop=protocol['joint_hourly_drop'], **hourly.daily_anchors(four))
    engine = intraday.make_replay(RULE)
    delayed = intraday.make_replay(RULE._replace(delay=1))
    removal = intraday.make_replay(RULE, archive['omitted_dates'])
    metrics, delayed_metrics, audit, fills = {}, {}, {}, {}
    core_start = jm6.bollinger.to_stamp(protocol['windows'][CORE][0])

    def assert_frozen(account, label, c, n):
        fname = f'{label}_{c}_{n}.json'
        path = SOURCE / fname
        payload = canonical(account)
        digest = archive['evidence_sha256'][fname]
        if account['status'] != 'complete' or hashlib.sha256(payload).hexdigest() != digest or payload != path.read_bytes():
            raise ValueError(f'Frozen account differs: {fname}')
        evidence[path.relative_to(ROOT).as_posix()] = digest
        return payload

    for w, dates in protocol['windows'].items():
        start, stop = map(jm6.bollinger.to_stamp, dates)
        rows = {s: [r for r in points if start <= r[0] < stop] for s, points in markets.items()}
        metrics[w], fills[w] = {}, {}
        for c, slip in protocol['slippage'].items():
            original, _ = hourly.book.replay(rows, targets, slip, **options)
            old = assert_frozen(original, w, c, PARENT)
            account, trace = engine(rows, targets, slip, **options)
            data = assert_frozen(account, w, c, CASE)
            risk_hours = [r for r in trace['alerts'] if 'research_hour_cut' in r['reasons'] and r['fills']]
            if any(r['execution_timestamp'] % prior.book.DAY == prior.book.OFFSET for r in risk_hours):
                raise ValueError('A new intraday order was generated during a daily rebalance')
            fills[w][c] = [dt.datetime.fromtimestamp(r['execution_timestamp'] / 1000, UTC).isoformat() for r in risk_hours]
            metrics[w][c] = three.shared.account_stats(account, start, stop)
            if w != 'full':
                if data != old:
                    raise ValueError(f'Previously identical post-2022 account changed: {w}/{c}')
                continue
            shortened = {s: [r for r in rows_s if r[0] < core_start] for s, rows_s in rows.items()}
            prefix, _ = engine(shortened, targets, slip, **options)
            earlier_fills = [r for r in account['fills'] if r['timestamp'] < core_start]
            earlier_ledger = [r for r in account['ledger'] if r['date'] <= protocol['windows'][CORE][0][:10]]
            if prefix['fills'] != earlier_fills or prefix['ledger'] != earlier_ledger:
                raise ValueError('Intraday replay changes before the 2022 boundary when later bars are added')
            later, _ = delayed(rows, targets, slip, **options)
            assert_frozen(later, w, c, 'intraday_delay1')
            delayed_metrics[c] = three.shared.account_stats(later, start, stop)
            restored, _ = removal(rows, targets, slip, **options)
            if assert_frozen(restored, 'audit', c, 'omit_early') != old:
                raise ValueError('Largest-contribution restoration differs from v1.0.0')
            audit[c] = three.shared.account_stats(restored, start, stop)
    full_gains = {c: metrics['full'][c]['metrics']['calmar'] - parent['metrics']['full'][c]['metrics']['calmar'] for c in COSTS}
    historical = min(full_gains.values()) >= jm7.MIN_GAIN
    parameters = dict(parent_id=ID, parent_version=parent['version'], parent_parameter_sha256=parent['parameter_sha256'],
                      additional_hourly_guard=RULE._asdict(), new_order_at_daily_rebalance=False,
                      expiry_recovery='first normal daily rebalance after protection expires')
    return {
        'id': ID, 'name': NAME, 'version': VERSION, 'title': TITLE, 'research_only': True,
        'status': 'USER_SELECTED_RESEARCH_CANDIDATE', 'selected_date': VALIDATION_START.date().isoformat(),
        'source_run': SOURCE.relative_to(ROOT).as_posix(), 'source_case': CASE, 'entry_point': 'tools.market.jm7_v1_1',
        'parameters': parameters, 'parameter_sha256': hashlib.sha256(canonical(parameters)).hexdigest(),
        'parent_registration_sha256': PARENT_SHA, 'metrics': metrics, 'evidence': evidence,
        'extra_hourly_execution_times': fills,
        **{k: protocol[k] for k in ('windows', 'slippage', 'seed_usdt', 'fee', 'maintenance', 'drift', 'joint_hourly_drop')},
        'code_sha256': {**protocol['code_sha256'], Path(__file__).name: prior.sha(__file__)},
        'acceptance': {'historical_calmar': 'pass' if historical else 'fail', 'minimum_delta': jm7.MIN_GAIN,
                       'full_delta_against_v1_0': full_gains, 'replay': 'pass', 'episode_robustness': 'fail',
                       'restored_dates': archive['omitted_dates'], 'restored_full': audit,
                       'delayed_one_hour_full': delayed_metrics, 'independent_validation': 'pending',
                       'formal_promotion': 'blocked_episode_robustness'},
    }


def validation_protocol(record):
    return {
        'status': 'PREREGISTERED', 'candidate_id': ID, 'candidate_version': VERSION,
        'candidate_parameter_sha256': record['parameter_sha256'], 'baseline_id': ID, 'baseline_version': '1.0.0',
        'baseline_registration_sha256': PARENT_SHA,
        'start_utc': VALIDATION_START.isoformat(), 'minimum_calendar_days': jm7.MIN_DAYS,
        'earliest_end_utc': (VALIDATION_START + dt.timedelta(days=jm7.MIN_DAYS)).isoformat(),
        'minimum_completed_episodes': jm7.MIN_STAGES,
        'end_rule': 'first common daily close meeting both minimums',
        'episode_rule': 'executed additional hourly protection resulting in reduced positions, begun on or after start and completed',
        'score_rule': 'both daily-close Calmar readings above JM7 v1.0.0, accounts complete and no margin event',
        'starting_positions': 'flat', 'funding': 'actual exchange settlements',
        'market_visibility': 'only completed market bars; pre-start history for warmup',
        **{k: record[k] for k in ('slippage', 'seed_usdt', 'fee', 'maintenance', 'drift', 'joint_hourly_drop')},
    }


def load_active():
    pointer = json.loads(ACTIVE.read_bytes())
    if (pointer['id'], pointer['version'], pointer['record']) != (ID, VERSION, REGISTRATION.name):
        raise ValueError('The JM7 active research pointer refers to another version')
    if prior.sha(REGISTRATION) != pointer['sha256']:
        raise ValueError('Active JM7 record changed')
    return json.loads(REGISTRATION.read_bytes())


def register():
    record = verify_replay()
    validation = canonical(validation_protocol(record))
    record['validation_protocol'] = VALIDATION.relative_to(ROOT).as_posix()
    record['validation_protocol_sha256'] = hashlib.sha256(validation).hexdigest()
    payload = canonical(record)
    pointer = canonical(dict(id=ID, version=VERSION, record=REGISTRATION.name, research_only=True,
                             sha256=hashlib.sha256(payload).hexdigest()))
    REGISTRATION.parent.mkdir(parents=True, exist_ok=True)
    with catalog_lock(REGISTRATION.parent):
        for target, data in ((VALIDATION, validation), (REGISTRATION, payload), (ACTIVE, pointer)):
            if target.exists() and target.read_bytes() != data:
                raise ValueError(f'{target.name} already refers to a different frozen registration')
        if not VALIDATION.exists():
            if dt.datetime.now(UTC) >= VALIDATION_START:
                raise ValueError('Preregistration must precede the validation window')
            atomic_write(VALIDATION, validation)
        if not REGISTRATION.exists():
            atomic_write(REGISTRATION, payload)
        if not ACTIVE.exists():
            atomic_write(ACTIVE, pointer)
        load_active()
    return REGISTRATION


if __name__ == '__main__':
    print(register())
