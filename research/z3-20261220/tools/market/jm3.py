"""Reproduce and register the user-selected JM3 research candidate."""
import hashlib
import json
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from tools.soxs_template.backtest_catalog import catalog_lock
from . import eth_sol_bollinger as bollinger
from . import eth_sol_cycle_roll as prior
from . import eth_sol_hourly_guard as hourly
from . import jm1
from . import jm2
from . import jm2_drawdown as drawdown
from . import jm2_sol_exposure as study


ID = 'jm3'
NAME = 'JM3'
VERSION = '1.0.0'
ROOT = jm2.ROOT
SOURCE = study.ROOT / '20261127T004419_072741Z'
CASE = 'atr1'
EARLIER = study.SOURCE
REGISTRATION = ROOT / 'research_champions' / f'{NAME}.json'
PARAMETERS = {
    'parent_id': 'jm2',
    'protect_symbol': 'SOLUSDT',
    'sol_attack_leverage': 3.,
    'eth_standby_leverage': 1.4,
    'atr_smoothing': 'Wilder',
    'atr_days': 14,
    'retreat_above_atr_multiple': 1.,
    'retreat_leverage': 2.,
    'daily_close_utc': '20:00',
    'restore': 'fresh confirmed upper-band breakout or the parent leaves SOL attack',
}
SOURCE_HASHES = {
    'protocol.json': '0b6a9dead3c347d6195c8e88a6f4fdff32dcda0ebec806db994dc4f0897b3a3c',
    'results.json': 'aef042f46e1d168d86df626feaf75cd6bb2ad242b8ae39423a1b97afaf1adab3',
    'targets.json': 'e7562d89cd1c93d9d01f6150f2f864d96993a5f7ed0b16f589f5c7e5d029a4f2',
    'selection.json': 'd6c9f489f334ee61f5d93167e2c803450d7cf48d2ca871183638b061ad4a42e0',
    'full_main_atr1.json': '7139f268126f35c6f259b06491a06078ca2bd17cfb1d4686e567768a3fc7ca48',
    'full_stress_atr1.json': 'dc4196f80107e324919995c0b025b6120daa472be298ef1d202c04ed1b9df545',
    'since2024_main_atr1.json': '4a7a6e346fe8135c90f27ba61772c554537d27982fcf3a4f966e91032bce40bc',
    'since2024_stress_atr1.json': 'cf7051644c8949a6cda123cd355655a03e1803b10b6e6545b2f0a257ca456394',
}
ALERT_HASHES = {
    'full_main_sol_1atr_alerts.json': '066d3cee7fba6e441f96ae4bb3484612af93e00dd0123f4fab510f65ccd3f47b',
    'full_stress_sol_1atr_alerts.json': 'a0f7bedc4be64ea779ecdf741314afb41594b5c75496d4ec7c363612998a1cb0',
    'since2024_main_sol_1atr_alerts.json': '0aff00ba2199cfc13516ca745b738ee24c639f09af406845229e4db6c918f711',
    'since2024_stress_sol_1atr_alerts.json': '078cad7312019d682cdc4409e62f311ecfba92d6ede97508b60b15e4773cf75f',
}


def verify_replay():
    parent = jm2.verify_replay()
    if canonical(parent) != jm2.REGISTRATION.read_bytes():
        raise ValueError('JM2 parent registration differs from its frozen replay')
    evidence = {**{SOURCE / name: digest for name, digest in SOURCE_HASHES.items()},
                **{EARLIER / name: digest for name, digest in ALERT_HASHES.items()}}
    for path, digest in evidence.items():
        if prior.sha(path) != digest:
            raise ValueError(f'Frozen JM3 evidence changed: {path.name}')
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    results = json.loads((SOURCE / 'results.json').read_bytes())
    params = {**PARAMETERS, 'parent_parameter_sha256': parent['parameter_sha256']}
    archived = protocol['cases']['sol_1atr']
    if (archived['retreat_symbols'] != [params['protect_symbol']] or archived['weak_standby']
            or archived['entry_cap'] or archived['atr_multiple'] != params['retreat_above_atr_multiple']
            or protocol['atr_days'] != params['atr_days'] or protocol['retreat_leverage'] != params['retreat_leverage']
            or drawdown.ATTACK / drawdown.WEIGHT != params['sol_attack_leverage']
            or drawdown.STANDBY / drawdown.WEIGHT != params['eth_standby_leverage']
            or protocol['jm2_sha256'] != prior.sha(jm2.REGISTRATION)
            or results['selection']['best'] != CASE):
        raise ValueError('JM3 parameters or case differ from the selected source')
    code = protocol['code_sha256']
    for name, digest in code.items():
        if prior.sha(Path(__file__).with_name(name)) != digest:
            raise ValueError(f'Frozen JM3 source code changed: {name}')
    four, funding = prior.inputs.load_market()
    markets, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('JM3 market evidence differs from its frozen source')
    saved = json.loads((SOURCE / 'targets.json').read_bytes())
    base = json.loads((jm1.SOURCE / 'targets.json').read_bytes())[jm1.CASE]
    history = {s: drawdown.daily_features(list(bollinger.daily_bars(s, rows))) for s, rows in four.items()}
    targets = drawdown.target_plan(base, history, (params['protect_symbol'],), False,
                                   params['retreat_above_atr_multiple'])
    if targets != saved[CASE] or base != saved['jm2']:
        raise ValueError('JM3 daily targets failed to reproduce')
    anchors = hourly.daily_anchors(four)
    metrics = {}
    for label, (left, right) in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, (left, right))
        window = {s: [r for r in rows if start <= r[0] < end] for s, rows in markets.items()}
        metrics[label] = {}
        for cost, slip in protocol['slippage'].items():
            account, diagnostics = hourly.book.replay(
                window, targets, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                maintenance=protocol['maintenance'], drift=protocol['drift'],
                drop=parent['parameters']['joint_minimum_hourly_drop'], **anchors)
            book_hash = hashlib.sha256(canonical(account)).hexdigest()
            alerts_hash = hashlib.sha256(canonical(diagnostics['alerts'])).hexdigest()
            if (book_hash != SOURCE_HASHES[f'{label}_{cost}_{CASE}.json']
                    or alerts_hash != ALERT_HASHES[f'{label}_{cost}_sol_1atr_alerts.json']):
                raise ValueError(f'JM3 book or protection events differ from source in {label}/{cost}')
            expected = results['evaluation'][label][cost][CASE]
            computed = hourly.four_hour.risk_metrics(account, start, end)
            if any(expected[k] != v for k, v in computed.items()):
                raise ValueError(f'JM3 metrics differ from source in {label}/{cost}')
            metrics[label][cost] = expected
    improvements = {cost: result['metrics']['calmar'] - parent['metrics']['full'][cost]['metrics']['calmar']
                    for cost, result in metrics['full'].items()}
    if min(improvements.values()) < .10:
        raise ValueError('JM3 fails the full-history Calmar threshold')
    return {
        'id': ID, 'name': NAME, 'version': VERSION, 'title': 'JM3 索拉纳单腿提前退档',
        'research_only': True, 'status': 'USER_SELECTED_RESEARCH_CANDIDATE', 'selected_date': '2026-11-27',
        'source_run': SOURCE.relative_to(ROOT).as_posix(), 'source_case': CASE,
        'parameters': params, 'parameter_sha256': hashlib.sha256(canonical(params)).hexdigest(),
        'parent_registration_sha256': prior.sha(jm2.REGISTRATION), 'entry_point': 'tools.market.jm3',
        'windows': protocol['windows'], 'slippage': protocol['slippage'],
        'seed_usdt': protocol['seed_usdt'], 'fee': protocol['fee'], 'maintenance': protocol['maintenance'],
        'code_sha256': {**code, Path(__file__).name: prior.sha(__file__)},
        'evidence': {p.relative_to(ROOT).as_posix(): digest for p, digest in evidence.items()},
        'metrics': metrics,
        'acceptance': {'historical_calmar': 'pass', 'minimum_delta': .10, 'full_calmar_delta': improvements,
                       'replay': 'pass', 'robustness': 'pending', 'independent_validation': 'pending'},
    }


def register():
    data = canonical(verify_replay())
    REGISTRATION.parent.mkdir(parents=True, exist_ok=True)
    with catalog_lock(REGISTRATION.parent):
        if REGISTRATION.exists():
            if REGISTRATION.read_bytes() != data:
                raise ValueError(f'{NAME} already has a different frozen registration')
        else:
            atomic_write(REGISTRATION, data)
    return REGISTRATION


if __name__ == '__main__':
    print(register())
