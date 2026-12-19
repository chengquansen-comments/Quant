"""Replay the frozen Z2 carry candidates under later crypto execution."""

from hashlib import sha256
from math import isclose
from pathlib import Path
from types import FunctionType, SimpleNamespace

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_carry_defense_comparison as comparison
from .backtest_catalog import catalog_lock, read_json
from .outer_research_study import save

ID, VERSION = 'z2-carry-execution-timing', '0.1.0'
RUN = comparison.RUN.parent / f'{ID}_20261205'
F, Z1, CORE, PRIOR = comparison.F, comparison.Z1, comparison.CORE, comparison.prior
BASE, RAW, RAMP3, LEAD = comparison.BASE, comparison.RAW, comparison.RAMP3, comparison.LEAD
GRADUAL = ('z2-carry-ramp-late5@0.1.0', 'z2-carry-ramp-standard5@0.1.0')
LEAD21 = comparison.structure.REFERENCE
BREADTH = tuple(comparison.BREADTH)
LABELS = (BASE, RAW, *BREADTH, RAMP3, *GRADUAL, LEAD, LEAD21)
REFERENCES = {**dict.fromkeys((*BREADTH, RAMP3, *GRADUAL), RAW), LEAD: RAMP3, LEAD21: RAMP3}
HOURS = (0, 1, 2)
EVENT_WINDOWS = {'jun02': ('2026-06-02', '2026-06-11'), 'nov10': ('2026-11-10', '2026-11-18'),
                 'jul14': ('2026-07-14', '2026-07-28'), 'oct01': ('2025-10-01', '2025-10-13')}


def execution_replay(builder, delay, first_delayed):
    """Use the frozen four-leg engine and move only the already-decided fill."""
    jm8 = builder.__globals__['jm8']
    module = jm8.study.book
    original = module.make_replay
    getsource = original.__globals__['inspect'].getsource

    def delayed_source(function):
        source = getsource(function)
        patches = (
            ('    last_gross = 0.\n', '    last_gross = 0.\n    pending_fill = None\n'),
            ('                fill(weights, equity, reduce_only=False)\n',
             f'                execution = stamp + ({delay * CORE.HOUR} if stamp >= {first_delayed} else 0)\n'
             '                pending_fill = (execution, weights)\n'),
            ('        audit = audit_start is not None and audit_start <= stamp < audit_stop\n',
             '        if pending_fill is not None and stamp == pending_fill[0]:\n'
             "            fill(pending_fill[1], opening['equity'], reduce_only=False)\n"
             '            pending_fill = None\n\n'
             '        audit = audit_start is not None and audit_start <= stamp < audit_stop\n'),
        )
        for before, after in patches:
            if source.count(before) != 1:
                raise ValueError(f'冻结撮合器片段变更 {before!r}')
            source = source.replace(before, after)
        return source

    compile_book = FunctionType(original.__code__, {**original.__globals__,
                                'inspect': SimpleNamespace(getsource=delayed_source)})
    patched_jm8 = SimpleNamespace(ratio=jm8.ratio,
                                  study=SimpleNamespace(book=SimpleNamespace(SYMBOLS=module.SYMBOLS, make_replay=compile_book)))
    return FunctionType(builder.__code__, {**builder.__globals__, 'jm8': patched_jm8})()


def load_frozen():
    path = comparison.RUN
    protocol, results = (read_json(path / n) for n in ('protocol.json', 'results.json'))
    binding = path.parent.with_name('backtest_catalog') / path.name / 'backtest_record.json'
    record = read_json(binding)
    assert record['fingerprint_sources']['协议 · protocol.json'] == results['protocol_sha256']
    hashes = {path / n: h for n, h in results['artifacts_sha256'].items()}
    hashes.update({path / n: h for n, h in record['artifacts_sha256'].items()})
    hashes.update({Z1.REPO / p: h for p, h in protocol['data_visibility']['evidence_sha256'].items()})
    Z1.verify_hashes(hashes)
    hashes.update({binding: Z1.digest(binding), Path(__file__): Z1.digest(Path(__file__))})
    return protocol, results, read_json(path / 'ledger.json'), hashes


def plans_for(raw, cfg, flags, signal, moves, sigma, bars, env, seam):
    regimes = cfg['states']
    plans, _ = comparison.make_targets(raw, regimes, flags, signal, seam)
    prices = {s: {day: close for day, close, *_ in (bars if s == 'HYPEUSDT' else env['daily'][s])} for s in CORE.ALTS}
    features = PRIOR.reversal_features(moves, flags, prices)
    pressure = {p: comparison.RAMP.pressure(moves, sigma, p) for p in ('vol-standard', 'vol-late')}
    for label in GRADUAL:
        plans[label], _ = PRIOR.targets_for(PRIOR.CASES[label], raw, plans[BASE], regimes, pressure, features, seam)
    plans[LEAD21], _ = comparison.structure.overlay(raw, plans[BASE], regimes, signal, seam,
                                                    comparison.structure.CASES[LEAD21])
    return plans


def frozen_match(plan, sim, fills, frozen):
    assert all({s: 2 * w for s, w in plan[d].items()} == row for d, row in frozen['full_exposure_targets'].items())
    daily = frozen['common_closes']
    legs = [[r['crypto_equity'], r['v7_equity']] for r in daily]
    assert np.allclose(sim['leg'], legs, rtol=1e-12, atol=1e-10)
    assert frozen['crypto_fills'] == fills


def relative_windows(row, ref):
    return {key: (1 + m['total']) / (1 + ref['outer'][key]['total']) - 1 for key, m in row['outer'].items()}


def trace_event(label, reference, sims, plan, scored, window):
    first, last = window
    start = max(i for i, day in enumerate(scored) if day < first)
    end = max(i for i, day in enumerate(scored) if day <= last)
    changed = [d for d in plan[label] if first <= d <= last and plan[label][d] != plan[reference][d]]
    relative = sims[label]['nav'] / sims[reference]['nav']
    return dict(mark_window=(scored[start], scored[end]), changed=changed,
                endpoint_relative=float(relative[end] / relative[start] - 1))


def run_study(groups, study_inputs, sealed, previous, frozen, prior_ledgers, runner):
    market, options, begin, raw, flags, signal, moves, sigma, bars, env = study_inputs
    days = sorted(sealed['closes'])
    scored = [d for d in days if comparison.START <= d <= comparison.END]
    stop = sealed['closes'][comparison.END]
    results, ledgers = {}, {}
    for cfg, cost, slip, _ in groups:
        seam = previous['metrics'][cost]['seam']
        split = scored.index(seam) + 1
        seam_close = sealed['closes'][seam]
        first_delayed = CORE.utc_stamp(seam) + 24 * CORE.HOUR
        plans = plans_for(raw[cost], cfg, flags, signal, moves, sigma, bars, env, seam)
        results[cost], ledgers[cost] = {}, {}
        for lag in HOURS:
            replay = execution_replay(runner, lag, first_delayed)
            rows, sims, ledger = {}, {}, {}

            def simulate(label, plan):
                try:
                    return comparison.replay_case(replay, market, options, cfg, slip, begin, stop, sealed,
                                                  days, scored, seam, Z1.FEES[cost], cost, plan)
                except ValueError as err:
                    raise ValueError(f'{cost}, {lag}h, {label} 失败 {err}') from err

            for label in LABELS:
                row, sim, crypto, fills = simulate(label, plans[label])
                rows[label], sims[label] = row, sim
                fills = [f for f in fills if seam_close <= f['timestamp'] < stop]
                assert all((f['timestamp'] - (lag * CORE.HOUR if f['timestamp'] >= first_delayed else 0))
                           % (24 * CORE.HOUR) == 20 * CORE.HOUR for f in fills)
                if lag == 0:
                    if label in frozen[cost]:
                        frozen_match(plans[label], sim, fills, frozen[cost][label])
                    else:
                        old = prior_ledgers[label][cost][label]
                        assert [r['date'] for r in old] == scored
                        assert np.allclose(sim['nav'], [r.get('nav', r.get('equity')) for r in old], rtol=1e-12)
                before = frozen[cost][BASE]['common_closes'][:split]
                assert np.allclose(sim['leg'][:split], [[r['crypto_equity'], r['v7_equity']] for r in before], rtol=1e-12)
                ledger[label] = dict(crypto_fills=fills, outer_transfers=sim['trades'],
                                     common_closes=[dict(date=d, equity=float(n), crypto_equity=float(leg[0]),
                                                         v7_equity=float(leg[1]), crypto_nav=c)
                                                   for d, n, leg, c in zip(scored, sim['nav'], sim['leg'], crypto, strict=True)])
            for label, ref in REFERENCES.items():
                row = rows[label]
                row['vs_reference'] = comparison.attribution(sims[label], sims[ref], scored)
                row['vs_reference']['windows'] = relative_windows(row, rows[ref])
                row['vs_carry'] = comparison.attribution(sims[label], sims[BASE], scored)
                row['event_intervals'] = {}
                if lag == 2:
                    continue
                events = ('jul14', 'oct01') if label in (LEAD, LEAD21) else ('jun02', 'nov10')
                for key in events:
                    evidence = trace_event(label, ref, sims, plans, scored, EVENT_WINDOWS[key])
                    changed = evidence['changed']
                    if changed:
                        alt_plan = plans[label] | {day: plans[ref][day] for day in changed}
                        alt, new, _, _ = simulate(f'{label}/{key}', alt_plan)
                        prefix = [i for i, day in enumerate(scored) if sealed['closes'][day] <= CORE.utc_stamp(changed[0])]
                        assert np.array_equal(sims[label]['leg'][prefix], new['leg'][prefix])
                        evidence.update(ablation=alt, relative_terminal_after_restoring_reference=new['nav'][-1] / sims[ref]['nav'][-1] - 1,
                                        relative_to_carry_after_restoration=new['nav'][-1] / sims[BASE]['nav'][-1] - 1,
                                        post_calmar_after_restoration_vs_reference=alt['outer']['post']['calmar'] - rows[ref]['outer']['post']['calmar'])
                    row['event_intervals'][key] = evidence
            results[cost][str(lag)], ledgers[cost][str(lag)] = rows, ledger
            print(f'{cost} 延迟 {lag} 小时，{len(rows)} 条连续账本核对通过', flush=True)
    return results, ledgers


def report(results):
    lines = ['# Z2 全额接管执行时钟敏感性', '', f'研究版本 `{ID}@{VERSION}`。'
             '沿用原接管与复利账本，策略版本均已冻结。对照 0 小时复现旧账本，另外测试延后 1 和 2 小时。',
             '接管日后仍在 UTC 20:00 冻结目标和漂移判断。到了执行小时，按该小时开盘、实际资金费和同档手续费滑点重放。'
             '纽约共同收盘与外层调拨时钟独立。若小时开盘恰逢纽约收盘，该笔仍属该收盘之后。', '',
             '减仓方案与同档时钟的无保护版比较。BTC 转配与同档 3 日渐进比较。真实合约重叠期为 2026-07-29 至 11-18。', '',
             '| 成本 | 版本 | 延后小时 | 接管后组合 Calmar | 重叠期组合累计 | 接管后加密回撤 | 组合终值相对各自对照 | 重叠期相对各自对照 |',
             '|---|---|---:|---:|---:|---:|---:|---:|']
    for cost, clocks in results.items():
        for label in LABELS:
            for lag, rows in clocks.items():
                r = rows[label]
                rel = r.get('vs_reference')
                terminal = f"{rel['terminal_relative']:+.3%}" if rel else '—'
                native = f"{rel['windows']['native']:+.3%}" if rel else '—'
                lines.append(f"| {cost} | `{label}` | {lag} | {r['outer']['post']['calmar']:.3f} | {r['outer']['native']['total']:.2%} | "
                             f"{r['crypto']['post']['drawdown']:.2%} | {terminal} | {native} |")
    lines += ['', '## 已知贡献集中阶段', '',
              '在预先指定的日期区间逐日恢复同档对照目标，再从起点复算。11 月区间对全部防守版本采用相同结束日。', '',
              '| 成本 | 版本 | 延后小时 | 历史区间 | 相对对照的区间累计 | 撤回后相对对照终值 | 撤回后组合 ΔCalmar |',
              '|---|---|---:|---|---:|---:|---:|']
    for cost, clocks in results.items():
        for lag in ('0', '1'):
            for label in REFERENCES:
                for event in clocks[lag][label]['event_intervals'].values():
                    if not event['changed']:
                        continue
                    first, last = event['mark_window']
                    lines.append(f"| {cost} | `{label}` | {lag} | {first} 至 {last} | {event['endpoint_relative']:+.3%} | "
                                 f"{event['relative_terminal_after_restoring_reference']:+.3%} | "
                                 f"{event['post_calmar_after_restoration_vs_reference']:+.3f} |")
    lines += ['', '所有行情均为已见历史。单小时成交是假设，独立前瞻及 Maker 成交待验证。', '']
    atomic_write(RUN / 'report.md', '\n'.join(lines).encode())


def run():
    previous_protocol, previous, frozen, hashes = load_frozen()
    source = jm8_v11.source_tool()
    hype, bars, _, _, groups = source.model.prior.fetch_all()
    env = groups[0][0]
    market, options, begin, raw = CORE.marks_for_outer(env, source, jm8_v11.verify_selection(), hype, bars, groups)
    sealed = read_json(Z1.MARKS)
    stop = sealed['closes'][comparison.END]
    market = {s: [r for r in rows if r[0] < stop] for s, rows in market.items()}
    raw = {cost: {d: w for d, w in data.items() if CORE.utc_stamp(d) < stop} for cost, data in raw.items()}
    flags = CORE.signals(env, bars)
    moves = comparison.RAMP.quorum.three_day_changes(env, bars)
    sigma = comparison.RAMP.causal_vol(moves)
    signal = comparison.structure.features(moves, flags, sigma)
    fingerprint = sha256(canonical([market, options, raw, flags, signal,
                                    {cost: (cfg['parent'], cfg['states']) for cfg, cost, _, _ in groups}])).hexdigest()
    assert fingerprint == previous_protocol['data_visibility']['replay_input_sha256']
    engine_builder = source.old.four_leg_engine
    book = engine_builder.__globals__['jm8'].study.book
    hourly = book.make_replay.__globals__['original']
    for module in (book, hourly):
        path = Path(module.__file__)
        hashes[path] = Z1.digest(path)
    prior_ledgers = {label: read_json((PRIOR.RUN if label in GRADUAL else comparison.structure.RUN) / 'ledger.json')
                     for label in (*GRADUAL, LEAD21)}
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=BASE, variants=LABELS,
                    capital=previous_protocol['capital'], costs=previous_protocol['costs'], windows=previous_protocol['windows'],
                    parameters=dict(inherited=previous_protocol['parameters'], neighborhoods={k: PRIOR.CASES[k] for k in GRADUAL},
                                    lead21=comparison.structure.CASES[LEAD21]),
                    execution=dict(delayed_hours=HOURS, from_day='接管日后', decision='UTC 20:00 冻结目标和漂移判断',
                                   delayed_fill='使用执行小时开盘与标记，保留真实资金费、滑点费用及共同收盘顺序'),
                    data_visibility=dict(evidence_class='已见历史', market_sha256=fingerprint,
                                         evidence_sha256={p.relative_to(Z1.REPO).as_posix(): h for p, h in hashes.items()}),
                    comparisons=REFERENCES, event_windows=EVENT_WINDOWS,
                    scoring='同一时钟同一成本下比较真实合约重叠期和接管后 Calmar、终值及加密回撤。针对上轮集中阶段，在 0 和 1 小时档撤回预先固定区间内的差异目标并重算。')
    inputs = market, options, begin, raw, flags, signal, moves, sigma, bars, env
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
        if (RUN / 'results.json').exists():
            data = read_json(RUN / 'results.json')
            Z1.verify_hashes({RUN / 'protocol.json': data['protocol_sha256'],
                              **{RUN / n: h for n, h in data['artifacts_sha256'].items()}})
            return
        results, ledgers = run_study(groups, inputs, sealed, previous, frozen, prior_ledgers, engine_builder)
        jm8_v11.write_frozen(RUN / 'ledger.json', ledgers)
        report(results)
        jm8_v11.write_frozen(RUN / 'results.json', dict(strategy_id=ID, strategy_version=VERSION, metrics=results,
                            protocol_sha256=Z1.digest(RUN / 'protocol.json'),
                            artifacts_sha256={n: Z1.digest(RUN / n) for n in ('ledger.json', 'report.md')}))
    print(RUN / 'report.md', flush=True)


if __name__ == '__main__':
    try:
        run()
    except Exception as error:
        if (RUN / 'protocol.json').exists() and not (RUN / 'results.json').exists():
            save(RUN, 'failed_run.json', dict(error=repr(error), protocol_sha256=Z1.digest(RUN / 'protocol.json')))
        raise
