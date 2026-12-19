"""Reproduce and register the user-selected JM2 hourly protection replay."""
import hashlib
import json
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from tools.soxs_template.backtest_catalog import catalog_lock
from . import eth_sol_hourly_guard as hourly
from . import jm1


ID = 'jm2'
NAME = 'JM2'
VERSION = '1.0.0'
ROOT = jm1.ROOT
SOURCE = hourly.ROOT / '20261126T224524_253739Z'
CASE = 'shock_1h_5'
REGISTRATION = ROOT / 'research_champions' / f'{NAME}.json'
PARAMETERS = {
    'parent_id': 'jm1',
    'leg_attack_leverage': 3.,
    'signal_hours': 1,
    'joint_minimum_hourly_drop': .05,
    'reduce_to_gross_leverage': 2.2,
    'minimum_protection_hours': 24,
    'restore_clock_utc': '20:00',
    'daily_price_basis': 'JM1 frozen opening trade and closing mark',
}
SOURCE_HASHES = {
    'protocol.json': '594e6cc56c83135792ec581d4128c28ecd5e98ae1fc1685707480f66898ba8d2',
    'results.json': 'a40386104a21f4437dc1175ebc90ec1450eea55b9f8cf12b941df4d68dffb43b',
    'cross_frequency_differences.json': '3720bf91e057cad465c662c8b1bca39f83fe5d3897435e8d259dc1800ebc3107',
    f'full_main_{CASE}_anchored.json': 'e67baa4207a5690a2ceeda7b24ffa7a19597bf279cea338f9a89edfb81d24fe5',
    f'full_main_{CASE}_anchored_protection.json': 'e2187cd5a0c89a65705f97db299d7a07e26b688e05c4837112dc36a06a5b2f09',
    f'full_stress_{CASE}_anchored.json': '2d7589dfb19b558dbee66f845003215fc41f46070b1a0b0ff7a8229cd5de5b2d',
    f'full_stress_{CASE}_anchored_protection.json': '322ad0f0707bc42269e1607fd6d99fcdc4f4da2087679a966fd10853e65b2d8c',
    f'since2024_main_{CASE}_anchored.json': 'a0391f08072cb187f7f3fa7adb4c26d7731c3d12357d91e53f9c1de53d67db0b',
    f'since2024_main_{CASE}_anchored_protection.json': 'b50161f06ae674c528f8056b4dbb9a7b375e289670828ac938176be207f1a460',
    f'since2024_stress_{CASE}_anchored.json': 'f6debbc9dfc76de9f1cbaf221ec0c333de0b0e48d9ba567190544848ec46298d',
    f'since2024_stress_{CASE}_anchored_protection.json': '144e4ffc6b129f5ed509a3fc826ae24b29013274c9a1f5bd78879cf51b3ce917',
}


def verify_replay():
    parent = jm1.verify_replay()
    if canonical(parent) != jm1.REGISTRATION.read_bytes():
        raise ValueError('JM1 parent registration differs from its frozen replay')
    prior = hourly.prior
    for name, digest in SOURCE_HASHES.items():
        if prior.sha(SOURCE / name) != digest:
            raise ValueError(f'Frozen JM2 evidence changed: {name}')
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    results = json.loads((SOURCE / 'results.json').read_bytes())
    params = {**PARAMETERS, 'parent_parameter_sha256': parent['parameter_sha256']}
    drop = params['joint_minimum_hourly_drop']
    if ([drop, False] != protocol['hourly_parameters'][CASE]
            or params['reduce_to_gross_leverage'] != protocol['emergency_cap']
            or params['minimum_protection_hours'] != protocol['hold_hours']
            or protocol['jm1_evidence'] != parent['evidence']):
        raise ValueError('JM2 parameters differ from the selected source')
    code = protocol['code_sha256']
    for name, digest in code.items():
        if prior.sha(Path(__file__).with_name(name)) != digest:
            raise ValueError(f'Frozen JM2 source code changed: {name}')
    four_hour, funding_evidence = prior.inputs.load_market()
    markets, hourly_evidence, differences = hourly.inputs.load_markets(four_hour)
    if (funding_evidence != protocol['funding_input_sha256']
            or hourly_evidence != protocol['hourly_input_sha256']
            or canonical(differences) != (SOURCE / 'cross_frequency_differences.json').read_bytes()):
        raise ValueError('JM2 market evidence differs from its frozen source')
    targets = json.loads((jm1.SOURCE / 'targets.json').read_bytes())[jm1.CASE]
    daily_anchors = hourly.daily_anchors(four_hour)

    metrics, native = {}, {}
    for label, (left, right) in protocol['windows'].items():
        start, end = map(hourly.four_hour.bollinger.to_stamp, (left, right))
        window = {s: [r for r in rows if start <= r[0] < end] for s, rows in markets.items()}
        metrics[label], native[label] = {}, {}
        for cost, slip in protocol['slippage'].items():
            account, protection = hourly.book.replay(
                window, targets, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                maintenance=protocol['maintenance'], drift=protocol['drift'], drop=drop,
                audit_start=hourly.AUDIT_START, audit_stop=hourly.AUDIT_END, **daily_anchors)
            for suffix, replayed in (('', account), ('_protection', protection)):
                filename = f'{label}_{cost}_{CASE}_anchored{suffix}.json'
                if hashlib.sha256(canonical(replayed)).hexdigest() != SOURCE_HASHES[filename]:
                    raise ValueError(f'JM2 replay failed to reproduce {filename}')
            expected = results['evaluation'][label][cost][CASE]
            computed = hourly.four_hour.risk_metrics(account, start, end)
            if any(expected[k] != v for k, v in computed.items()):
                raise ValueError(f'JM2 metrics differ from source in {label}/{cost}')
            metrics[label][cost] = expected
            native[label][cost] = results['native'][label][cost][CASE]
    return {
        'id': ID, 'name': NAME, 'version': VERSION, 'title': 'JM2 小时急跌保护',
        'research_only': True, 'status': 'USER_SELECTED_RESEARCH_CHAMPION', 'selected_date': '2026-11-27',
        'source_run': SOURCE.relative_to(ROOT).as_posix(), 'source_case': CASE,
        'parameters': params, 'parameter_sha256': hashlib.sha256(canonical(params)).hexdigest(),
        'parent_registration_sha256': prior.sha(jm1.REGISTRATION), 'entry_point': 'tools.market.jm2',
        'windows': protocol['windows'], 'slippage': protocol['slippage'],
        'seed_usdt': protocol['seed_usdt'], 'fee': protocol['fee'], 'maintenance': protocol['maintenance'],
        'code_sha256': {**code, Path(__file__).name: prior.sha(__file__)},
        'evidence': {(SOURCE / name).relative_to(ROOT).as_posix(): digest for name, digest in SOURCE_HASHES.items()},
        'metrics': metrics, 'native_sensitivity': native, 'crash_event': {
            cost: cases[CASE] for cost, cases in results['crash_event'].items()},
    }


def register():
    record = canonical(verify_replay())
    REGISTRATION.parent.mkdir(parents=True, exist_ok=True)
    with catalog_lock(REGISTRATION.parent):
        if REGISTRATION.exists():
            if REGISTRATION.read_bytes() != record:
                raise ValueError(f'{NAME} already has a different frozen registration')
        else:
            atomic_write(REGISTRATION, record)
    return REGISTRATION


if __name__ == '__main__':
    print(register())
