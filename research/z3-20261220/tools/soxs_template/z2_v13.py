"""Register the selected weekly-close overlay for the read-only Z2 review."""

from hashlib import sha256
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_crypto_multiframe_expanded as replay, z2_v12 as previous
from .backtest_catalog import catalog_lock, read_json

VERSION = '1.3.0'
CASE = replay.part.WEEK
Z1, z2, weekly = replay.Z1, previous.z2, replay.m
REGISTRATION = previous.REGISTRATION.with_name(f'Z2-v{VERSION}.json')
PREVIOUS_SHA = 'dc2d4f4e5744a51008fb8ff49dc50a0e6b39ce4c5d4dc59184e6aea6833e61d0'
PREVIOUS_POINTER = previous.REGISTRATION.with_name('Z2-v1.2.0-pointer.json')


def weekly_schedule(days, basket, checks, levels, marks):
    return replay.hold_layer(days, basket, checks, levels, marks, CASE)


def verified_record():
    old = read_json(previous.REGISTRATION)
    Z1.verify_hashes({previous.REGISTRATION: PREVIOUS_SHA})
    evidence = replay.D.ROUTE.source_files((weekly.weekly.RUN, weekly.RUN, replay.RUN))
    evidence[previous.REGISTRATION] = PREVIOUS_SHA
    for module in (weekly, weekly.daily, weekly.w, weekly.w.context, replay):
        path = Path(module.__file__)
        evidence[path] = Z1.digest(path)
    evidence[Path(__file__)] = Z1.digest(Path(__file__))

    protocol = read_json(weekly.RUN / 'protocol.json')
    expected = dict(weekly=weekly.WEEK, dose=weekly.RESERVE, recovery=weekly.daily.TRANCHES[weekly.RECOVERY],
                    expiry=6, week_end='Sunday UTC20')
    if canonical(expected) != canonical(protocol['parameters']) or protocol['variants'][CASE] != {'kind': 'week'}:
        raise ValueError('周收盘候选与冻结参数不一致')
    if old['parameters']['crypto']['bottom_defense']['flat_sigma'] != 3.:
        raise ValueError('候选要求原底部清仓线为三倍跌压')

    parameters = old['parameters']
    parameters['crypto']['weekly_close_reserve'] = dict(
        candidate=CASE, lookback_completed_weeks=13, min_entry_gross=.50, exit_below_gross=.05,
        require_higher_completed_tier=True, decision_close_utc='20:00', trading_delay_days=1,
        alt_basket='等权日对数收益，接管前两币且接管后三币',
        daily_recovery_ma='前十根完成日收盘，BTC 及至少两币',
        expiry_taper_max_fraction=.5, **expected,
    )
    widened = read_json(replay.RUN / 'results.json')
    shortlist = read_json(weekly.RUN / 'results.json')
    audited = read_json(weekly.weekly.RUN / 'results.json')
    for c, current in shortlist['candidates'][CASE].items():
        parent = audited['candidates'][weekly.PARENT][c]
        if current['regular'] != parent['regular'] or current['late'] != parent['late']:
            raise ValueError(f'{c} 周收盘规则与逐段撤销所用版本的账本指标不一致')
    history = dict(evidence_class='已见历史',
                   crypto_window=[replay.FIRST, replay.LAST],
                   portfolio_window=[widened['start_portfolio'], replay.LAST],
                   costs=replay.Z1.FEES, crypto=widened['crypto'][CASE], portfolio=widened['portfolio'][CASE],
                   event_omission={c:a['worst'] for c,a in audited['audits'][weekly.PARENT].items()})
    return dict(id=z2.ID, version=VERSION, name=old['name'], status='USER_SELECTED_RESEARCH_VERSION',
                selected_on='2026-12-06', selected_candidate=CASE, previous_research_version=previous.VERSION,
                baseline='z2@1.2.0', research_only=True, orders_enabled=False, warmup=old['warmup'],
                review_status='ACTIVE_RESEARCH_REVIEW', forward_validation='PENDING',
                acceptance=dict(history='VERIFIED', execution_delay='SENSITIVE', forward='PENDING', actual_fills='PENDING'),
                parameters=parameters, parameter_sha256=sha256(canonical(parameters)).hexdigest(),
                entry_point='tools.soxs_template.z2_v13', replay_entry_point='tools.soxs_template.z2_crypto_multiframe_expanded',
                evidence={p.relative_to(Z1.REPO).as_posix(): h for p, h in evidence.items()}, history=history)


def register():
    record = verified_record()
    old = dict(id=z2.ID, version=previous.VERSION, record=previous.REGISTRATION.name,
               research_only=True, sha256=PREVIOUS_SHA)
    pointer = dict(id=z2.ID, version=VERSION, record=REGISTRATION.name,
                   research_only=True, sha256=sha256(canonical(record)).hexdigest())
    with catalog_lock(z2.parent.REGISTRY):
        active = read_json(z2.SERIES_ACTIVE)
        if active not in (old, pointer):
            raise ValueError('当前 Z2 研究登记已变化')
        jm8_v11.write_frozen(PREVIOUS_POINTER, old)
        jm8_v11.write_frozen(REGISTRATION, record)
        if active != pointer:
            atomic_write(z2.SERIES_ACTIVE, canonical(pointer))
    return REGISTRATION


if __name__ == '__main__':
    print(register(), flush=True)
