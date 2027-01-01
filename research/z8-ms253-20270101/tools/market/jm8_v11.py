"""Register and replay the selected JM8 v1.1.0 research version."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from tools.soxs_template.backtest_catalog import catalog_lock, read_json

from . import jm8

ID = 'jm8'
VERSION = '1.1.0'
TITLE = 'JM8 三腿分参'
CASE = 'jm8-tri-floor-eth-n55-s40-a30-r55@0.6.0'
ROOT = jm8.ROOT
SOURCE = ROOT / 'jm8_hype_tri_params_20261204'
REGISTRATION = jm8.REGISTRATION.with_name('JM8-v1.1.0.json')
ACTIVE = jm8.REGISTRATION.with_name('active_jm8.json')
GUARD = {
    jm8.REGISTRATION: '1890ae93aebfc49d98fd13b2f22916a72ca5ca3edd16285e97feaef8bd350e78',
    SOURCE / 'protocol.json': '9db743d60fa22006bc2065188cdfb2b8b8519a3bb7e2d4879fff8a6a5ffd16ba',
    SOURCE / 'results.json': '5c03fe6e19f427ffb6ab503c9c70fb1a69fd676b2729fbc9cfaabfc980b2171f',
    SOURCE / 'replay.py': '4ed9a3b857ff6bb512f3e0ef14a1ad6299a87f00de05e50ff8a0ccda57acd7d9',
    SOURCE / f'books/main_{CASE}.json': '7d012386d53daf2be80f6b3dc4f2484cb63281d9790e715dbf50d2c678b43d08',
    SOURCE / f'books/stress_{CASE}.json': '7d94d51ef46a43b53caecf77a073016756493e99fa4de29349ef1c0560032d57',
}
REPLAY_MODULES = {
    'jm8_hype_invvol_bounds_20261204': 'b9de88f36cfe06b5fd0bbae1ddfa9c1b5c202823e99f69a01125bf9702d9182f',
    'jm8_hype_inverse_vol_20261204': '0c16f905f33808278c11c0317627a2ed780dd6f741a2908df3041e150294d12a',
    'jm8_hype_own_params_20261204': '3663d9e47880d1e65774466c5e62a96671a5cc601972dbb06489a3316ec51a3a',
    'jm8_hype_equal_gross_20261204': '468a65723b514794517b247526de4b08be392ba2dbbd8ad7d41d52096c9c4bc5',
    'jm8_hype_own_signal_20261203': 'e15c28bb9ed4161625b0158102ee3a2ee988f83a81ef3e1ecc4c05bb918c21f4',
    'jm8_hype_review_20261203': '73dae3b904b87db2c52c5c3ab868a31b94fa9c7a0427406be01ddf7dc3e31acc',
}


def verify_selection():
    for path, expected in GUARD.items():
        if jm8.study.sha(path) != expected:
            raise ValueError(f'JM8 冻结证据摘要不符 {path.name}')
    result = read_json(SOURCE / 'results.json')
    if (result['leading_full'] != CASE or result['variants'][CASE]['symbol'] != 'ETHUSDT'
            or result['variants'][CASE]['regime'] != 'floor'):
        raise ValueError('JM8 v1.1.0 未指向获选的仅调整 ETH 研究版')
    return result


def record():
    selected = verify_selection()
    settings = selected['parameters']
    profiles = {r: {**p} for r, p in settings.items()}
    profiles['floor']['ETHUSDT'] = selected['variants'][CASE]['profile']
    config = {
        'instruments': ['ETHUSDT', 'SOLUSDT', 'HYPEUSDT', 'BTCUSDT'],
        'base_signal': {'id': 'jm8', 'version': '1.0.0', 'exposure_scale': .5},
        'independent_hype_profile': 'ETH',
        'regime_parameters': profiles,
        'allocation': {'method': 'inverse_daily_log_volatility', 'days': 60, 'sample_std_ddof': 1,
                       'volatility_floor': 1e-6, 'cycle': 'UTC_MONTH_FIRST_20_00',
                       'weight_bounds': [.25, .38], 'hype_realized_target_cap': 1/3,
                       'match_original_total_alt_gross': True},
        'decision_time_utc': '20:00',
        'fee': .0005, 'slippage': {'main': .0005, 'stress': .0025},
    }
    return dict(id=ID, version=VERSION, name=TITLE, status='USER_SELECTED_RESEARCH_VERSION',
                research_only=True, independent_forward_validation='PENDING',
                source_case=CASE, entry_point='tools.market.jm8_v11',
                parameters=config, parameter_sha256=sha256(canonical(config)).hexdigest(),
                source_evaluation={'from_utc': '2026-02-08T20:00:00Z', 'to_utc': '2026-12-03T20:00:00Z',
                                   'metrics': selected['metrics'][CASE]},
                evidence={str(path.relative_to(ROOT)): value for path, value in GUARD.items()})


def write_frozen(path, value):
    payload = canonical(value)
    if path.is_file():
        if path.read_bytes() != payload:
            raise ValueError(f'已有冻结登记与本次内容不一致 {path.name}')
    else:
        atomic_write(path, payload)


def register():
    value = record()
    with catalog_lock(jm8.REGISTRATION.parent):
        write_frozen(REGISTRATION, value)
        write_frozen(ACTIVE, dict(id=ID, version=VERSION, record=REGISTRATION.name,
                                 research_only=True, sha256=jm8.study.sha(REGISTRATION)))
    return REGISTRATION


def source_tool():
    for folder, expected in REPLAY_MODULES.items():
        if jm8.study.sha(ROOT / folder / 'replay.py') != expected:
            raise ValueError(f'JM8 的冻结复算依赖已变更 {folder}')
    spec = spec_from_file_location('jm8_v11_frozen_replay', SOURCE / 'replay.py')
    source = module_from_spec(spec)
    spec.loader.exec_module(source)
    return source


def evaluate(closes):
    """Return genuine warmup-period and later common-close marks for the registered JM8 version."""
    selected = verify_selection()
    source = source_tool()
    model, common, old = source.model, source.common, source.old
    hype, bars, _, _, groups = model.prior.fetch_all()
    env = groups[0][0]
    hbase = common.own_weights(model.prior.with_floor(env, model.CANDIDATE_PARAMS), bars)[model.ETH][0]
    library = source.SignalLibrary(env, bars, selected['parameters'], hbase)
    eth = library.make(model.ETH, selected['variants'][CASE])
    vol = model.volatility({model.ETH: env['prices'][model.ETH], model.SOL: env['prices'][model.SOL],
                           model.HYPE: {d: px for d, px, *_ in bars}})
    cutoff = common.STOP
    last = common.prior.day(cutoff)
    days = [d for d in env['plan'] if d in hbase and (d, 60) in vol and d < last]
    days = sorted(days)
    raw_coeff, _ = model.schedule(days, vol, 60, 'monthly', 1/3)
    lower, upper = dict.fromkeys(source.SYMS, .25), dict.fromkeys(source.SYMS, .38)
    coeff = {d: source.bounds.bounded(w, lower, upper) for d, w in raw_coeff.items()}
    begin = old.timestamp(days[0] + 'T20:00:00+00:00')
    markets = {s: [b for b in whole if begin <= b[0] < cutoff] for s, whole in env['hourly'].items()}
    markets[model.HYPE] = [r for r in hype if begin <= r[0] < cutoff]
    hour = old.HOUR
    lookup = {r[0]: r for r in markets[model.HYPE]}
    opts = {**env['opts'], 'seed': 52000.}
    opts['daily_trade_opens'] = {t: {**r, model.HYPE: lookup[t][1]} for t, r in opts['daily_trade_opens'].items()
                                 if begin <= t < cutoff}
    opts['daily_mark_closes'] = {t: {**r, model.HYPE: lookup[t-hour][5]} for t, r in opts['daily_mark_closes'].items()
                                 if begin < t <= cutoff}
    replay = old.four_leg_engine()
    out = {}
    for cfg, cost, slip, baseline in groups:
        parent = {d: {**cfg['parent'][d], model.ETH: eth.get(d, cfg['parent'][d][model.ETH])} for d in days}
        targets = model.allocate(baseline, parent, hbase, coeff, 1/3)
        book, trace = replay(markets, targets, slip, parent_targets=cfg['parent'],
                             audit_start=begin, audit_stop=cutoff, **opts)
        if book['status'] != 'complete' or trace['alerts']:
            raise ValueError(f'JM8 v1.1.0 预热未完整复现 {cost}')
        # Different initializations affect inventory near the research window boundary.
        # Signals match exactly once the provisional initialization month has elapsed.
        archived = read_json(SOURCE / selected['metrics'][CASE][cost]['book'])['targets']
        for day, row in archived.items():
            if day >= '2026-03-01' and any(abs(targets[day][s] - w) > 1e-12 for s, w in row.items()):
                raise ValueError(f'JM8 v1.1.0 目标与冻结账本不一致 {day}/{cost}')
        marks = {r['timestamp']+hour: r['closing'] for r in trace['audit']}
        out[cost] = {d: (marks[t]['nav'], marks[t]['gross_leverage']) for d, t in closes.items() if t in marks}
    return out


if __name__ == '__main__':
    print(register(), flush=True)

