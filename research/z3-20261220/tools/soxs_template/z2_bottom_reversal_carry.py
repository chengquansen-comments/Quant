"""Compare bottom defenses on the accepted, continuous Z1-to-Z2 research ledger."""

from collections import deque
from math import fsum, isclose
from pathlib import Path
from statistics import mean, median, stdev
from types import FunctionType

import numpy as np

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_carry_at_rebalance as carry, z2_crypto_shock_ramp as ramp
from .backtest_catalog import catalog_lock, read_json
from .outer_research_study import save

ID, VERSION = 'z2-bottom-reversal-carry', '0.1.0'
RUN = carry.RUN.parent / f'{ID}_20261205'
F, CORE = carry.F, ramp.core
CONTROL = carry.COSTED
CASES = {f'z2-{key}@{VERSION}': spec for key, spec in {
    'carry-no-bottom-defense': (None, 0, False, False, False),
    'carry-ramp-standard5': ('vol-standard', 5, False, False, False),
    'carry-ramp-late3': ('vol-late', 3, False, False, False),
    'carry-ramp-late5': ('vol-late', 5, False, False, False),
    'carry-ramp-relative-release': ('vol-late', 5, True, False, False),
    'carry-ramp-breadth-release': ('vol-late', 5, True, True, False),
    'carry-ramp-btc-rotation': ('vol-late', 5, False, False, True),
    'carry-ramp-release-rotation': ('vol-late', 5, True, False, True),
    'carry-hard-btc-rotation': ('hard', 0, False, False, True),
}.items()}
RELATIVE_Z = -1.5
ARM_DAYS = 3
RECOVERY_STEP = .25
ROTATION = .20
SEGMENTS = {'early': (None, '2026-07-01'), 'late': ('2026-07-01', F.LAST),
            'native': (F.NATIVE, F.LAST)}


def reversal_features(moves, flags, alt_prices):
    days = sorted(moves)
    spread = [moves[d][CORE.BTC] - median(moves[d][s] for s in CORE.ALTS) for d in days]
    result = {}
    last_shock = None
    for i in range(63, len(days)):
        day, prev = days[i], days[i - 1]
        trailing = spread[i - 63:i - 3]
        z = (spread[i] - mean(trailing)) / max(stdev(trailing), 1e-6)
        repair = flags[day]['btc_close'] > flags[prev]['btc_close'] and spread[i] > spread[i - 1]
        confirmed = last_shock is not None and 0 < i - last_shock <= ARM_DAYS and repair
        if confirmed:
            last_shock = None
        if z <= RELATIVE_Z and moves[day][CORE.BTC] < 0 and not repair:
            last_shock = i
        breadth = sum(alt_prices[s][day] >= alt_prices[s][prev] for s in CORE.ALTS)
        result[day] = (confirmed, breadth, repair)
    return result


def rotate_to_btc(row):
    shifted = fsum(row[s] for s in CORE.ALTS) * ROTATION
    return {**{s: row[s] * (1 - ROTATION) for s in CORE.ALTS}, CORE.BTC: row[CORE.BTC] + shifted}


def targets_for(spec, raw, guarded, regimes, pressures, features, seam):
    profile, memory, release, broad, rotate = spec
    recent = deque(maxlen=memory)
    retained = 1.
    rotation_left = 0
    targets, changes = {}, {}
    for day, row in raw.items():
        if day <= seam:
            targets[day] = guarded[day]
            continue
        result = guarded[day] if profile == 'hard' else row
        if regimes[day] not in CORE.BOTTOM or fsum(row.values()) <= 0.:
            recent.clear()
            retained, rotation_left = 1., 0
            targets[day] = result
            continue
        confirmed, breadth, repair = features[day]
        confirmed = confirmed and (not broad or breadth >= 2)
        released = False
        if memory:
            current = pressures[profile][day]
            previous_peak = max(recent, default=0.)
            if release and confirmed and previous_peak > 0. and current <= previous_peak / 2:
                recent.clear()
                released = True
            recent.append(current)
            retained = min(1. - max(recent), retained + RECOVERY_STEP)
            result = {s: weight * retained for s, weight in row.items()}
        if rotate and confirmed:
            rotation_left = ARM_DAYS
        elif not repair:
            rotation_left = 0
        rotated = rotation_left > 0 and fsum(result[s] for s in CORE.ALTS) > 0.
        if rotated:
            new = rotate_to_btc(result)
            assert isclose(fsum(result.values()), fsum(new.values()), rel_tol=1e-12)
            result = new
        rotation_left = max(0, rotation_left - 1)
        targets[day] = result
        if result != row or released:
            changes[day] = dict(retained=fsum(result.values()) / fsum(row.values()), release=released, rotation=rotated)
    return targets, changes


def score(dates, values, start, end, gross=None):
    select = [i for i, day in enumerate(dates) if start <= day <= end]
    nav = np.asarray(values)[select]
    out = F.engine.nav_stats(nav, [dates[i] for i in select], None if gross is None else np.asarray(gross)[select])
    out['worst_7_common_sessions'] = float(min(nav[7:] / nav[:-7] - 1.))
    return out


def run():
    F.z2_v11.frozen_evidence()
    z1 = F.z1
    prior_file = carry.RUN / 'results.json'
    prior = read_json(prior_file)
    evidence = {carry.RUN / 'protocol.json': prior['protocol_sha256'],
                **{carry.RUN / name: sha for name, sha in prior['artifacts_sha256'].items()}, z1.MARKS: F.z2.MARK_SHA}
    z1.verify_hashes(evidence)
    registry = F.z2.REGISTRATION.parent / 'Z2-research-carry-v0.1.0.json'
    migration = read_json(carry.RUN / 'protocol.json')
    approved = dict(id=carry.ID, version=carry.VERSION, baseline=CONTROL, research_only=True,
                    status='USER_SELECTED_RESEARCH_BASELINE', parameters=migration['parameters'],
                    execution=migration['execution'], costs=migration['costs'],
                    evidence={str(p.relative_to(z1.REPO)): z1.digest(p) for p in [prior_file, *evidence]})
    with catalog_lock(registry.parent):
        jm8_v11.write_frozen(registry, approved)
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=CONTROL, variants=CASES,
                    windows=dict(full=F.WINDOWS['since2022'], segments=SEGMENTS),
                    parameters=dict(migration=approved['parameters'], pressure=ramp.GRIDS,
                                    relative_signal=dict(z=RELATIVE_Z, trailing=60, exclude_current_overlap=3,
                                                         lookback=3, confirm_days=ARM_DAYS, breadth=2),
                                    daily_recovery=RECOVERY_STEP, rotation_fraction_of_alt_gross=ROTATION),
                    capital=z1.SEED, costs=approved['costs'], execution=approved['execution'] +
                    '急跌减仓沿用原小时回放与资金费。启动日后生效。先减仓后转配 BTC；修复失败即退回原配比。',
                    data_visibility=dict(v7_native_from=F.NATIVE, end=F.LAST, baseline_sha256=z1.digest(registry),
                                         source_sha256=z1.digest(Path(__file__))),
                    scoring='已见历史。重点比较接管后组合 Calmar、加密回撤和最差七个共同交易日。仅同时改善后段和全窗双成本组合 Calmar、且后段两成本加密回撤不增的候选列入复核。单列修复及轮动实际改仓日。')
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
        result, ledgers = compare(prior)
        save(RUN, 'ledger.json', ledgers)
        write_report(result)
        save(RUN, 'results.json', dict(strategy_id=ID, strategy_version=VERSION, metrics=result,
                                      protocol_sha256=z1.digest(RUN / 'protocol.json'),
                                      artifacts_sha256={n: z1.digest(RUN / n) for n in ('report.md', 'ledger.json')}))


def compare(prior):
    source = jm8_v11.source_tool()
    hype, bars, _, _, groups = source.model.prior.fetch_all()
    env = groups[0][0]
    market, options, begin, raw = CORE.marks_for_outer(env, source, jm8_v11.verify_selection(), hype, bars, groups)
    sealed = read_json(F.z1.MARKS)
    days = sorted(sealed['closes'])
    end = sealed['closes'][F.LAST]
    market = {s: [row for row in rows if row[0] < end] for s, rows in market.items()}
    flags = CORE.signals(env, bars)
    moves = ramp.quorum.three_day_changes(env, bars)
    sigma = ramp.causal_vol(moves)
    pressures = {p: ramp.pressure(moves, sigma, p) for p in ('vol-standard', 'vol-late')}
    alt_prices = {s: {day: c for day, c, *_ in (bars if s == 'HYPEUSDT' else env['daily'][s])} for s in CORE.ALTS}
    features = reversal_features(moves, flags, alt_prices)
    check_prefix = reversal_features(dict(list(moves.items())[:-30]), flags, alt_prices)
    assert all(features[d] == row for d, row in check_prefix.items())
    guard = FunctionType(CORE.overlay.__code__, {**CORE.overlay.__globals__, 'START': F.SWITCH})
    execute = source.old.four_leg_engine()
    start = F.WINDOWS['since2022'][0]
    scored = [d for d in days if d >= start]
    results, ledgers = {}, {}
    for cfg, cost, slip, _ in groups:
        original = prior['metrics'][cost]['since2022']
        seam = original['cutover']
        old, semi = sealed['jm8'][cost], sealed['v7'][cost]
        guarded, guard_events = guard(raw[cost], cfg['states'], flags, CORE.RULES[F.z2_v11.CASE])
        candidates = {CONTROL: (guarded, {}), **{label: targets_for(spec, raw[cost], guarded, cfg['states'],
                                                                  pressures, features, seam) for label, spec in CASES.items()}}
        results[cost], ledgers[cost] = {}, {}
        for label, (targets, changes) in candidates.items():
            doubled = {d: {s: 2 * w for s, w in row.items()} for d, row in targets.items()}
            book, audit = execute(market, doubled, slip, parent_targets=cfg['parent'], audit_start=begin,
                                  audit_stop=end, **options)
            if book['status'] != 'complete' or audit['alerts']:
                raise ValueError(f'{cost} {label} 回放失败 {book["status"]}')
            hours = {row['timestamp'] + CORE.HOUR: row['closing'] for row in audit['audit']}
            after = {d: hours[sealed['closes'][d]] for d in scored if d >= seam}
            fee = F.z1.FEES[cost]
            charge = fee * (old[seam][1] + after[seam]['gross_leverage'])
            scale = old[seam][0] / after[seam]['nav']
            crypto = {d: old[d] if d <= seam else (after[d]['nav'] * scale * (1 - charge), after[d]['gross_leverage']) for d in days}
            sim, whole = F.evaluate(days, start, F.LAST, crypto, semi, fee)
            split = scored.index(seam) + 1
            if label == CONTROL:
                baseline_prefix = sim['leg'][:split].copy()
                assert all(isclose(whole[k], original['variants'][CONTROL][k], rel_tol=1e-12) for k in carry.full.METRICS)
            else:
                assert np.allclose(sim['leg'][:split], baseline_prefix, rtol=1e-12, atol=1e-10)
            windows = dict(post=(seam, F.LAST), **{k: (a or seam, b) for k, (a, b) in SEGMENTS.items()})
            results[cost][label] = dict(whole=whole, outer={k: score(scored, sim['nav'], a, b, sim['gross']) for k, (a,b) in windows.items()},
                crypto={k: score(scored, [crypto[d][0] for d in scored], a, b) for k, (a,b) in windows.items()},
                changes=changes, guard_dates=[e['start'] for e in guard_events if seam < e['start'] <= F.LAST] if label == CONTROL else [])
            ledgers[cost][label] = [dict(date=d, equity=float(n), crypto_equity=float(leg[0]), semi_equity=float(leg[1]),
                                         crypto_nav=crypto[d][0], crypto_gross=crypto[d][1], target=doubled.get(d) if d > seam else None)
                                    for d, n, leg in zip(scored, sim['nav'], sim['leg'], strict=True)]
        print(f'{cost} {len(candidates)} 条连续账本核对通过', flush=True)
    return results, ledgers


def write_report(result):
    qualifies = [label for label in CASES if all(
        result[c][label]['outer'][w]['calmar'] > result[c][CONTROL]['outer'][w]['calmar']
        for c in result for w in ('post', 'late')) and all(
        result[c][label]['crypto']['late']['drawdown'] <= result[c][CONTROL]['crypto']['late']['drawdown'] for c in result)]
    lines = ['# Z2 连续接管底部减仓与相对反转', '',
             f'研究 {ID}@{VERSION}。承接冻结接管规则，Z2 加密目标 100%，仅熊市保底或深坑反弹档启用。',
             '过去三日 BTC 相对三币中位数超跌后，观察 BTC 自身转涨和相对差收窄。两种用途分别比较：提前撤掉旧压力记忆，或在相同加密名义总额内向 BTC 转配。',
             '全体为已见历史。原生窗口以前使用冻结 V7 代理，原生窗口从连续净值截取。',
             '通过预设复核条件：' + ('、'.join(qualifies) or '无'), '',
             '| 成本 | 版本 | 2022 起组合年化 | 接管后组合 Calmar | 后段组合 Calmar | 原生组合累计 | 加密年化 | 加密回撤 | 加密最差七共同日 | 压力记忆早释日 | BTC 转配日 |',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for cost, metrics in result.items():
        for label, row in metrics.items():
            p, o, flags = row['crypto']['post'], row['outer'], row['changes'].values()
            lines.append(f"| {cost} | {label} | {row['whole']['cagr']:.2%} | {o['post']['calmar']:.3f} | {o['late']['calmar']:.3f} | "
                         f"{o['native']['total']:.2%} | {p['cagr']:.2%} | {p['drawdown']:.2%} | {p['worst_7_common_sessions']:.2%} | "
                         f"{sum(v['release'] for v in flags)} | {sum(v['rotation'] for v in flags)} |")
    atomic_write(RUN / 'report.md', ('\n'.join(lines) + '\n').encode())


if __name__ == '__main__':
    try:
        run()
    except Exception as error:
        save(RUN, 'failed_run.json', dict(error=repr(error)))
        raise
