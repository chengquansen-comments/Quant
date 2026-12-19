"""Reproduce and register the selected JM4 quantile-floor research candidate."""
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
from . import jm3
from . import jm3_floor as floor
from . import jm3_floor_anchors as anchors
from . import jm3_floor_zscore as zscore
from . import jm3_quantile_floor_sizing as sizing
from . import jm_factorial as factorial


ID = 'jm4'
NAME = 'JM4'
VERSION = '1.0.0'
ROOT = jm3.ROOT
SOURCE = zscore.ROOT / '20261127T020636_015539Z'
CASE = 'relative_40_trend_0.3'
FACTORIAL = factorial.ROOT / '20261127T022617_170527Z'
FACTORIAL_CASE = factorial.case_id(factorial.ALL - {factorial.W})
REGISTRATION = ROOT / 'research_champions' / f'{NAME}.json'
PARAMETERS = {
    'parent_id': 'jm3',
    'floor_lookback_days': 730,
    'floor_quantile': .25,
    'entry': 'first daily rebalance after the cycle confirms floor',
    'weight_each': .50,
    'zscore': {'source': 'relative', 'days': 40, 'direction': 1, 'slope': .30, 'wait_rising': False},
    'leverage_bounds': [.5, 1.5],
    'leverage_step': .25,
    'daily_close_utc': '20:00',
}
SOURCE_HASHES = {
    'protocol.json': 'd525185736d1044846e4b7b690ee46209595667c2d21889c52198fe92020ecc6',
    'results.json': '0b936f9a9668302839977373fb14c420f2a1793668f03b8ee8ec87594272b338',
    'target_weights.json': 'cd858afca266ca808da39cde14dc93b1460860c40280bd9710467ae9ee17e3e1',
    f'full_main_{CASE}.json': 'ea3e8e01bc2fa4ccdcb5a2172dd88620e5041a8f8cf9c2465f28c5f922764c64',
    f'full_stress_{CASE}.json': '601b410cb7b8e1317982a24fa87c92e7b64a6c8ad0c65959403d711732bc5d03',
    f'since2024_main_{CASE}.json': '8fe70c2afae4af66a0dbfa19fece21a00203e492f73eef46c664019f8e19eaac',
    f'since2024_stress_{CASE}.json': 'c4e47ce4a9e140b5d0c7bf09f70f03ec04c577cca201636635d5d2add8c96cc7',
}


def verify_replay():
    parent = jm3.verify_replay()
    if canonical(parent) != jm3.REGISTRATION.read_bytes():
        raise ValueError('JM3 parent registration differs from its frozen replay')
    for name, digest in SOURCE_HASHES.items():
        if prior.sha(SOURCE / name) != digest:
            raise ValueError(f'Frozen JM4 evidence changed: {name}')
    protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    results = json.loads((SOURCE / 'results.json').read_bytes())
    saved = json.loads((SOURCE / 'target_weights.json').read_bytes())
    params = {**PARAMETERS, 'parent_parameter_sha256': parent['parameter_sha256']}
    floor_settings = json.loads((sizing.SOURCE / 'protocol.json').read_bytes())['parameters']
    if (params['zscore'] != protocol['rules'][CASE]
            or params['leverage_bounds'] != protocol['gear_limits']
            or params['leverage_step'] != protocol['gear_step']
            or params['weight_each'] != prior.WEIGHT
            or params['floor_lookback_days'] != floor_settings['quantile_days']
            or params['floor_quantile'] != floor_settings['quantiles'][0]
            or protocol['jm3_registration_sha256'] != prior.sha(jm3.REGISTRATION)):
        raise ValueError('JM4 parameters differ from source')
    code = protocol['code_sha256']
    for name, digest in code.items():
        if prior.sha(Path(__file__).with_name(name)) != digest:
            raise ValueError(f'Frozen JM4 source code changed: {name}')
    if prior.sha(prior.btc.SPOT) != protocol['btc_spot_sha256']:
        raise ValueError('JM4 BTC spot tape changed')
    four, funding = prior.inputs.load_market()
    markets, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != protocol['hourly_input_sha256'] or funding != protocol['funding_input_sha256']:
        raise ValueError('JM4 market data differs from source')
    btc_tape = list(anchors.tape(json.loads(prior.btc.SPOT.read_bytes())))
    btc = {d.isoformat(): c for d, _, c, *_ in btc_tape}
    lines = anchors.levels(btc_tape)[sizing.QUANTILE]
    cycle = anchors.cycle_with_line(btc_tape, lines)
    alt = {s: list(bollinger.daily_bars(s, rows)) for s, rows in four.items()}
    closes = {s: {d: c for d, c, *_ in bars} for s, bars in alt.items()}
    features = {s: bollinger.features(bars, jm1.PARAMETERS['bollinger_days']) for s, bars in alt.items()}
    retreat = {s: drawdown.daily_features(bars) for s, bars in alt.items()}
    core = floor.make_plan(cycle, saved['q25'].keys(), features, retreat)
    days = {d for d in core if cycle[d]['reason'] == 'floor'}
    rule = zscore.Rule(**params['zscore'])
    profiles = zscore.zprofiles(btc, closes)
    targets = zscore.target_plan(core, days, profiles[rule.days][rule.source], rule)
    if targets != saved[CASE] or core != saved['q25'] or len(days) != protocol['floor_day_count']:
        raise ValueError('JM4 targets did not reproduce')
    alternative = json.loads((FACTORIAL / 'targets.json').read_bytes())
    if targets != alternative[FACTORIAL_CASE]:
        raise ValueError('JM4 differs from the factorial comparison')

    anchors_by_day = hourly.daily_anchors(four)
    metrics = {}
    comparison_evidence = {}
    for label, (left, right) in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, (left, right))
        window = {s: [r for r in rows if start <= r[0] < end] for s, rows in markets.items()}
        metrics[label] = {}
        for cost, slip in protocol['slippage'].items():
            account, _ = hourly.book.replay(
                window, targets, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                maintenance=protocol['maintenance'], drift=protocol['drift'],
                drop=jm2.PARAMETERS['joint_minimum_hourly_drop'], **anchors_by_day)
            serialized = canonical(account)
            filename = f'{label}_{cost}_{CASE}.json'
            comparison = FACTORIAL / f'{label}_{cost}_{FACTORIAL_CASE}.json'
            if hashlib.sha256(serialized).hexdigest() != SOURCE_HASHES[filename] or serialized != comparison.read_bytes():
                raise ValueError(f'JM4 ledger differs from the selected experiment in {label}/{cost}')
            comparison_evidence[comparison.relative_to(ROOT).as_posix()] = prior.sha(comparison)
            actual = hourly.four_hour.risk_metrics(account, start, end)
            actual.update(sizing.floor_stats(account['ledger'], targets, days, left[:10], right[:10]))
            actual.update(zscore.exposure_counts(targets, days, left[:10], right[:10]))
            if actual != results['evaluation'][label][cost][CASE]:
                raise ValueError(f'JM4 metrics differ from source in {label}/{cost}')
            metrics[label][cost] = actual
    gains = {c: row['metrics']['calmar'] - parent['metrics']['full'][c]['metrics']['calmar']
             for c, row in metrics['full'].items()}
    if min(gains.values()) < .10:
        raise ValueError('JM4 fails the historical Calmar threshold')
    evidence = {(SOURCE / n).relative_to(ROOT).as_posix(): v for n, v in SOURCE_HASHES.items()}
    return {
        'id': ID, 'name': NAME, 'version': VERSION, 'title': 'JM4 分位保底相对强弱调仓',
        'research_only': True, 'status': 'USER_SELECTED_RESEARCH_CANDIDATE', 'selected_date': '2026-11-27',
        'source_run': SOURCE.relative_to(ROOT).as_posix(), 'source_case': CASE,
        'parameters': params, 'parameter_sha256': hashlib.sha256(canonical(params)).hexdigest(),
        'parent_registration_sha256': prior.sha(jm3.REGISTRATION), 'entry_point': 'tools.market.jm4',
        'windows': protocol['windows'], 'slippage': protocol['slippage'], 'seed_usdt': protocol['seed_usdt'],
        'fee': protocol['fee'], 'maintenance': protocol['maintenance'],
        'code_sha256': {**code, Path(__file__).name: prior.sha(__file__)},
        'evidence': {**evidence, **comparison_evidence}, 'metrics': metrics,
        'acceptance': {'historical_calmar': 'pass', 'minimum_delta': .10, 'full_calmar_delta': gains,
                       'replay': 'pass', 'robustness': 'pending', 'independent_validation': 'pending'},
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
