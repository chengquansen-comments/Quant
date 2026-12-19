"""Test whether an isolated BTC shock warrants less bottom protection or a faster exit."""

from collections import deque
from math import expm1, fsum, isclose, log, log1p
from pathlib import Path
from statistics import mean, median, stdev
from types import FunctionType

import numpy as np

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_bottom_reversal_carry as prior
from .backtest_catalog import catalog_lock, read_json
from .outer_research_study import save

ID, VERSION = 'z2-btc-outlier', '0.1.0'
F, CORE, RAMP = prior.F, prior.CORE, prior.ramp
RUN = prior.RUN.parent / f'{ID}_20261205'
CONTROL = 'z2-carry-ramp-late3@0.1.0'
CASES = {f'z2-btc-{name}@{VERSION}': spec for name, spec in {
    'isolated-hold50': (.50, 0, 0.),
    'isolated-hold100': (1.0, 0, 0.),
    'repair1': (0., 1, 0.),
    'repair2': (0., 2, 0.),
    'isolated-hold50-repair1': (.50, 1, 0.),
    'repair-btc-rotation10': (0., 0, .10),
}.items()}
RELATIVE_LOW, RELATIVE_HIGH = 1.25, 2.5
BROAD_PRESSURE = .25
RECOVERY_DAYS = 3


def features(moves, flags, sigma):
    dates = sorted(moves)
    spread = [log1p(moves[d][CORE.BTC]) - median(log1p(moves[d][s]) for s in CORE.ALTS) for d in dates]
    b0, b1, a0, a1 = RAMP.GRIDS['vol-late']
    out = {}
    for i in range(63, len(dates)):
        day, prev = dates[i], dates[i - 1]
        hist = spread[i - 63:i - 3]
        relative = (spread[i] - mean(hist)) / max(stdev(hist), 1e-6)
        btc_loss = -moves[day][CORE.BTC] / sigma[day][CORE.BTC]
        alt_loss = median(-moves[day][s] / sigma[day][s] for s in CORE.ALTS)
        btc = RAMP.ramp(btc_loss, b0, b1)
        alt = RAMP.ramp(alt_loss, a0, a1)
        repair = flags[day]['btc_close'] > flags[prev]['btc_close'] and spread[i] > spread[i - 1]
        isolation = (RAMP.ramp(-relative, RELATIVE_LOW, RELATIVE_HIGH) * (1. - min(1., alt / BROAD_PRESSURE))
                     if spread[i] < 0. else 0.)
        group = ('broad' if alt >= BROAD_PRESSURE else 'isolated' if isolation else 'other') if btc > 0. else None
        out[day] = dict(btc=btc, alt=alt, spread_z=relative, isolation=isolation, repair=repair, group=group)
    return out


def overlay(raw, guard, regimes, signals, seam, spec):
    haircut, repair_days, rotation = spec
    btc_recent, alt_recent = deque(maxlen=3), deque(maxlen=3)
    retained, confirmations, episode_age = 1., 0, RECOVERY_DAYS + 1
    targets, actions = {}, {}
    for day, row in raw.items():
        if day <= seam:
            targets[day] = guard[day]
            continue
        if regimes[day] not in CORE.BOTTOM or fsum(row.values()) <= 0.:
            btc_recent.clear()
            alt_recent.clear()
            retained, confirmations, episode_age = 1., 0, RECOVERY_DAYS + 1
            targets[day] = row
            continue
        feature = signals[day]
        btc, alt = feature['btc'], feature['alt']
        episode_age += 1
        repaired = False
        # Broad weakness cancels an unfinished isolated-BTC rebound signal.
        if alt >= BROAD_PRESSURE:
            confirmations, episode_age = 0, RECOVERY_DAYS + 1
        elif feature['repair'] and episode_age <= RECOVERY_DAYS:
            confirmations += 1
            repaired = btc <= max(btc_recent, default=0.) / 2.
        elif feature['group'] == 'isolated' and not feature['repair']:
            confirmations, episode_age = 0, 0
        else:
            confirmations = 0
        released = repair_days > 0 and confirmations == repair_days and repaired
        rotated = rotation > 0 and confirmations == 1 and repaired
        if released:
            btc_recent.clear()
        elif haircut and feature['group'] == 'isolated':
            btc *= 1. - haircut * feature['isolation']
        btc_recent.append(btc)
        alt_recent.append(alt)
        retained = min(1. - max(max(btc_recent), max(alt_recent)), retained + prior.RECOVERY_STEP)
        result = {s: w * retained for s, w in row.items()}
        if rotated:
            to_btc = fsum(result[s] for s in CORE.ALTS) * rotation
            rotated = to_btc > 0.
            result = {**{s: result[s] * (1. - rotation) for s in CORE.ALTS}, CORE.BTC: result[CORE.BTC] + to_btc}
            assert isclose(fsum(result.values()), fsum(row.values()) * retained, rel_tol=1e-12)
        targets[day] = result
        attenuated = btc < feature['btc']
        if attenuated or released or rotated:
            actions[day] = dict(attenuated=attenuated, released=released, rotated=rotated, retained=retained)
    return targets, actions


def event_study(signals, bars, regimes, active, seam):
    dates = sorted(signals)
    groups = {}
    for scope in ('all', 'bottom_positioned'):
        groups[scope] = {}
        for category in ('isolated', 'broad', 'other'):
            last = -8
            events = []
            for i, day in enumerate(dates):
                if (day <= seam or day > F.LAST or i - last < 7 or signals[day]['group'] != category
                        or scope == 'bottom_positioned' and (regimes.get(day) not in CORE.BOTTOM or not active.get(day))):
                    continue
                last = i
                horizons = {}
                for n in (1, 3, 7):
                    if i + n >= len(dates):
                        continue
                    later = dates[i + n]
                    btc = bars[CORE.BTC][later] / bars[CORE.BTC][day] - 1
                    basket = median(bars[s][later] / bars[s][day] - 1 for s in CORE.ALTS)
                    horizons[n] = dict(btc=btc, relative=btc - basket)
                events.append(dict(date=day, regime=regimes.get(day), z=signals[day]['spread_z'], forward=horizons))
            groups[scope][category] = events
    return groups


def run():
    F.z2_v11.frozen_evidence()
    z1 = F.z1
    earlier_file = prior.RUN / 'results.json'
    earlier = read_json(earlier_file)
    carry_result = read_json(prior.carry.RUN / 'results.json')
    z1.verify_hashes({prior.RUN / 'protocol.json': earlier['protocol_sha256'],
                      **{prior.RUN / n: h for n, h in earlier['artifacts_sha256'].items()}, z1.MARKS: F.z2.MARK_SHA})
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=CONTROL, variants=CASES,
                    windows=dict(main=F.WINDOWS['since2022'], segments=prior.SEGMENTS, event_forward_days=[1, 3, 7]),
                    parameters=dict(relative_z=[RELATIVE_LOW, RELATIVE_HIGH], basis='BTC 三日对数收益减三币同期中位数',
                                    breadth=BROAD_PRESSURE, sigma_days=60, exclude_overlap_days=3,
                                    memory=3, rebound_window=RECOVERY_DAYS, recovery_step=prior.RECOVERY_STEP),
                    data_visibility=dict(baseline_sha256=z1.digest(earlier_file), v7_native_from=F.NATIVE,
                                         combination_end=F.LAST, code_sha256=z1.digest(Path(__file__))),
                    capital=z1.SEED, costs=dict(outer=z1.FEES, inner='冻结 JM8 双成本与实际资金费；一次迁仓费用沿用冻结模型'),
                    execution='研究沿用 Z1 调拨后下一共同收盘以原资本份额承接 Z2 全额。只在熊市保底、深坑反弹档有仓位时应用。',
                    scoring='以 3 日渐进减仓为对照。比较两成本接管后与后段、原生组合结果，实际生效次数和独立事件。另做剔除最大相对收益日的事后集中度诊断。')
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
        results, ledgers, events = compare(earlier, carry_result)
        save(RUN, 'ledger.json', ledgers)
        save(RUN, 'events.json', events)
        write_report(results, events)
        save(RUN, 'results.json', dict(strategy_id=ID, strategy_version=VERSION, metrics=results,
                                      protocol_sha256=z1.digest(RUN / 'protocol.json'),
                                      artifacts_sha256={n: z1.digest(RUN / n) for n in ('report.md', 'ledger.json', 'events.json')}))


def compare(earlier, carry_result):
    source = jm8_v11.source_tool()
    hype, bars, _, _, groups = source.model.prior.fetch_all()
    env = groups[0][0]
    market, options, begin, raw = CORE.marks_for_outer(env, source, jm8_v11.verify_selection(), hype, bars, groups)
    sealed = read_json(F.z1.MARKS)
    days = sorted(sealed['closes'])
    start, end = F.WINDOWS['since2022']
    scored = [d for d in days if start <= d <= end]
    stop = sealed['closes'][end]
    market = {s: [row for row in rows if row[0] < stop] for s, rows in market.items()}
    flag = CORE.signals(env, bars)
    moves = RAMP.quorum.three_day_changes(env, bars)
    sigma = RAMP.causal_vol(moves)
    signal = features(moves, flag, sigma)
    assert all(signal[d] == row for d, row in features(dict(list(moves.items())[:-20]), flag, sigma).items())
    prices = {s: {d: c for d, c, *_ in (bars if s == 'HYPEUSDT' else env['daily'][s])} for s in CORE.ALTS}
    prices[CORE.BTC] = {d: row['btc_close'] for d, row in flag.items()}
    guard = FunctionType(CORE.overlay.__code__, {**CORE.overlay.__globals__, 'START': F.SWITCH})
    replay = source.old.four_leg_engine()
    results, ledgers, events = {}, {}, {}
    for cfg, cost, slip, _ in groups:
        seam = carry_result['metrics'][cost]['since2022']['cutover']
        old, semis = sealed['jm8'][cost], sealed['v7'][cost]
        protected, _ = guard(raw[cost], cfg['states'], flag, CORE.RULES[F.z2_v11.CASE])
        choices = {CONTROL: (0., 0, 0.), **CASES}
        events[cost] = event_study(signal, prices, cfg['states'], {d: fsum(r.values()) > 0. for d, r in raw[cost].items()}, seam)
        results[cost], ledgers[cost] = {}, {}
        split = scored.index(seam) + 1
        for label, spec in choices.items():
            targets, actions = overlay(raw[cost], protected, cfg['states'], signal, seam, spec)
            goals = {d: {s: 2 * w for s, w in row.items()} for d, row in targets.items()}
            book, audit = replay(market, goals, slip, parent_targets=cfg['parent'], audit_start=begin, audit_stop=stop, **options)
            if book['status'] != 'complete' or audit['alerts']:
                raise ValueError(f'{cost} {label} 回放失败 {book["status"]}')
            hourly = {r['timestamp'] + CORE.HOUR: r['closing'] for r in audit['audit']}
            after = {d: hourly[sealed['closes'][d]] for d in scored if d >= seam}
            fee = F.z1.FEES[cost]
            charge = fee * (old[seam][1] + after[seam]['gross_leverage'])
            size = old[seam][0] / after[seam]['nav'] * (1. - charge)
            crypto = {d: old[d] if d <= seam else (after[d]['nav'] * size, after[d]['gross_leverage']) for d in days}
            sim, whole = F.evaluate(days, start, end, crypto, semis, fee)
            if label == CONTROL:
                frozen = earlier['metrics'][cost][CONTROL]['whole']
                assert all(isclose(whole[k], frozen[k], rel_tol=1e-12) for k in prior.carry.full.METRICS)
                baseline_nav = sim['nav'].copy()
                before = sim['leg'][:split].copy()
            else:
                assert np.allclose(sim['leg'][:split], before, rtol=1e-12, atol=1e-10)
            daily = np.diff(np.log(sim['nav'] / baseline_nav))
            top = int(np.argmax(daily))
            cumulative = fsum(daily)
            changed = [d for d in targets if targets[d] != baseline_targets[d]] if label != CONTROL else []
            if label == CONTROL:
                baseline_targets = targets
            windows = dict(post=(seam, end), **{k: (a or seam, b) for k, (a, b) in prior.SEGMENTS.items()})
            results[cost][label] = dict(whole=whole,
                outer={k: prior.score(scored, sim['nav'], a, b, sim['gross']) for k, (a, b) in windows.items()},
                crypto={k: prior.score(scored, [crypto[d][0] for d in scored], a, b) for k, (a, b) in windows.items()},
                relative=expm1(cumulative), top_day=scored[top + 1], relative_without_top_day=expm1(cumulative - daily[top]),
                proposed_actions=actions, changed_target_days=changed)
            ledgers[cost][label] = [dict(date=d, nav=float(n), crypto_equity=float(leg[0]), semi_equity=float(leg[1]),
                                         crypto_nav=crypto[d][0], target=goals.get(d) if d > seam else None)
                                    for d, n, leg in zip(scored, sim['nav'], sim['leg'], strict=True)]
        print(f'{cost} {len(choices)} 条连续账本复放完成', flush=True)
    return results, ledgers, events


def write_report(results, events):
    lines = ['# Z2 BTC 相对超量下跌', '',
             f'研究 {ID}@{VERSION}，以 {CONTROL} 为对照。既定 Z1 接管，Z2 加密 100%。',
             '减仓试验把 BTC 和另类币压力记忆分开。孤立超跌只弱化 BTC 分量，广泛下跌保留底部防守。修复时只提前释放 BTC 的记忆。',
             '事件以 7 个日历交易日的间隔去重；后续收益为市场观察。组合截至 2026-11-18，2026-07-29 前沿用 V7 代理。', '',
             '| 成本 | 版本 | 2022 起年化 | 接管后 Calmar | 原生累计 | 相对终值 | 去掉最大贡献日后相对终值 | 实质改仓日 |',
             '|---|---|---:|---:|---:|---:|---:|---:|']
    for cost, variants in results.items():
        for label, r in variants.items():
            lines.append(f"| {cost} | {label} | {r['whole']['cagr']:.2%} | {r['outer']['post']['calmar']:.3f} | "
                         f"{r['outer']['native']['total']:.2%} | {r['relative']:.3%} | {r['relative_without_top_day']:.3%} | {len(r['changed_target_days'])} |")
    lines += ['', '| 市场状态 | 事件 | 3 日有效样本 | BTC 三日收益中位 | BTC 相对篮子三日中位 | 7 日有效样本 | BTC 相对篮子七日中位 |',
              '|---|---|---:|---:|---:|---:|---:|']
    for scope, categories in events['main'].items():
        for category, rows in categories.items():
            samples = {n: [e['forward'][n] for e in rows if n in e['forward']] for n in (3, 7)}
            fmt = lambda n, key: f"{median(x[key] for x in samples[n]):.2%}" if samples[n] else '—'
            lines.append(f"| {scope} | {category} | {len(samples[3])} | {fmt(3, 'btc')} | {fmt(3, 'relative')} | {len(samples[7])} | {fmt(7, 'relative')} |")
    atomic_write(RUN / 'report.md', ('\n'.join(lines) + '\n').encode())


if __name__ == '__main__':
    try:
        run()
    except Exception as error:
        save(RUN, 'failed_run.json', dict(error=repr(error)))
        raise
