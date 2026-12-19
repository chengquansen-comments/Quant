"""Verify and register the selected daily Z2 research version."""

from hashlib import sha256
from pathlib import Path

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2, z2_v11, z2_daily_overlay_filter as study
from .backtest_catalog import catalog_lock, read_json

VERSION = '1.2.0'
CASE = 'z2-daily-overlay-01@0.1.0'
REGISTRATION = z2.REGISTRATION.with_name('Z2-v1.2.0.json')
OLDER_POINTER = z2.REGISTRATION.with_name('Z2-v1.1.0-pointer.json')
DAILY, Z1 = study.daily, study.Z1
GUARD = {
    z2_v11.REGISTRATION: 'ce7ceb73ef0418d8e68b93e39271ab44c862779f035d86f4c3bad2aecf2b0279',
    study.RUN/'results.json': '3cf2c9255ed53a3868c4bac4276a9111bbdc32f97300e5de199ee2099a11ca51',
    DAILY.RUN/'results.json': '97d00edf3f2d7f0756e19b7bead0f33ac6485bb0894691e6bd95c214e8421f5a',
}


def verified_record():
    Z1.verify_hashes(GUARD)
    folders = (study.RUN, DAILY.RUN, DAILY.BREADTH.RUN, study.ROUTE.asym.RUN)
    hashes = {**study.ROUTE.source_files(folders), **GUARD}
    carry = z2.REGISTRATION.with_name('Z2-research-carry-v0.1.0.json')
    for p in (carry, Path(__file__), Path(study.__file__), Path(DAILY.__file__)):
        hashes[p] = Z1.digest(p)
    old = read_json(z2_v11.REGISTRATION)
    protocol = read_json(study.RUN/'protocol.json')
    selected = {'dose':.4, 'gate':'all'}
    if protocol['variants'][CASE]!=selected or study.CASES[CASE]!=selected or protocol['baseline']!=study.BASE:
        raise ValueError('Z2 v1.2.0 所选版本与原封存协议不符')
    reference = DAILY.CASES[study.PARENT]
    frozen = read_json(study.RUN/'results.json')['candidates'][CASE]
    archive = read_json(study.RUN/'ledger.json')[CASE]
    source = read_json(DAILY.RUN/'daily_inputs.json')
    schedules = read_json(DAILY.BREADTH.RUN/'ledger.json')['schedule']
    official = read_json(study.ROUTE.asym.RUN/'results.json')['metrics']
    clocks = source['clocks']
    days = sorted(clocks)
    history = {}
    for c,a in source['marks'].items():
        original = schedules[c][reference['layer']]
        protected, accepted, skipped = study.restrict(days,original[0],{},selected)
        if accepted!=frozen[c]['accepted'] or skipped!=frozen[c]['rejected']:
            raise ValueError(f'{c} 临时保护触发对账失败')
        times = DAILY.schedules(days,clocks,a,Z1.FEES[c],(protected,original[1]),reference)
        cases = {'regular':(times,'normal_orders'), 'late':(DAILY.daily_delay(days,clocks,times),'delayed_orders')}
        history[c] = {}
        for k,(scheduled,order_name) in cases.items():
            m,rows,orders = DAILY.evaluate(days,clocks,a,c,scheduled,official[c][study.BASE])
            if m!=frozen[c][k] or rows!=archive[c][k] or canonical(orders)!=canonical(archive[c][order_name]):
                raise ValueError(f'{c} {k} 双成本日线账本复算不符')
            info = m['metrics']
            history[c][k] = dict(ending=info['whole']['ending'],ending_vs_baseline=m['relative'],
                                 cagr=info['whole']['cagr'],max_drawdown=info['whole']['drawdown'],
                                 episodes=info['episodes'],deep_closes=info['deep_closes'],gates=m['gates'])
    params = dict(
        allocation=read_json(carry)['parameters']['outer'],
        crypto=dict(three_leg_parent='jm8@1.0.0',four_leg_parent='jm8@1.1.0',
                    three_leg_symbols=['BTCUSDT','ETHUSDT','SOLUSDT'],
                    four_leg_symbols=['BTCUSDT','ETHUSDT','SOLUSDT','HYPEUSDT'],
                    transition_common_close=DAILY.CLOCK.SEAM,full_exposure_carry=True,
                    four_leg_registered_target_multiplier=2.,
                    bottom_defense=dict(source='z2-pressure-release-01@0.1.0',clock_utc='20:00',
                                        regimes=['deep','floor'],lookback_days=3,scale_history=60,
                                        scale_excluded_recent=3,start_sigma=1.25,flat_sigma=3.,
                                        alt_quorum=2,pressure_memory_days=2,daily_recovery_cap=.5,
                                        early_recovery_btc_return=.03,early_recovery_alt_rising=2,
                                        early_recovery_current_pressure_max=.05),
                    temporary_reserve=dict(source=reference['layer'],magnitude_multiplier=.4,
                                           enabled_stages='ORIGINAL_SCHEDULE',
                                           execution='NEXT_XNYS_COMMON_CLOSE')),
        semiconductor={**old['parameters']['semiconductor'],'core_reserve_scale':reference['v7_scale'],
                       'execution_variant':reference['v7_clock']},
        history_parent=study.PARENT, daily_decisions=True, hourly_data_purpose='POST_CLOSE_AUXILIARY_ONLY')
    return dict(id=z2.ID,version=VERSION,name='Z2 加密与半导体低频组合',
                status='USER_SELECTED_RESEARCH_VERSION',research_only=True,orders_enabled=False,
                selected_candidate=CASE,previous_research_version=z2_v11.VERSION,
                selected_on='2026-12-05',parameters=params,parameter_sha256=sha256(canonical(params)).hexdigest(),
                warmup=old['warmup'],baseline=study.BASE,entry_point='tools.soxs_template.z2_v12',
                replay_entry_point='tools.soxs_template.z2_daily_overlay_filter',
                review_status='ACTIVE_RESEARCH_REVIEW',forward_validation='PENDING',
                acceptance=dict(status='INCOMPLETE',limits=DAILY.tier.GOAL.LIMITS,
                                contribution_omission='NOT_RUN_PRECONDITIONS_NOT_PASSED'),
                evidence={p.relative_to(Z1.REPO).as_posix(): h for p,h in hashes.items()},
                history=dict(evidence_class='已见历史',window=protocol['windows'],costs=protocol['costs'],metrics=history))


def register():
    record = verified_record()
    with catalog_lock(z2.parent.REGISTRY):
        older = dict(id=z2.ID,version=z2_v11.VERSION,record=z2_v11.REGISTRATION.name,
                     research_only=True,sha256=GUARD[z2_v11.REGISTRATION])
        pointer = dict(id=z2.ID,version=VERSION,record=REGISTRATION.name,research_only=True,
                       sha256=sha256(canonical(record)).hexdigest())
        active = read_json(z2.SERIES_ACTIVE)
        if active not in (older,pointer):
            raise ValueError('当前 Z2 研究登记已变化')
        jm8_v11.write_frozen(OLDER_POINTER,older)
        jm8_v11.write_frozen(REGISTRATION,record)
        if active!=pointer:
            atomic_write(z2.SERIES_ACTIVE,canonical(pointer))
    return REGISTRATION


if __name__=='__main__':
    print(register(),flush=True)
