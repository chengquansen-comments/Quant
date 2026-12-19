"""Reproduce and register the frozen JM1 research strategy."""
import hashlib
import json
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from tools.soxs_template.backtest_catalog import catalog_lock
from . import eth_sol_bollinger as bollinger
from . import eth_sol_cycle_roll as prior


ID = 'jm1'
NAME = 'JM1'
VERSION = '1.0.0'
ROOT = prior.ROOT.parent
SOURCE = bollinger.ROOT / '20261126T164937_489190Z'
CASE = '20日-2σ-expansion-confirmed'
REGISTRATION = ROOT / 'research_champions' / f'{NAME}.json'
PARAMETERS = {
    'symbols': ('ETHUSDT', 'SOLUSDT'),
    'weight_per_leg': .5,
    'cycle_source': 'floor_reentry_weight_10pp',
    'cycle_signal_symbol': 'BTCUSDT',
    'close_utc': '20:00',
    'bollinger_days': 20,
    'entry_stddevs': 2.,
    'confirmation': 'expansion',
    'volume_days': 20,
    'volume_minimum_ratio': 1.2,
    'ema_days': (12, 26),
    'exit_stddevs': 0.,
    'sizing': 'confirmed',
    'gears': {'cash': 0., 'spot': 1., 'standby': 1.4, 'attack': 3.},
    'drift': .10,
}
SOURCE_HASHES = {
    'protocol.json': 'fb926a52b459cd7a676c56aaf396ae0d6735896e9595ebcd5320c15360bf9b46',
    'results.json': '712457d427b74dde372af851d473f15eeeb6d5bf9bda7288ee0d6cd1aba6dd62',
    'targets.json': 'd9b39cc7291223ea0f9dd70227fc10c555529666112993c8f6ad79a98af96955',
    f'full_main_{CASE}.json': 'b04f8fb0868ab3c63971cd4b99310a51b5c2e49823d32fbc975db7ae29f69a48',
    f'full_stress_{CASE}.json': 'c25a5cb5b142d02847abf0a5d5abeef51d619451facd27b46977ad61b8de790c',
    f'since2024_main_{CASE}.json': '65beb9ec2a383764b3d947c38d70a3c095c0a1cc96fea55e75acf9c9a1083e72',
    f'since2024_stress_{CASE}.json': 'd4cca658383ff7ac815168bdd757945dba555bd7615031069f7b38cd511b82ee',
}


def verify_replay():
    for name, digest in SOURCE_HASHES.items():
        if prior.sha(SOURCE / name) != digest:
            raise ValueError(f'Frozen JM1 evidence changed: {name}')
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    results = json.loads((SOURCE / 'results.json').read_bytes())
    if results['selection']['picks']['训练综合首选'] != CASE:
        raise ValueError('Unexpected case in the source selection')
    params = PARAMETERS
    for key in ('cycle_source', 'drift', 'weight_per_leg'):
        if params[key] != protocol[key]:
            raise ValueError(f'JM1 parameter differs from source: {key}')
    fixed_case = [params[k] for k in ('bollinger_days', 'entry_stddevs', 'confirmation', 'sizing')]
    if (list(params['symbols']) != protocol['symbols']
            or params['gears']['standby'] != protocol['cycle_reference_gears']['normal']
            or [params['gears'][key] for key in ('cash', 'spot')]
            != [protocol['cycle_reference_gears'][key] for key in ('cash', 'spot')]
            or fixed_case != protocol['grid'][CASE]):
        raise ValueError('JM1 instrument, leverage or signal calibration differs from source')
    code = protocol['code_sha256']
    for name, digest in code.items():
        if prior.sha(Path(__file__).with_name(name)) != digest:
            raise ValueError(f'Frozen JM1 source code changed: {name}')
    markets, evidence = prior.inputs.load_market()
    btc_input = prior.btc.SPOT
    if evidence != protocol['evidence'] or prior.sha(btc_input) != protocol['btc_spot_sha256']:
        raise ValueError('JM1 market data differs from source')
    daily = list(prior.btc.spot.bars(json.loads(btc_input.read_bytes())))
    window, base, decisions, first, end = prior.prepare(markets, prior.signals.cycle(daily))
    if [prior.utc_time(first), prior.utc_time(end)] != protocol['windows']['full']:
        raise ValueError('JM1 window differs from source')
    values = {s: bollinger.features(bollinger.daily_bars(s, rows), params['bollinger_days'])
              for s, rows in markets.items()}
    targets = bollinger.make_targets(decisions, base['cycle_reference'], values, *fixed_case[1:])
    if targets != json.loads((SOURCE / 'targets.json').read_bytes())[CASE]:
        raise ValueError('JM1 daily targets failed to reproduce')

    metrics = {}
    for label, (left, _) in protocol['windows'].items():
        start = bollinger.to_stamp(left)
        rows = {s: [r for r in series if r[0] >= start] for s, series in window.items()}
        metrics[label] = {}
        for cost, slip in protocol['slippage'].items():
            account = prior.book.replay(rows, targets, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                                        maintenance=protocol['maintenance'], drift=params['drift'])
            expected = SOURCE_HASHES[f'{label}_{cost}_{CASE}.json']
            result = prior.summary(account, start, end)
            if (hashlib.sha256(canonical(account)).hexdigest() != expected
                    or result != results['evaluation'][label][cost][CASE]):
                raise ValueError(f'JM1 ledger or metrics differ from source in {label}/{cost}')
            metrics[label][cost] = result
    return {
        'id': ID, 'name': NAME, 'version': VERSION,
        'title': 'JM1 园园周期布林带组合',
        'research_only': True, 'status': 'USER_SELECTED_RESEARCH_CHAMPION', 'selected_date': '2026-11-27',
        'source_run': SOURCE.relative_to(ROOT).as_posix(), 'source_case': CASE,
        'parameters': params, 'parameter_sha256': hashlib.sha256(canonical(params)).hexdigest(),
        'windows': protocol['windows'], 'slippage': protocol['slippage'],
        'seed_usdt': protocol['seed_usdt'], 'fee': protocol['fee'], 'maintenance': protocol['maintenance'],
        'entry_point': 'tools.market.jm1',
        'code_sha256': {**code, Path(__file__).name: prior.sha(__file__)},
        'evidence': {(SOURCE / name).relative_to(ROOT).as_posix(): digest for name, digest in SOURCE_HASHES.items()},
        'metrics': metrics,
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
