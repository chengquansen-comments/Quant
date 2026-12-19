"""Three-leg Z2 crash research using only BTC, ETH and SOL."""

from hashlib import sha256
from math import fsum, isclose
from pathlib import Path
from statistics import mean, stdev
from types import FunctionType

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8, jm8_v11

from . import z2_carry_crash_events as crashes, z2_crypto_shock_ramp as ramp
from .backtest_catalog import catalog_lock, read_json
from .outer_research_study import save

ID, VERSION = 'z2-nohype-left-defense', '0.1.0'
RUN = crashes.RUN.parent / f'{ID}_20261205'
F, Z1, CORE = crashes.F, crashes.Z1, crashes.CORE
BTC, ETH, SOL = 'BTCUSDT', 'ETHUSDT', 'SOLUSDT'
SYMBOLS = BTC, ETH, SOL
OPEN, START = '2020-10-04', '2021-01-01'
TRAIN_END, HYPE_START = '2024-01-01', '2025-05-31'
THROUGH = crashes.LAST_SIGNAL
BASE = f'z2-nohype-jm8@{VERSION}'
CASES = {name: f'z2-nohype-{name}@{VERSION}' for name in (
    'shock10', 'ramp3', 'ema-breadth50', 'ema-early75', 'ema-early50', 'ema-slow75',
    'ema-tiered', 'sma10-peak75', 'ema-early75-ramp3', 'static-early75', 'static-early75-ramp3')}
LEFT_CASES = tuple(CASES[k] for k in ('ema-breadth50', 'ema-early75', 'ema-early50', 'ema-slow75',
                                      'ema-tiered', 'sma10-peak75', 'ema-early75-ramp3'))
WINDOWS = {'full': (START, THROUGH), 'up_to_2023': (START, TRAIN_END),
           'pre_hype': (START, HYPE_START), '2024_to_pre_hype': (TRAIN_END, HYPE_START),
           'still_three_legs': (HYPE_START, THROUGH)}
SCREENS = {'primary': (.08, .10), 'severe': (.10, .12)}


def inputs():
    record = read_json(jm8.REGISTRATION)
    assert record['version'] == '1.0.0' and record['windows']['full'][0] == OPEN + ' 20:00'
    evidence = {jm8.ROOT / n: h for n, h in record['evidence_sha256'].items()}
    archive = crashes.RUN
    crash_result = read_json(archive / 'results.json')
    extension = archive / 'extension_market.json'
    evidence.update({archive / 'protocol.json': crash_result['protocol_sha256'],
                     extension: crash_result['artifacts_sha256'][extension.name]})
    Z1.verify_hashes(evidence)
    extension_data = read_json(extension)
    assert sha256(canonical(extension_data)).hexdigest() == read_json(archive / 'protocol.json')['data_visibility']['extension_sha256']
    snap = crashes.SNAP
    state = read_json(snap / 'state.json')
    assert state['checked_latest_decision_utc'].startswith(THROUGH + 'T20:00')
    source = jm8_v11.source_tool()
    load = source.old.load_jm8
    env, _, _, _ = next(FunctionType(load.__code__, {**load.__globals__, 'SNAP': snap, 'STOP': CORE.utc_stamp(THROUGH)})())
    assert set(env['hourly']) == set(SYMBOLS)
    starts = {s: env['hourly'][s][-1][0] + CORE.HOUR for s in SYMBOLS}
    crashes.append_market(starts, {s: extension_data[s] for s in SYMBOLS}, env, [], [])
    market = env['hourly']
    assert all([r[0] for r in market[s]] == list(range(CORE.utc_stamp(OPEN), crashes.END, CORE.HOUR)) for s in SYMBOLS)
    frozen = read_json(jm8.EVIDENCE / 'targets.json')['full']
    raw = {}
    for cost, slip in record['slippage'].items():
        shadow, _ = env['engine'](market, env['plan'], slip, parent_targets=env['parent'], **env['opts'])
        assert shadow['status'] == 'complete'
        cap = jm8.ratio.tail.build_targets(env['raw'], env['measures'], shadow['ledger'], env['tail'])
        extended = jm8.ratio.early.overlay(jm8.ratio.apply_absolute_caps(env['plan'], env['raw'], cap), env['rsi'])
        archive_end = max(frozen[cost])
        raw[cost] = frozen[cost] | {d: row for d, row in extended.items() if d > archive_end}
        assert list(raw[cost])[-1] == THROUGH and all(set(v) == set(SYMBOLS) for v in raw[cost].values())
    snapshots = [snap / 'state.json', snap / 'replay_diagnostic.py', *(snap / (n + '.json') for n in state['stage_manifest'])]
    evidence.update({p: Z1.digest(p) for p in [jm8.REGISTRATION, Path(__file__), Path(crashes.__file__),
                                              Z1.REPO / 'docs/策略数学引擎.md', *snapshots]})
    return record, env, market, raw, evidence


def indicators(prices):
    dates = sorted(set.intersection(*(set(prices[s]) for s in SYMBOLS)))
    assert all(CORE.utc_stamp(b) - CORE.utc_stamp(a) == 24 * CORE.HOUR for a, b in zip(dates, dates[1:]))
    closes = {s: [prices[s][d] for d in dates] for s in SYMBOLS}

    def ema(symbol, n):
        values = closes[symbol]
        line = [values[0]]
        for price in values[1:]:
            line.append(line[-1] + 2 / (n + 1) * (price - line[-1]))
        return line

    fast, mid, slow, slower = (ema(BTC, n) for n in (10, 30, 15, 45))
    eth, sol = ema(ETH, 24), ema(SOL, 18)
    btc = closes[BTC]
    changes = {s: [0.] * 3 + [b / a - 1. for a, b in zip(v, v[3:])] for s, v in closes.items()}
    prior_high = [0.] * 60 + [max(btc[i - 60:i]) for i in range(60, len(dates))]
    out = {}
    for i, day in enumerate(dates[70:], start=70):
        e, s = closes[ETH][i] / eth[i] < 1, closes[SOL][i] / sol[i] < 1
        b = btc[i] / mid[i] < 1
        early = btc[i] / fast[i] < 1 and fast[i] / mid[i] < fast[i - 5] / mid[i - 5] and (e or s)
        early_slow = btc[i] / slow[i] < 1 and slow[i] / slower[i] < slow[i - 5] / slower[i - 5] and (e or s)
        near_high = any(btc[j] / prior_high[j] >= .98 for j in range(i - 10, i))
        ma10 = mean(btc[i - 9:i + 1])
        peak = near_high and btc[i] / prior_high[i] <= .97 and btc[i] / ma10 < 1
        pressures = {s: -change[i] / max(stdev(change[i - 63:i - 3]), 1e-6) for s, change in changes.items()}
        ramp_pressure = max(pressures[BTC], min(pressures[ETH], pressures[SOL]))
        out[day] = dict(early=early, early_slow=early_slow, breadth=b and (e or s), full_breadth=b and e and s,
                        peak=peak, btc_close=btc[i], recovery=btc[i] / ma10 > 1,
                        shock=changes[BTC][i] <= -.08 and changes[ETH][i] <= -.10 and changes[SOL][i] <= -.10,
                        pressure=ramp.ramp(ramp_pressure, 1.25, 3.))
    return out


def ema_retention(raw, flags, rule, keep):
    active, misses = False, 0
    values = {}
    for day, row in raw.items():
        if day < START or not fsum(row.values()):
            active, misses = False, 0
        elif flags[day][rule]:
            active, misses = True, 0
        elif active:
            misses += 1
            active = misses < 2
        values[day] = keep if active else 1.
    return values


def plans(raw, flags, states):
    shock_set = {d: {**f, 'relative_volume': None, 'z10': None, 'breaking_alts': None} for d, f in flags.items()}
    shock = FunctionType(CORE.overlay.__code__, {**CORE.overlay.__globals__, 'START': START})
    reactive, _ = shock(raw, states, shock_set, CORE.Rule('shock', 0., 10, 2))
    apply_ramp = FunctionType(ramp.overlay.__code__, {**ramp.overlay.__globals__, 'core': type('Clock', (), {
        'START': START, 'BOTTOM': CORE.BOTTOM})})
    graduated, retained = apply_ramp(raw, states, {d: row['pressure'] for d, row in flags.items()}, 1., 3)
    coeff = {'ema-breadth50': ema_retention(raw, flags, 'breadth', .50),
             'ema-early75': ema_retention(raw, flags, 'early', .75),
             'ema-early50': ema_retention(raw, flags, 'early', .50),
             'ema-slow75': ema_retention(raw, flags, 'early_slow', .75),
             'sma10-peak75': ema_retention(raw, flags, 'peak', .75)}
    tier = ema_retention(raw, flags, 'full_breadth', .50)
    coeff['ema-tiered'] = {d: min(tier[d], coeff['ema-early75'][d]) for d in raw}
    coeff['ema-early75-ramp3'] = {d: min(retained[d], coeff['ema-early75'][d]) for d in raw}
    train = {d: fsum(w.values()) for d, w in raw.items() if START <= d < TRAIN_END}
    static = {f'static-{k.removeprefix("ema-")}': fsum(v * coeff[k][d] for d, v in train.items()) / fsum(train.values())
              for k in ('ema-early75', 'ema-early75-ramp3')}
    coeff.update({k: {d: v if d >= START else 1. for d in raw} for k, v in static.items()})
    targets = {BASE: raw, CASES['shock10']: reactive, CASES['ramp3']: graduated}
    targets.update({CASES[k]: {d: {s: w * scaled[d] for s, w in row.items()} for d, row in raw.items()}
                    for k, scaled in coeff.items()})
    assert all(all(0 <= row[s] <= raw[d][s] for s in SYMBOLS) for plan in targets.values() for d, row in plan.items())
    return targets, static


def evaluate(engine, env, market, targets, slip, start):
    book, audit = engine(market, targets, slip, parent_targets=env['parent'], audit_start=start - CORE.HOUR,
                         audit_stop=crashes.END, **env['opts'])
    if book['status'] != 'complete' or audit['alerts']:
        raise ValueError(f'资金账本异常 {book["status"]}, {book.get("margin_event")}, {audit["alerts"][:1]}')
    closing = [row['closing'] for row in audit['audit']]
    hourly = (np.array([r['nav'] for r in closing]), np.array([r['gross_leverage'] for r in closing]))
    daily = book['ledger']
    results = {}
    for label, (a, b) in WINDOWS.items():
        sampled = [row for row in daily if a <= row['date'] <= b]
        unique = len({r['timestamp'] for r in book['fills'] if CORE.utc_stamp(a) <= r['timestamp'] < CORE.utc_stamp(b)})
        m = F.engine.nav_stats([r['nav'] for r in sampled], [r['date'] for r in sampled], annual=365.)
        span = (CORE.utc_stamp(b) - CORE.utc_stamp(a)) / (24 * CORE.HOUR)
        results[label] = dict(m, rebalances=unique, rebalances_per_year=unique * 365.25 / span)
    return book, audit, hourly, results


def event_results(windows, paths, times):
    out = {}
    for name, events in windows.items():
        rows = []
        for e in events:
            outcome = {cost: {k: crashes.assess(e, path, model[BASE], times) for k, path in model.items()}
                       for cost, model in paths.items()}
            rows.append(dict(**e, costs=outcome))
        summary = {}
        for k in (BASE, *CASES.values()):
            active = [r['costs'] for r in rows if all(r['costs'][c][k]['base_exposed'] for c in paths)]
            summary[k] = dict(positioned=len(active), improved=sum(all(r[c][k]['avoided_drawdown'] >= .01 for c in paths) for r in active),
                              worsened=sum(all(r[c][k]['avoided_drawdown'] <= -.01 for c in paths) for r in active),
                              early=sum(all(r[c][k]['cut_phase'] in ('before_breach', 'start') for c in paths) for r in active),
                              worst={c: max(r[c][k]['max_drawdown'] for r in active) for c in paths})
        out[name] = dict(events=rows, summary=summary)
    return out


def major_episode(targets, base, path, reference, times):
    changed = [d for d, row in targets.items() if row != base[d]]
    blocks = crashes.C.episode_blocks(changed)
    relative = path[0] / reference[0]

    def contribution(block):
        i = int(np.searchsorted(times, CORE.utc_stamp(block[0])))
        j = min(len(times) - 1, int(np.searchsorted(times, CORE.utc_stamp(block[-1]) + 24 * CORE.HOUR)))
        return relative[j] / relative[i] - 1.

    return max(blocks, key=contribution), len(blocks)


def write_report(metrics, events, ablations, selected, static):
    lines = ['# Z2 无 HYPE 三腿左侧防守', '', f'研究 `{ID}@{VERSION}`。使用冻结 JM8 v1.0.0 的 BTC／ETH／SOL 原目标。'
             '2020 年 10 月连续建账，2021 年 1 月起启用研究覆盖。2026 年 11 月 19 日前沿用冻结目标，尾段复用已核对延伸信号。',
             '加密子仓年化、回撤与 Calmar 按 UTC 20:00 日终记录，事件按小时标记，观察到北京时间 2026-12-05 16:00。'
             '事件先由市场筛选，策略逐次使用当时已收盘信息。全部为已见历史。', '',
             '| 版本 | 全期年化 主／压 | 全期日最大回撤 主／压 | 全期 Calmar 主／压 | 2024 至 HYPE 前 Calmar 主／压 | HYPE 后三腿 Calmar 主／压 | 年均调仓 主／压 | 急跌回撤改善 | 提前减仓 |',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    summary = events['primary']['summary']
    for label in (BASE, *CASES.values()):
        m = [rows[label] for rows in metrics.values()]
        x = summary[label]
        items = ['／'.join(format(row[window][key], fmt) for row in m) for window, key, fmt in (
            ('full','cagr','.2%'), ('full','drawdown','.2%'), ('full','calmar','.3f'),
            ('2024_to_pre_hype','calmar','.3f'), ('still_three_legs','calmar','.3f'), ('full','rebalances_per_year','.1f'))]
        lines.append(f'| `{label}` | ' + ' | '.join(items) + f" | {x['improved']}／{x['positioned']} | {x['early']} |")
    lines += ['', '急跌回撤改善指主、压力下均较无保护少回撤至少 1 个百分点。提前减仓指首次越线前相对无保护已减少至少 25% 名义。',
              '2024 年前选择时只按主、压力两档中较小的 Calmar 增幅排序。排序首位为 `' + selected + '`。'
              '同样在 2024 年前匹配的固定仓位系数完整保存在协议。', '', '## 主要历史急跌', '',
              '| 首次越线（北京时间） | BTC 最差 24 小时 | ETH／SOL 中点最差 24 小时 | 无保护 | 三日渐进 | 提前均线 75% | 高位跌破 75% | 提前均线＋渐进 |',
              '|---|---:|---:|---:|---:|---:|---:|---:|']
    active = [r for r in events['primary']['events'] if r['costs']['main'][BASE]['base_exposed']]
    priority = sorted(active, key=lambda r:r['costs']['main'][BASE]['max_drawdown'], reverse=True)[:12]
    for r in priority:
        vals = r['costs']['main']
        display = (BASE, CASES['ramp3'], CASES['ema-early75'], CASES['sma10-peak75'], CASES['ema-early75-ramp3'])
        lines.append(f"| {crashes.cn(r['first_breach'])} | {r['btc_24h_low']:+.2%} | {r['alt_24h_low']:+.2%} | "
                     + ' | '.join(f"{vals[k]['max_drawdown']:.2%}" for k in display) + ' |')
    lines += ['', '## 最大贡献阶段剔除', '', '| 成本 | 版本 | 恢复原目标区间（UTC 日线归属） | 剔除后全期 ΔCalmar |', '|---|---|---|---:|']
    for c, group in ablations.items():
        for label, row in group.items():
            lines.append(f"| {c} | `{label}` | {row['start']} 至 {row['through']} | {row['delta_calmar']:+.3f} |")
    lines += ['', '固定仓位训练系数 ' + '，'.join(f'{c} {x}={v:.2%}' for c, m in static.items() for x,v in m.items()) + '。', '']
    atomic_write(RUN / 'report.md', '\n'.join(lines).encode())


def run():
    record, env, market, raw, evidence = inputs()
    prices = {s: {d: c for d, c, *_ in env['daily'][s]} for s in (ETH, SOL)}
    prices[BTC] = {d.isoformat(): close for d, _, close, *_ in env['tape']}
    flags = indicators(prices)
    reduced_prices = {s: {d: v for d, v in rows.items() if d < TRAIN_END} for s, rows in prices.items()}
    assert indicators(reduced_prices) == {d:r for d,r in flags.items() if d < TRAIN_END}
    cases, static = {}, {}
    for cost, targets in raw.items():
        cases[cost], static[cost] = plans(targets, flags, env['states'])
    start = CORE.utc_stamp(START)
    market_events = FunctionType(crashes.crash_windows.__code__, {**crashes.crash_windows.__globals__, 'SYMBOLS': SYMBOLS})
    windows = {k: market_events(market, start, threshold) for k, threshold in SCREENS.items()}
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=BASE, variants=CASES, capital=record['seed'],
                    windows=WINDOWS, costs=dict(fee=record['fee'], slippage=record['slippage'], funding='真实历史资金费'),
                    execution='JM8 原小时撮合，UTC 20:00 日线决策，逐小时标记、费用及保证金沿用冻结研究引擎。',
                    parameters=dict(market=SYMBOLS, thresholds=SCREENS, ma_lengths=dict(btc=[10, 30, 15, 45], eth=24, sol=18),
                                    ma_recovery=2, slope_comparison_days=5, rolling_peak=60, peak_near=.98,
                                    peak_pullback=.03, early_remaining=[.75,.5], static=static, pressure_memory=3, pressure_band=[1.25,3.]),
                    data_visibility=dict(evidence_class='已见历史', jm8_start=OPEN, date_through=THROUGH,
                                         hourly_through=crashes.cn(crashes.END), inputs_sha256=sha256(canonical([market, raw, flags])).hexdigest(),
                                         evidence_sha256={p.relative_to(Z1.REPO).as_posix(): h for p,h in evidence.items()}),
                    scoring='双成本同窗、原有仓事件覆盖及最大阶段归因。按 2024 年前最小双成本 ΔCalmar 排左侧版本，比较两段后续已见历史。'
                            '首位及提前均线叠加渐进版恢复各成本最大贡献阶段后复算。')
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
        print('协议已封存，三腿急跌事件', {k: len(v) for k,v in windows.items()}, flush=True)
        paths, metrics, ledgers, ablations = {}, {}, {}, {}
        old_end = CORE.utc_stamp('2026-11-19')
        for cost, slip in record['slippage'].items():
            paths[cost], metrics[cost], ledgers[cost] = {}, {}, {}
            old = read_json(jm8.EVIDENCE / f'full_{cost}_selected.json')['account']
            for name, target in cases[cost].items():
                book, audit, hourly, score = evaluate(env['engine'], env, market, target, slip, start)
                if name == BASE:
                    assert [f for f in book['fills'] if f['timestamp'] < old_end] == old['fills']
                    assert [r for r in book['ledger'] if r['date'] <= '2026-11-19'] == old['ledger']
                paths[cost][name], metrics[cost][name] = hourly, score
                ledgers[cost][name] = dict(daily=book['ledger'], fills=book['fills'], nav=hourly[0].tolist(), gross=hourly[1].tolist(),
                                           targets=target, min_margin=book['lowest_margin_ratio'])
                times = np.array([r['timestamp'] + CORE.HOUR for r in audit['audit']])
                assert list(times) == list(range(start, crashes.END + CORE.HOUR, CORE.HOUR))
            print(f'{cost} {len(paths[cost])} 条账本，冻结 JM8 成交与净值逐条对上', flush=True)
        rank = lambda m, name: min(x[name]['up_to_2023']['calmar'] - x[BASE]['up_to_2023']['calmar'] for x in m.values())
        selected = max(LEFT_CASES, key=lambda n: rank(metrics, n))
        for cost, slip in record['slippage'].items():
            ablations[cost] = {}
            for name in dict.fromkeys((selected, CASES['ema-early75-ramp3'])):
                base, picked = cases[cost][BASE], cases[cost][name]
                block, count = major_episode(picked, base, paths[cost][name], paths[cost][BASE], times)
                restored = picked | {d: base[d] for d in block}
                _, _, _, result = evaluate(env['engine'], env, market, restored, slip, start)
                delta = result['full']['calmar'] - metrics[cost][BASE]['full']['calmar']
                ablations[cost][name] = dict(start=block[0], through=block[-1], total_stages=count, delta_calmar=delta, metrics=result)
        events = event_results(windows, paths, times)
        jm8_v11.write_frozen(RUN / 'ledger.json', dict(first_hour=start, hour_ms=CORE.HOUR, costs=ledgers))
        write_report(metrics, events, ablations, selected, static)
        jm8_v11.write_frozen(RUN / 'results.json', dict(strategy_id=ID, strategy_version=VERSION, metrics=metrics,
                            events=events, largest_episode_restoration=ablations, training_selection=selected,
                            protocol_sha256=Z1.digest(RUN / 'protocol.json'), artifacts_sha256={n: Z1.digest(RUN / n)
                                for n in ('report.md', 'ledger.json')}))
    print(RUN / 'report.md', flush=True)


if __name__ == '__main__':
    try:
        run()
    except Exception as error:
        if (RUN / 'protocol.json').exists() and not (RUN / 'results.json').exists():
            save(RUN, 'failed_run.json', dict(error=repr(error), protocol_sha256=Z1.digest(RUN / 'protocol.json')))
        raise
