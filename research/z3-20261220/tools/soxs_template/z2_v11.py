"""Register the selected Z2 research version and verify its frozen replay."""

from hashlib import sha256

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2
from . import z2_crypto_bottom_defense as study
from . import z2_crypto_bottom_event_ablation as ablation
from .backtest_catalog import catalog_lock, read_json


VERSION = '1.1.0'
CASE = 'z2-floor-shock-cut100-d10@0.1.0'
REGISTRATION = z2.REGISTRATION.with_name('Z2-v1.1.0.json')
GUARD = {
    z2.REGISTRATION: '75e5fa258bbf50c8848d8f834d16a44a972c2d9be262db60bca18a95e21fd1b8',
    study.RUN / 'results.json': '3f95c3ab81bca2ee7210054bd937c64b8d8f3fab4b86d147b4b5257a526f1f6f',
    ablation.RUN / 'results.json': 'a97dfe4fbd7d7b936196a7a230bb3ac963a4b80116aa7fd46f1ce2c67b5e9045',
}


def frozen_evidence():
    z2.parent.verify_hashes(GUARD)
    base = read_json(z2.REGISTRATION)
    z2.parent.verify_hashes({z2.parent.REPO / p: h for p, h in base['evidence'].items()})
    result = read_json(study.RUN / 'results.json')
    removed = read_json(ablation.RUN / 'results.json')
    source = {**GUARD, study.RUN / 'protocol.json': result['protocol_sha256'],
              ablation.RUN / 'protocol.json': removed['protocol_sha256'],
              ablation.RUN / 'report.md': removed['report_sha256'],
              **{study.RUN / name: h for name, h in result['artifacts_sha256'].items()}}
    z2.parent.verify_hashes(source)
    protocol = read_json(study.RUN / 'protocol.json')
    expected = {'trigger': 'shock', 'keep': 0., 'days': 10, 'confirmations': 2}
    if protocol['variants'][CASE] != expected or study.RULES[CASE] != study.Rule(**expected):
        raise ValueError('Z2 v1.1.0 候选与历史冻结规则不符')
    if CASE not in result['screening_pass'] or any(
        len(removed['cases'][c][CASE]) != 3 or
        min(row['delta_calmar'] for row in removed['cases'][c][CASE]) <= 0.
        for c in study.COSTS
    ):
        raise ValueError('Z2 v1.1.0 冻结证据校验失败')
    return base, result, source


def record():
    base, result, source = frozen_evidence()
    overlay = dict(candidate=CASE, regimes=sorted(study.BOTTOM), clock_utc='20:00',
                   lookback_days=3, btc_spot_loss=.08, alt_mark_loss=.10, alt_quorum=2,
                   alt_symbols=list(study.ALTS), require_positive_base_target=True,
                   retention=0., max_days=10, recovery_btc_sma_days=10,
                   recovery_confirming_closes=2, recover_on_exit=True, rearm='NEW_RISING_EDGE',
                   freed_cash='KEEP_IN_CRYPTO_SLEEVE')
    parameters = {**base['parameters'], 'crypto': {**base['parameters']['crypto'], 'bottom_defense': overlay}}
    return dict(id=z2.ID, version=VERSION, name=z2.TITLE, status='USER_SELECTED_RESEARCH_VERSION',
                parent=dict(id=z2.ID, version=z2.VERSION), research_only=True, selected_candidate=CASE,
                parameters=parameters, parameter_sha256=sha256(canonical(parameters)).hexdigest(),
                warmup=base['warmup'], forward_validation='PENDING', entry_point='tools.soxs_template.z2_v11',
                evidence={str(p.relative_to(z2.parent.REPO)): h for p, h in source.items()},
                history=dict(source='FROZEN_PREVIOUSLY_SEEN_HISTORICAL_REPLAY',
                             crypto_window=[study.START, study.END],
                             outer_window=[study.OUTER_START, study.OUTER_END],
                             outer_scope=result['outer_scope'],
                             metrics={c: {'crypto': result['crypto'][c][CASE], 'outer': result['outer'][c][CASE]}
                                      for c in study.COSTS}))


def verify_selected_replay():
    frozen_evidence()
    source = jm8_v11.source_tool()
    model, old = source.model, source.old
    hype, bars, _, _, groups = model.prior.fetch_all()
    env = groups[0][0]
    info = study.signals(env, bars)
    market, opts = model.prior.input_frames(env, hype)
    start, stop = study.utc_stamp(study.START), study.utc_stamp(study.END)
    hours = {symbol: [r for r in rows if start <= r[0] < stop] for symbol, rows in market.items()}
    frozen_targets = read_json(study.RUN / 'daily_targets.json')
    frozen_ledgers = read_json(study.RUN / 'daily_ledgers.json')
    replay = old.four_leg_engine()
    for cfg, cost, slip, _ in groups:
        targets, events = study.overlay(frozen_targets[cost][study.BASE], env['states'], info, study.RULES[CASE])
        if targets != frozen_targets[cost][CASE] or len(events) != 3:
            raise ValueError(f'Z2 v1.1.0 日线目标复算不符 {cost}')
        book, audit = replay(hours, targets, slip, parent_targets=cfg['parent'], **opts)
        if book['status'] != 'complete' or audit['alerts'] or book['ledger'] != frozen_ledgers[cost][CASE]:
            raise ValueError(f'Z2 v1.1.0 双成本账本复算不符 {cost}')


def register():
    value = record()
    with catalog_lock(z2.parent.REGISTRY):
        previous = dict(id=z2.ID, version=z2.VERSION, record=z2.REGISTRATION.name,
                        research_only=True, sha256=z2.parent.digest(z2.REGISTRATION))
        jm8_v11.write_frozen(z2.ACTIVE, previous)
        jm8_v11.write_frozen(REGISTRATION, value)
        selected = dict(id=z2.ID, version=VERSION, record=REGISTRATION.name,
                        research_only=True, sha256=z2.parent.digest(REGISTRATION))
        active = read_json(z2.SERIES_ACTIVE) if z2.SERIES_ACTIVE.exists() else previous
        if active not in (previous, selected):
            raise ValueError('当前 Z2 活动版本与此次选择的历史路径不符')
        if active != selected:
            atomic_write(z2.SERIES_ACTIVE, canonical(selected))
    return REGISTRATION


if __name__ == '__main__':
    verify_selected_replay()
    print(register(), flush=True)
