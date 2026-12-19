"""Compare frozen Z2 overlays on the same continuous Z1-to-Z2 replay."""

from dataclasses import asdict
from hashlib import sha256
from math import expm1, fsum, isclose
from pathlib import Path
from types import FunctionType

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_bottom_reversal_carry as prior, z2_btc_alt_structure_check as structure
from . import z2_crypto_bottom_event_ablation as old_ablation
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-carry-defense-comparison', '0.1.0'
F, CORE, CARRY, RAMP = prior.F, prior.CORE, prior.carry, prior.ramp
Z1 = F.z1
RUN = prior.RUN.parent / f'{ID}_20261205'
BASE, RAMP3 = CARRY.COSTED, structure.structure.CONTROL
RAW, LEAD = 'z2-carry-no-bottom-defense@0.1.0', 'z2-structure-lead15@0.1.0'
BREADTH = {f'z2-carry-floor-breadth-cut{cut}-d5@0.1.0': f'z2-floor-breadth-cut{cut}-d5@0.1.0'
           for cut in (100, 75)}
ABLATION_BASE = {**dict.fromkeys(BREADTH, RAW), RAMP3: RAW, LEAD: RAMP3}
START, END = F.WINDOWS['since2022']


def evidence():
    _, _, hashes = F.z2_v11.frozen_evidence()
    registry = F.z2.REGISTRATION.parent / 'Z2-research-carry-v0.1.0.json'
    approved = read_json(registry)
    assert approved['baseline'] == BASE and approved['parameters']['crypto_scale'] == 1.
    hashes.update({Z1.REPO / path: stamp for path, stamp in approved['evidence'].items()})
    archives = {}
    for folder in (CARRY.RUN, prior.RUN, structure.structure.RUN, structure.RUN, CORE.RUN, old_ablation.RUN):
        binding = folder.parent.with_name('backtest_catalog') / folder.name / 'backtest_record.json'
        path = folder / 'results.json'
        data = read_json(path)
        catalog = {folder / n: h for n, h in read_json(binding)['artifacts_sha256'].items()}
        assert catalog[folder / 'protocol.json'] == data['protocol_sha256']
        Z1.verify_hashes(catalog)
        own = {folder / n: h for n, h in data.get('artifacts_sha256', {}).items()}
        Z1.verify_hashes(own)
        hashes.update({**catalog, **own, binding: Z1.digest(binding)})
        archives[folder] = data
    source_rules = read_json(CORE.RUN / 'protocol.json')['variants']
    assert all(source_rules[rule] == asdict(CORE.RULES[rule]) for rule in BREADTH.values())
    Z1.verify_hashes(hashes)
    code = (prior, CORE, RAMP, RAMP.quorum, structure, structure.structure, structure.REPLAY, F, F.engine)
    hashes.update({p: Z1.digest(p) for p in (registry, Path(__file__), *(Path(m.__file__) for m in code))})
    return archives, approved, {p.relative_to(Z1.REPO).as_posix(): h for p, h in hashes.items()}


def episode_blocks(changed):
    blocks = []
    for day in changed:
        if not blocks or CORE.utc_stamp(day) - CORE.utc_stamp(blocks[-1][-1]) > 24 * CORE.HOUR:
            blocks.append([])
        blocks[-1].append(day)
    return blocks


def make_targets(raw, regimes, flags, signal, seam):
    guard = FunctionType(CORE.overlay.__code__, {**CORE.overlay.__globals__, 'START': F.SWITCH})
    fixed, registered_events = guard(raw, regimes, flags, CORE.RULES[F.z2_v11.CASE])
    prefix = {d: fixed[d] for d in raw if d <= seam}
    after = {d: row for d, row in raw.items() if d > seam}
    plans = {BASE: fixed, RAW: prefix | after}
    episodes = {BASE: registered_events}
    for label, original in BREADTH.items():
        rule = CORE.RULES[original]
        edited, episodes[label] = guard(after, regimes, flags, rule)
        plans[label] = prefix | edited
    plans[RAMP3], _ = structure.overlay(raw, fixed, regimes, signal, seam, (0., 0, 0.))
    plans[LEAD], _ = structure.overlay(raw, fixed, regimes, signal, seam, structure.CASES[LEAD])
    assert all(list(plan) == list(raw) for plan in plans.values())
    return plans, episodes


def replay_case(replay, market, options, cfg, slip, begin, stop, sealed, days, scored, seam, fee, cost, targets):
    goals = {d: {s: 2 * w for s, w in row.items()} for d, row in targets.items()}
    book, trace = replay(market, goals, slip, parent_targets=cfg['parent'], audit_start=begin,
                         audit_stop=stop, **options)
    if book['status'] != 'complete' or trace['alerts']:
        detail = trace['alerts'][:1] or {k: v for k, v in book.items() if k not in ('ledger', 'fills', 'targets')}
        raise ValueError(f'{cost} 回放失败 {book["status"]} {detail}')
    hourly = {row['timestamp'] + CORE.HOUR: row['closing'] for row in trace['audit']}
    after = {d: hourly[sealed['closes'][d]] for d in scored if d >= seam}
    old, semis = sealed['jm8'][cost], sealed['v7'][cost]
    charge = fee * (old[seam][1] + after[seam]['gross_leverage'])
    size = old[seam][0] / after[seam]['nav'] * (1. - charge)
    crypto = {d: old[d] if d <= seam else (after[d]['nav'] * size, after[d]['gross_leverage']) for d in days}
    sim, whole = F.evaluate(days, START, END, crypto, semis, fee)
    windows = dict(post=(seam, END), **{k: (a or seam, b) for k, (a, b) in prior.SEGMENTS.items()})
    crypto_nav = [crypto[d][0] for d in scored]
    outer = {k: prior.score(scored, sim['nav'], a, b, sim['gross']) for k, (a, b) in windows.items()}
    sleeve = {k: prior.score(scored, crypto_nav, a, b) for k, (a, b) in windows.items()}
    return dict(whole=whole, outer=outer, crypto=sleeve), sim, crypto_nav, book['fills']


def attribution(candidate, control, scored):
    daily = np.diff(np.log(candidate['nav'] / control['nav']))
    top = int(np.argmax(daily))
    total = fsum(daily)
    return dict(terminal_relative=expm1(total), top_date=scored[top + 1],
                top_relative=expm1(daily[top]), without_top_day=expm1(total - daily[top]))


def compare(source, groups, market, options, begin, stop, sealed, raw, flags, signal, archives):
    days = sorted(sealed['closes'])
    scored = [d for d in days if START <= d <= END]
    replay = source.old.four_leg_engine()
    results, ledgers = {}, {}
    for cfg, cost, slip, _ in groups:
        carry_metrics = archives[CARRY.RUN]['metrics'][cost]['since2022']
        seam = carry_metrics['cutover']
        cut = scored.index(seam) + 1
        fee = Z1.FEES[cost]
        plans, triggers = make_targets(raw[cost], cfg['states'], flags, signal, seam)
        apply = lambda targets: replay_case(replay, market, options, cfg, slip, begin, stop, sealed,
                                            days, scored, seam, fee, cost, targets)
        frozen_ledgers = {
            BASE: read_json(CARRY.RUN / 'ledger.json')[cost]['since2022'][BASE],
            **{label: rows for label, rows in read_json(prior.RUN / 'ledger.json')[cost].items() if label in (RAW, RAMP3)},
            LEAD: read_json(structure.RUN / 'ledger.json')[cost][LEAD],
        }
        rows, sims, ledger = {}, {}, {}
        for label, targets in plans.items():
            row, sim, nav, fills = apply(targets)
            rows[label], sims[label] = row, sim
            assert np.allclose(sim['leg'][:cut], sims[BASE]['leg'][:cut], rtol=1e-12, atol=1e-10)
            if label in frozen_ledgers:
                frozen = frozen_ledgers[label]
                assert [r['date'] for r in frozen] == scored
                assert np.allclose(sim['nav'], [r.get('nav', r.get('equity')) for r in frozen], rtol=1e-12)
                assert np.allclose(sim['leg'][:, 1], [r.get('semi_equity', r.get('semiconductor_equity'))
                                                     for r in frozen], rtol=1e-12)
            ledger[label] = dict(common_closes=[dict(date=d, equity=float(n), crypto_equity=float(leg[0]),
                                                     v7_equity=float(leg[1]), crypto_nav=c)
                                               for d, n, leg, c in zip(scored, sim['nav'], sim['leg'], nav, strict=True)],
                                 full_exposure_targets={d: {s: 2 * w for s, w in v.items()} for d, v in targets.items() if d > seam},
                                 crypto_fills=[r for r in fills if sealed['closes'][seam] <= r['timestamp'] < stop],
                                 outer_transfers=sim['trades'])
        results[cost] = dict(seam=seam, allocation_date=carry_metrics['allocation_date'],
                             crypto_weight_at_seam=carry_metrics['crypto_weight'], variants=rows)
        ledgers[cost] = ledger
        for label, row in rows.items():
            row['vs_carry'] = attribution(sims[label], sims[BASE], scored)
            if label == RAW:
                continue
            ref = ABLATION_BASE.get(label, RAW)
            eligible = [d for d, raw_row in plans[ref].items() if d > seam and (
                (raw_row[CORE.BTC] == 0. and fsum(raw_row[s] for s in CORE.ALTS) > 0.) if label == LEAD
                else cfg['states'][d] in CORE.BOTTOM and fsum(raw_row.values()) > 0.)]
            changed = [d for d in plans[label] if d > seam and plans[label][d] != plans[ref][d]]
            assert set(changed) <= set(eligible)
            assert all(d in (signal if label in (RAMP3, LEAD) else flags) for d in eligible)
            attributed = [(e, [d for d in changed if e['start'] <= d < (e['released'] or '9999')])
                          for e in triggers.get(label, [])]
            actual_triggers = [e for e, block in attributed if block]
            blocks = [block for _, block in attributed if block] if label in triggers else episode_blocks(changed)
            assert [d for block in blocks for d in block] == changed
            fill_stamps = {f['timestamp'] for f in ledger[label]['crypto_fills']}
            fill_days = [d for d in changed if any(CORE.utc_stamp(d) <= t < CORE.utc_stamp(d) + 24 * CORE.HOUR for t in fill_stamps)]
            row['coverage'] = dict(reference=ref, eligible_days=eligible, changed_days=changed, events=blocks,
                                   fill_days=fill_days, recorded_triggers=actual_triggers,
                                   native_changed_days=[d for d in changed if d >= F.NATIVE],
                                   native_eligible_days=[d for d in eligible if d >= F.NATIVE],
                                   native_events=[b for b in blocks if b[-1] >= F.NATIVE],
                                   native_new_events=[b for b in blocks if b[0] >= F.NATIVE])
            row['vs_overlay_reference'] = attribution(sims[label], sims[ref], scored)
            if label == BASE:
                continue
            outcomes = []
            for block in blocks:
                restored = plans[label] | {d: plans[ref][d] for d in block}
                reduced, sim, _, _ = apply(restored)
                prefix = [i for i, d in enumerate(scored) if sealed['closes'][d] <= CORE.utc_stamp(block[0])]
                assert np.array_equal(sim['leg'][prefix], sims[label]['leg'][prefix])
                outcomes.append(dict(start=block[0], through=block[-1], changed_days=block,
                                     vs_reference=attribution(sim, sims[ref], scored), metrics=reduced,
                                     delta_post_calmar=reduced['outer']['post']['calmar'] - rows[ref]['outer']['post']['calmar'],
                                     delta_crypto_calmar=reduced['crypto']['post']['calmar'] - rows[ref]['crypto']['post']['calmar']))
            row['episode_ablation'] = outcomes
            print(f'{cost} {label} 逐段复算 {len(outcomes)} 次', flush=True)
    return results, ledgers


def write_report(protocol, result):
    lines = ['# Z2 全额连续账本防守比较', '', f'研究版本 `{ID}@{VERSION}`。所有评分均来自已见历史。',
             f'组合从 {START} 起算，于 2025-09-04 的纽约共同收盘承接 Z1 原资本份额，复算截至 {END}。'
             f'真实合约重叠窗口为 {F.NATIVE} 至 {END}，在原连续路径上计量。此前半导体侧使用冻结 V7 代理。',
             '组合用纽约共同收盘计价。触发按 UTC 20:00 的日线时钟统计，周末纳入。主／压力加密单边含费成本 10／30 基点，'
             '资金费使用历史结算。组合调拨和一次迁仓沿用同档 10／30 基点。', '',
             '## 同窗绩效', '',
             '| 成本 | 策略版本 | 2022 起年化 | 2022 起最大回撤 | 接管后组合 Calmar | 原生累计 | 原生回撤 | 接管后加密年化 | 接管后加密回撤 | 相对迁仓基准终值 |',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for cost, data in result.items():
        for label, row in data['variants'].items():
            whole, post, native, coin = row['whole'], row['outer']['post'], row['outer']['native'], row['crypto']['post']
            lines.append(f"| {cost} | `{label}` | {whole['cagr']:.2%} | {whole['drawdown']:.2%} | {post['calmar']:.3f} | "
                         f"{native['total']:.2%} | {native['drawdown']:.2%} | {coin['cagr']:.2%} | {coin['drawdown']:.2%} | "
                         f"{row['vs_carry']['terminal_relative']:+.3%} |")
    lines += ['', '## 触发覆盖', '',
              '全额无保护版是减仓动作的参照，3 日渐进版是 BTC 转配动作的参照。渐进减仓或转配连续改目标的日期算一段。'
              '同步破位按原策略触发阶段计数。同日模型成交包含原策略例行动作，逐次剔除用于分辨策略贡献。', '',
              '| 成本 | 策略版本 | 适用日 | 改目标日 | 改目标且有模拟成交日 | 阶段 | 原生适用日 | 原生改目标日 | 原生涉及阶段（新发） |',
              '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for cost, data in result.items():
        for label, row in data['variants'].items():
            if label == RAW:
                continue
            c = row['coverage']
            lines.append(f"| {cost} | `{label}` | {len(c['eligible_days'])} | {len(c['changed_days'])} | {len(c['fill_days'])} | "
                         f"{len(c['events'])} | {len(c['native_eligible_days'])} | {len(c['native_changed_days'])} | "
                         f"{len(c['native_events'])}（{len(c['native_new_events'])}） |")
    lines += ['', '## 单事件敏感性', '',
              '逐次恢复一个阶段的参照目标后，从起点重新模拟成交、资金费和组合调拨。'
              '相对终值最低的剔除和接管后最差 Calmar 分别报告。最大贡献日诊断直接从原路径删除该日配对对数收益。', '',
              '| 成本 | 策略版本 | 原相对终值 | 最大贡献日 | 删该日后相对终值 | 最伤终值的剔除起日 | 剔除后相对终值 | 最差剩余组合 ΔCalmar（起日） | 最差剩余加密 ΔCalmar（起日） |',
              '|---|---|---:|---|---:|---|---:|---:|---:|']
    for cost, data in result.items():
        for label in ABLATION_BASE:
            row = data['variants'][label]
            att, checks = row['vs_overlay_reference'], row['episode_ablation']
            terminal = min(checks, key=lambda r: r['vs_reference']['terminal_relative'])
            worst = min(checks, key=lambda r: r['delta_post_calmar'])
            coin = min(checks, key=lambda r: r['delta_crypto_calmar'])
            lines.append(f"| {cost} | `{label}` | {att['terminal_relative']:+.3%} | {att['top_date']} | "
                         f"{att['without_top_day']:+.3%} | {terminal['start']} | {terminal['vs_reference']['terminal_relative']:+.3%} | "
                         f"{worst['delta_post_calmar']:+.3f}（{worst['start']}） | {coin['delta_crypto_calmar']:+.3f}（{coin['start']}） |")
    lines += ['', '## 前瞻观察', '', protocol['forward_observation'],
              '已登记 Z2 v1.1.0 的半仓和原生 252 日预热是另一口径。此处迁仓基准是同一保护逻辑的全额连续账本。', '']
    atomic_write(RUN / 'report.md', '\n'.join(lines).encode())


def run():
    archives, approved, hashes = evidence()
    print('原协议、研究产物和目录绑定摘要核对通过', flush=True)
    source = jm8_v11.source_tool()
    hype, bars, _, _, groups = source.model.prior.fetch_all()
    env = groups[0][0]
    market, options, begin, raw = CORE.marks_for_outer(env, source, jm8_v11.verify_selection(), hype, bars, groups)
    sealed = read_json(Z1.MARKS)
    stop = sealed['closes'][END]
    market = {s: [r for r in rows if r[0] < stop] for s, rows in market.items()}
    raw = {cost: {d: row for d, row in data.items() if CORE.utc_stamp(d) < stop} for cost, data in raw.items()}
    assert all(list(data)[-1] == END for data in raw.values())
    flags = CORE.signals(env, bars)
    moves = RAMP.quorum.three_day_changes(env, bars)
    sigma = RAMP.causal_vol(moves)
    signal = structure.features(moves, flags, sigma)
    prefix = dict(list(moves.items())[:-30])
    assert all(signal[d] == v for d, v in structure.features(prefix, flags, RAMP.causal_vol(prefix)).items())
    cutovers = {cost: archives[CARRY.RUN]['metrics'][cost]['since2022']['cutover'] for cost in raw}
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=BASE, variants=[RAW, *BREADTH, RAMP3, LEAD],
                    capital=dict(outer=Z1.SEED, crypto_replay_seed=options['seed']),
                    windows=dict(full=(START, END), cutovers=cutovers, segments=prior.SEGMENTS),
                    parameters=dict(migration=approved['parameters'], breadth={k: dict(source=v, **asdict(CORE.RULES[v])) for k, v in BREADTH.items()},
                                    graduated=dict(pressure=RAMP.GRIDS['vol-late'], trailing_three_day_returns=60,
                                                   exclude_current_overlap_days=3, retention_memory_days=3, recovery_per_day=.25),
                                    rotation=dict(days=15, positive_btc=True, log_relative_full_at=np.log1p(.08), max_share=.30)),
                    costs=dict(outer=Z1.FEES, migration=approved['costs']['one_off'], crypto_fee=.0005,
                               crypto_slippage={cost: slip for _, cost, slip, _ in groups}, funding='实际费率'),
                    execution=approved['execution'] + ' 加密 UTC 20:00 日线决策和原逐小时仿真。资金复利沿用原账本。',
                    data_visibility=dict(evidence_class='已见历史', v7_native_from=F.NATIVE, end=END, evidence_sha256=hashes,
                                         replay_input_sha256=sha256(canonical([market, options, raw, flags, signal,
                                             {cost: (cfg['parent'], cfg['states']) for cfg, cost, _, _ in groups}])).hexdigest()),
                    scoring='逐成本比较原生短窗、接管后 Calmar、加密回撤、终值和最差七共同收盘日。逐次撤回一个实际改目标阶段，保留其余阶段并全账本复跑。',
                    ablation_reference=ABLATION_BASE,
                    forward_observation='独立前瞻待采集。观察从本协议封存后首个可用共同收盘开始，沿用冻结版本与双成本。建议观察至少 90 个自然日，并分别累计至少 3 个独立适用阶段，记录原生窗口累计、加密回撤和逐事件贡献。历史及迟到的已见数据仍归原历史。')
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
        print('比较协议已封存', flush=True)
        if (RUN / 'results.json').exists():
            existing = read_json(RUN / 'results.json')
            Z1.verify_hashes({RUN / 'protocol.json': existing['protocol_sha256'],
                              **{RUN / n: h for n, h in existing['artifacts_sha256'].items()}})
            return
        result, ledgers = compare(source, groups, market, options, begin, stop, sealed, raw, flags, signal, archives)
        jm8_v11.write_frozen(RUN / 'ledger.json', ledgers)
        write_report(protocol, result)
        jm8_v11.write_frozen(RUN / 'results.json', dict(strategy_id=ID, strategy_version=VERSION, metrics=result,
                            protocol_sha256=Z1.digest(RUN / 'protocol.json'),
                            artifacts_sha256={n: Z1.digest(RUN / n) for n in ('ledger.json', 'report.md')}))
    print(RUN / 'report.md', flush=True)


if __name__ == '__main__':
    run()
