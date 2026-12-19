"""Use market-defined crash windows to compare the existing Z2 research variants."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from statistics import median
from types import FunctionType, SimpleNamespace
from urllib.parse import urlencode
from urllib.request import urlopen

import json
import numpy as np

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2_carry_execution_timing as timing
from .backtest_catalog import catalog_lock, read_json
from .outer_research_study import save

ID, VERSION = 'z2-carry-crash-events', '0.1.0'
C, F, CORE, Z1 = timing.comparison, timing.F, timing.CORE, timing.Z1
RUN = C.RUN.parent / f'{ID}_20261205'
SNAP = jm8_v11.ROOT / 'jm8_diagnostic/20261204T212436_940000Z_weights'
SEAM, LAST_SIGNAL = '2025-09-04', '2026-12-04'
HOUR = CORE.HOUR
END = CORE.utc_stamp(LAST_SIGNAL) + 12 * HOUR
CN = timezone(timedelta(hours=8))
SYMBOLS = (CORE.BTC, *CORE.ALTS)
HYPE = 'HYPEUSDT'
HALF, HALF_RAW = 'z2@1.1.0', 'jm8@1.1.0'
LABELS = (*timing.LABELS, HALF, HALF_RAW)
PRIMARY = 'main_screen'
SCREENS = {PRIMARY: (.08, .10), 'wider_screen': (.06, .08), 'severe_screen': (.10, .12)}
LOOKBACK, MERGE, FLAT, CUT, MATERIAL = 24, 48, .05, .25, .01
SHORT = dict(zip(LABELS, ('登记规则全额', '全额无保护', '5 日清仓', '5 日减仓 75%', '3 日渐进',
                         '5 日渐进同阈值', '5 日渐进较早触发', '3 日＋15 日 BTC', '3 日＋21 日 BTC',
                         '登记版原敞口', '原敞口无额外保护'), strict=True))


def cn(stamp):
    return datetime.fromtimestamp(int(stamp) / 1000, CN).strftime('%Y-%m-%d %H:%M')


def public_extension(begins):
    stored = RUN / 'extension_market.json'
    if stored.exists():
        return read_json(stored)
    jobs = [(s, kind, t) for s, t in begins.items() for kind in ('klines', 'markPriceKlines', 'fundingRate')]

    def fetch(job):
        symbol, kind, start = job
        params = dict(symbol=symbol, startTime=start, endTime=END - 1, limit=1000)
        if kind == 'fundingRate':
            params.update(startTime=start - 900, endTime=END - 901)
        else:
            params['interval'] = '1h'
        url = 'https://fapi.binance.com/fapi/v1/' + kind + '?' + urlencode(params)
        with urlopen(url, timeout=12) as response:
            blob = response.read()
        return symbol, kind, dict(url=url, sha256=sha256(blob).hexdigest(), rows=json.loads(blob))

    data = {s: {} for s in begins}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for s, kind, row in pool.map(fetch, jobs):
            data[s][kind] = row
    return data


def append_market(begins, extension, env, hype, bars):
    for symbol, start in begins.items():
        trades, marks, fees = (extension[symbol][k]['rows'] for k in ('klines', 'markPriceKlines', 'fundingRate'))
        for series in (trades, marks):
            assert [r[0] for r in series] == list(range(start, END, HOUR))
            assert all(r[6] + 1 == r[0] + HOUR for r in series)
        funding = {}
        for fee in fees:
            t = round(fee['fundingTime'] / HOUR) * HOUR
            assert fee['symbol'] == symbol and abs(t - fee['fundingTime']) < 1000 and start <= t < END and t not in funding
            funding[t] = float(fee['fundingRate']), float(fee['markPrice'])
        if symbol == HYPE:
            assert max(np.diff([start, *sorted(funding), END])) <= 8 * HOUR
        else:
            assert set(funding) == {t for t in range(start, END, HOUR) if t % (8 * HOUR) == 0}
        added = [(t[0], float(t[1]), float(t[5]), float(m[1]), float(m[3]), float(m[4]),
                  *funding.get(t[0], (0., float(m[1])))) for t, m in zip(trades, marks, strict=True)]
        if symbol == HYPE:
            hype.extend(added)
            day = marks[:24]
            assert day[-1][6] + 1 == CORE.utc_stamp(LAST_SIGNAL)
            bars.append((LAST_SIGNAL, float(day[-1][4]), max(float(m[2]) for m in day),
                         min(float(m[3]) for m in day), sum(float(t[5]) for t in trades[:24])))
        else:
            env['hourly'][symbol].extend(added)


def prepare(source):
    load = source.old.load_jm8
    groups = list(FunctionType(load.__code__, {**load.__globals__, 'SNAP': SNAP, 'STOP': CORE.utc_stamp(LAST_SIGNAL)})())
    env = groups[0][0]
    hype, bars, _, _ = source.common.load_markets()
    assert bars[-1][0] == '2026-12-03' and hype[-1][0] + HOUR == CORE.utc_stamp('2026-12-03')
    begins = {s: env['hourly'][s][-1][0] + HOUR for s in SYMBOLS if s != HYPE}
    begins[HYPE] = hype[-1][0] + HOUR
    extension = public_extension(begins)
    append_market(begins, extension, env, hype, bars)
    build = CORE.marks_for_outer
    market, opts, begin, raw = FunctionType(build.__code__, {**build.__globals__, 'END': '2026-12-06'})(
        env, source, jm8_v11.verify_selection(), hype, bars, groups)
    assert all([r[0] for r in rows] == list(range(begin, END, HOUR)) for rows in market.values())
    assert all(list(rows)[-1] == LAST_SIGNAL for rows in raw.values())
    return groups, env, market, opts, begin, raw, bars, extension


def crash_windows(market, seam_close, thresholds):
    times = np.array([r[0] + HOUR for r in market[CORE.BTC]])
    prices = np.array([[r[5] for r in market[s]] for s in SYMBOLS])
    change = prices[:, LOOKBACK:] / prices[:, :-LOOKBACK] - 1.
    btc, alt = change[0], np.median(change[1:], axis=0)
    severity = np.maximum(-btc / thresholds[0], -alt / thresholds[1])
    hits = np.flatnonzero((severity >= 1.) & (times[:-LOOKBACK] >= seam_close))
    chunks = np.split(hits, np.flatnonzero(np.diff(hits) > MERGE) + 1)
    windows = []
    for chunk in chunks:
        if not len(chunk):
            continue
        first, last = int(chunk[0]), int(chunk[-1])
        deepest = int(chunk[np.argmax(severity[chunk])])
        windows.append(dict(start=int(times[first]), first_breach=int(times[first + LOOKBACK]),
                            deepest=int(times[deepest + LOOKBACK]), last_breach=int(times[last + LOOKBACK]),
                            right_censored=int(times[last + LOOKBACK]) + MERGE * HOUR > END,
                            btc_24h_low=float(min(btc[first:last + 1])), alt_24h_low=float(min(alt[first:last + 1])),
                            severity=float(severity[deepest])))
    assert all(a['last_breach'] < b['start'] for a, b in zip(windows, windows[1:]))
    return windows


def target_paths(raw, cfg, flags, signal, moves, sigma, env, bars):
    regimes = cfg['states']
    # Reuse the research overlays with the frozen evaluation boundary advanced to this completed signal.
    hard = FunctionType(CORE.overlay.__code__, {**CORE.overlay.__globals__, 'START': F.SWITCH})
    guard, _ = hard(raw, regimes, flags, CORE.RULES[F.z2_v11.CASE])
    prefix = {d: guard[d] for d in raw if d <= SEAM}
    after = {d: row for d, row in raw.items() if d > SEAM}
    basic = {timing.BASE: guard, timing.RAW: prefix | after, HALF: guard, HALF_RAW: raw}
    for label, original in C.BREADTH.items():
        targets, _ = hard(after, regimes, flags, CORE.RULES[original])
        basic[label] = prefix | targets
    archived = C.structure.structure.overlay
    structure = FunctionType(archived.__code__, {**archived.__globals__, 'F': SimpleNamespace(LAST=LAST_SIGNAL)})
    basic[timing.RAMP3], _ = structure(raw, guard, regimes, signal, SEAM, (0., 0, 0.))
    for label in (timing.LEAD, timing.LEAD21):
        feature, cap = C.structure.CASES[label]
        tilted = {d: {**v, 'lead': v[feature]} for d, v in signal.items()}
        basic[label], _ = structure(raw, guard, regimes, tilted, SEAM, ('all', 'lead', cap))
    prices = {s: {d: close for d, close, *_ in (bars if s == HYPE else env['daily'][s])} for s in CORE.ALTS}
    reverse = timing.PRIOR.reversal_features(moves, flags, prices)
    pressures = {p: C.RAMP.pressure(moves, sigma, p) for p in ('vol-standard', 'vol-late')}
    for label in timing.GRADUAL:
        basic[label], _ = timing.PRIOR.targets_for(timing.PRIOR.CASES[label], raw, guard, regimes, pressures, reverse, SEAM)
    assert all(list(path) == list(raw) for path in basic.values())
    return {label: {d: {s: 2 * w for s, w in row.items()} for d, row in path.items()}
            if label not in (HALF, HALF_RAW) else path for label, path in basic.items()}


def assess(event, model, reference, times):
    start, breach, deepest, last = (int(np.searchsorted(times, event[k])) for k in ('start', 'first_breach', 'deepest', 'last_breach'))
    path, gross = model
    ref_path, ref_gross = reference
    pnl = path[deepest] / path[start] - 1.
    base_pnl = ref_path[deepest] / ref_path[start] - 1.
    window = path[start:last + 1]
    baseline = ref_path[start:last + 1]
    drawdown = float(max(1. - window / np.maximum.accumulate(window)))
    base_drawdown = float(max(1. - baseline / np.maximum.accumulate(baseline)))
    exposed = ref_gross[start:last + 1] >= FLAT
    lower = np.flatnonzero(exposed & (gross[start:last + 1] <= (1 - CUT) * ref_gross[start:last + 1]))
    flat = np.flatnonzero(exposed & (gross[start:last + 1] < 1e-9))
    first_cut = start + int(lower[0]) if len(lower) else None
    first_flat = start + int(flat[0]) if len(flat) else None
    cut_phase = 'no_extra_cut'
    if not any(exposed):
        cut_phase = 'base_flat'
    elif first_cut is not None:
        cut_phase = 'start' if first_cut == start else 'before_breach' if first_cut < breach else 'after_breach' if first_cut <= deepest else 'after_deepest'
    return dict(pnl=float(pnl), delta_pnl=float(pnl - base_pnl), max_drawdown=drawdown,
                avoided_drawdown=base_drawdown - drawdown, base_exposed=bool(any(exposed)),
                start_gross=float(gross[start]), deepest_gross=float(gross[deepest]), cut_phase=cut_phase,
                flat_before_breach=first_flat is not None and first_flat < breach,
                first_cut_close=int(times[first_cut]) if first_cut is not None else None,
                first_flat_close=int(times[first_flat]) if first_flat is not None else None)


def score(windows, paths, times):
    sections = {}
    for key, events in windows.items():
        rows = []
        for event in events:
            cells = {cost: {name: assess(event, p[name], p[HALF_RAW if name in (HALF, HALF_RAW) else timing.RAW], times)
                            for name in LABELS} for cost, p in paths.items()}
            rows.append(dict(**event, costs=cells))
        data = {}
        for name in LABELS:
            exposed = [r['costs'] for r in rows if all(r['costs'][cost][name]['base_exposed'] for cost in paths)]
            paired = [[r[cost][name] for cost in paths] for r in exposed]
            data[name] = dict(exposed=len(paired), inherited_flat=len(rows) - len(paired),
                              avoids_one_pp_both=sum(all(c['avoided_drawdown'] >= MATERIAL for c in pair) for pair in paired),
                              worsens_one_pp_both=sum(all(c['avoided_drawdown'] <= -MATERIAL for c in pair) for pair in paired),
                              cut_before_breach_both=sum(all(c['cut_phase'] in ('start','before_breach') for c in pair) for pair in paired),
                              flat_before_breach_both=sum(all(c['flat_before_breach'] for c in pair) for pair in paired),
                              median_improvement={cost: median(r[cost][name]['avoided_drawdown'] for r in exposed) if exposed else 0. for cost in paths},
                              worst_drawdown={cost: max(r['costs'][cost][name]['max_drawdown'] for r in rows) for cost in paths})
        sections[key] = dict(events=rows, summary=data)
    return sections


def write_report(result):
    base = result[PRIMARY]
    lines = ['# Z2 历史急跌逐事件复盘', '', f'研究版本 `{ID}@{VERSION}`。'
             '观察从 2025-09-04 纽约共同收盘接管后到 2026-12-05 16:00（北京时间），使用四个真实合约的标记小时收盘。',
             '主口径用 BTC 过去 24 小时跌至少 8%，或 ETH、SOL、HYPE 三腿 24 小时涨跌中位数跌至少 10%。'
             '间隔不超过 48 小时的越线合成一波，起点为首次越线前 24 小时。回撤量到末次越线，盈亏量到相对阈值跌幅最深的小时。',
             '减仓时间用小时收盘的实际模拟敞口判断，首次比同敞口无保护对照低至少 25% 记一次。'
             '原策略在整个下跌区间名义敞口低于 5% 的事件归为原仓已轻。登记版与原敞口无额外保护比较，其他候选与全额无保护比较。', '',
             '## 覆盖和回撤', '',
             '| 方案 | 版本 | 原策略有仓事件 | 提前减仓 | 提前清仓 | 两档均少回撤至少 1 个百分点 | 两档均多回撤至少 1 个百分点 | 最差事件回撤 主／压 |',
             '|---|---|---:|---:|---:|---:|---:|---:|']
    for name in LABELS:
        r = base['summary'][name]
        lines.append(f"| {SHORT[name]} | `{name}` | {r['exposed']} | {r['cut_before_breach_both']} | {r['flat_before_breach_both']} | "
                     f"{r['avoids_one_pp_both']} | {r['worsens_one_pp_both']} | {r['worst_drawdown']['main']:.2%}／{r['worst_drawdown']['stress']:.2%} |")
    lines += ['', '## 所有主口径事件', '',
              '以下为主成本最大回撤，其他候选和压力成本见结构化结果。日期按北京时间。右端未走完的事件标为观察中。', '',
              '| 首次越线 | 最深小时 | BTC 最差 24 小时 | 三币中位最差 24 小时 | 全额无保护 | 5 日清仓 | 3 日渐进 | 渐进＋15 日 | 登记版原敞口 |',
              '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for e in base['events']:
        values = e['costs']['main']
        first = cn(e['first_breach']) + ('（观察中）' if e['right_censored'] else '')
        cells = ' | '.join(f"{values[name]['max_drawdown']:.2%}" for name in (timing.RAW, timing.BREADTH[0], timing.RAMP3, timing.LEAD, HALF))
        lines.append(f"| {first} | {cn(e['deepest'])} | {e['btc_24h_low']:+.2%} | {e['alt_24h_low']:+.2%} | {cells} |")
    lines += ['', '## 事件阈值敏感性', '',
              '| BTC／三币中位跌幅门槛 | 事件数 | 原全额有仓事件数 | 5 日清仓 | 3 日渐进 | 渐进＋15 日 | 登记版原敞口 |',
              '|---|---:|---:|---:|---:|---:|---:|']
    for key, data in result.items():
        x, y = SCREENS[key]
        summary = data['summary']
        better = ' | '.join(str(summary[name]['avoids_one_pp_both']) for name in (timing.BREADTH[0], timing.RAMP3, timing.LEAD, HALF))
        lines.append(f"| {x:.0%}／{y:.0%} | {len(data['events'])} | {summary[timing.RAW]['exposed']} | {better} |")
    lines += ['', '阈值敏感性表的策略列为两档均少回撤至少 1 个百分点的事件数。全部使用已见历史，小时收盘无法解析小时内先后成交。', '']
    atomic_write(RUN / 'report.md', '\n'.join(lines).encode())


def run():
    parent_protocol, _, frozen, hashes = timing.load_frozen()
    source = jm8_v11.source_tool()
    groups, env, market, options, begin, raw, bars, extension = prepare(source)
    flags = CORE.signals(env, bars)
    moves = C.RAMP.quorum.three_day_changes(env, bars)
    sigma = C.RAMP.causal_vol(moves)
    signal = C.structure.features(moves, flags, sigma)
    closes = read_json(Z1.MARKS)['closes']
    seam_close = closes[SEAM]
    windows = {key: crash_windows(market, seam_close, thresholds) for key, thresholds in SCREENS.items()}
    paths, ledgers = {}, {}
    state = read_json(SNAP / 'state.json')
    snapshot_paths = (SNAP / 'state.json', SNAP / 'replay_diagnostic.py', *(SNAP / (name + '.json') for name in state['stage_manifest']))
    hashes.update({path: Z1.digest(path) for path in (*snapshot_paths, Path(__file__))})
    digest = lambda x: sha256(canonical(x)).hexdigest()
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=timing.RAW, variants=LABELS,
                    capital=dict(seed=options['seed']), costs=parent_protocol['costs'],
                    windows=dict(from_utc_ms=seam_close, until_utc_ms=END, decision_through=LAST_SIGNAL, thresholds=SCREENS),
                    parameters=dict(inherited=parent_protocol['parameters'], comparison_lookback_hours=LOOKBACK,
                                    event_merge_gap_hours=MERGE, delta_drawdown_material_pp=MATERIAL,
                                    minimum_baseline_gross=FLAT, minimum_relative_exposure_cut=CUT),
                    execution='保持既有日线信号和双成本小时撮合，事件筛选只读市场标记价。回撤从首次越线前 24 小时到末次越线。'
                              '最深小时根据 BTC 或三币中位 24 小时跌幅相对各自门槛的倍数确定。确认减仓的时间尊重小时收盘。',
                    scoring='分别报告原仓轻仓、有仓回撤改善、首减和清仓相对越线时间。按策略原敞口匹配无保护对照。两档最大回撤改善至少 1 个百分点计入。',
                    data_visibility=dict(evidence_class='已见历史', snapshot=SNAP.name, input_sha256=digest([market, options, raw, flags, signal]),
                                         extension_sha256=digest(extension), evidence_sha256={p.relative_to(Z1.REPO).as_posix(): h for p,h in hashes.items()}))
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN / 'extension_market.json', extension)
        jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
        print('协议已封存，事件筛选完成', {k: len(v) for k, v in windows.items()}, flush=True)
        replay = source.old.four_leg_engine()
        for cfg, cost, slip, _ in groups:
            plans = target_paths(raw[cost], cfg, flags, signal, moves, sigma, env, bars)
            paths[cost], ledgers[cost] = {}, {}
            for name in LABELS:
                book, audit = replay(market, plans[name], slip, parent_targets=cfg['parent'], audit_start=seam_close-HOUR,
                                     audit_stop=END, **options)
                if book['status'] != 'complete' or audit['alerts']:
                    raise ValueError(f'{cost} {name} 小时回放失败 {book["status"]}')
                marks = audit['audit']
                times = np.array([row['timestamp'] + HOUR for row in marks])
                assert list(times) == list(range(seam_close, END + HOUR, HOUR))
                if name in frozen[cost]:
                    archived = frozen[cost][name]
                    frozen_targets = archived['full_exposure_targets']
                    assert all(plans[name][d] == t for d, t in frozen_targets.items())
                    assert [r for r in book['fills'] if seam_close <= r['timestamp'] < closes[F.LAST]] == archived['crypto_fills']
                path = np.array([r['closing']['nav'] for r in marks])
                gross = np.array([r['closing']['gross_leverage'] for r in marks])
                paths[cost][name] = (path, gross)
                ledgers[cost][name] = dict(nav=path.tolist(), gross=gross.tolist(),
                                           fills=[r for r in book['fills'] if seam_close <= r['timestamp'] < END],
                                           targets={d:r for d,r in plans[name].items() if d > SEAM})
            print(f'{cost} 已复算 {len(paths[cost])} 条加密账本并核对历史成交前缀', flush=True)
        result = score(windows, paths, times)
        jm8_v11.write_frozen(RUN / 'ledger.json', dict(first_close=seam_close, hour=HOUR, books=ledgers))
        write_report(result)
        jm8_v11.write_frozen(RUN / 'results.json', dict(strategy_id=ID, strategy_version=VERSION, screens=result,
                            protocol_sha256=Z1.digest(RUN / 'protocol.json'), artifacts_sha256={n: Z1.digest(RUN / n)
                                for n in ('report.md', 'ledger.json', 'extension_market.json')}))
    print(RUN / 'report.md', flush=True)


if __name__ == '__main__':
    try:
        run()
    except Exception as error:
        if (RUN / 'protocol.json').exists() and not (RUN / 'results.json').exists():
            save(RUN, 'failed_run.json', dict(error=repr(error), protocol_sha256=Z1.digest(RUN / 'protocol.json')))
        raise
