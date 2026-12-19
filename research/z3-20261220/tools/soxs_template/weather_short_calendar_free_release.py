"""Seek month-start-like protection with only daily market-driven releases."""
from collections import deque
import datetime as dt
from itertools import product
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_short_refill_rearm as rearm
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

base, early, mix, three, grid = rearm.base, rearm.early, rearm.mix, rearm.three, rearm.grid
SOURCE = three.ROOT / 'research/weather_short_refill_rearm_20261107T003532_021845Z'
ROLLING = {f'roll{n}_{m}_{tail}': (n, m, tail)
           for (n, m), tail in product(((10, 8), (12, 9), (15, 10), (16, 12), (20, 15), (24, 18)), (2, 3))}
ADAPTIVE = {f'{kind}{fast}_{slow}': (kind, fast, slow)
            for kind, fast, slow in product(('equity', 'soxs', 'joint'), (5, 7, 9), (12, 16, 20, 24))}
CONTROLS = {'monthly': 'monthly', 'daily': 'daily_original', 'clean9': 'clean9_original',
            'clean9_half': 'clean9_half'}


def rolling_schedule(days, raw, window, quota, tail):
    active, streak = False, 0
    recent = deque(maxlen=window)
    states = {}
    for d in days:
        if raw[d] is True and not active:
            active, streak = True, 0
            recent.clear()
        if active:
            clean = raw[d] is False
            recent.append(clean)
            streak = streak + 1 if clean else 0
            if streak >= tail and sum(recent) >= quota:
                active = False
        states[d] = active
    return states


def adaptive_schedule(days, raw, quiet, fast, slow):
    active, streak, quiet_streak = False, 0, 0
    states = {}
    for d in days:
        if raw[d] is True:
            active, streak, quiet_streak = True, 0, 0
        elif active:
            clean = raw[d] is False
            streak = streak + 1 if clean else 0
            quiet_streak = quiet_streak + 1 if clean and quiet[d] else 0
            if streak >= (fast if quiet_streak >= 2 else slow):
                active = False
        states[d] = active
    return states


def run():
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_hashes = base.read_spot(grid.prior.SPOT)
    read_short = mix.sizes.previous.inputs
    source, captured = observe(read_short, {read_short: lambda v: (v['raw_risk'], v['tr'])})
    raw, returns = captured[read_short]
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = source
    features = grid.release_features(days, returns, raw)
    soxs_calm = {d: i >= 10 and bar['close'] <= bars[i - 10]['close']
                 for i, (d, bar) in enumerate(zip(days, bars, strict=True))}
    equity_calm = {s: {d: row['qqq_above'] and row['year_ratio'] >= 1. for d, row in rows.items()}
                   for s, rows in features.items()}
    quiet = {s: {'equity': equity_calm[s], 'soxs': soxs_calm,
                 'joint': {d: equity_calm[s][d] and soxs_calm[d] for d in days}} for s in three.SYMBOLS}
    states = {name: {s: grid.release_schedule(days, features[s], ends, rule) for s in three.SYMBOLS}
              for name, rule in rearm.reason.CONTROLS.items()}
    states['clean9_half'] = states['clean9']
    states.update({name: {s: rolling_schedule(days, raw[s], *params) for s in three.SYMBOLS}
                   for name, params in ROLLING.items()})
    states.update({name: {s: adaptive_schedule(days, raw[s], quiet[s][kind], fast, slow) for s in three.SYMBOLS}
                   for name, (kind, fast, slow) in ADAPTIVE.items()})
    assert all(states['monthly'][s][d] == strict[s][d]['original_active'] for s in three.SYMBOLS for d in days)
    bundle, captured = observe(mix.long.long_inputs, {mix.long.long_inputs: lambda v: v['bubble']},
                               days, prices, dividends)
    market, distributions, signals, carry, long_checks, _ = bundle
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (protocol['start'], protocol['end'])
    assert list(spot) == [d for d in sample if d >= next(iter(spot))]
    behavior = {name: rearm.reason.churn(sample, sleeves, features, start) for name, sleeves in states.items()}
    sahm = {d: r['SOXX']['sahm'] for d, r in signals.items()}
    soxx, qqq = ({d: market[s][d]['close'] for d in days} for s in ('SOXX', 'QQQ'))
    bubble, _ = early.bubble_path(captured[mix.long.long_inputs], soxx, early.qqq_volatility(days, qqq),
                                  sahm, early=True)
    signals = {d: {s: {**r, 'bubble': bubble[d]['active']} for s, r in v.items()} for d, v in signals.items()}
    first_spot = next(iter(spot))
    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    spot_divs = {**distributions, 'SOXL': {d: n for d, n in distributions['SOXL'].items() if d < first_spot}}
    prev = dict(zip(sample[1:], sample))
    uncertain = (set(distributions['SOXL']) & set(spot)) | {first_spot}
    signal_path = mix.sizes.SOURCE / 'signals.json'
    bridge = three.read(signal_path)['active']
    levels = {name: {s: {d: max(1. if strict[s][d]['extra_active'] else 0., .75 if bridge[d] else 0.,
                              .25 if state[d] else 0.) for d in days} for s, state in sleeves.items()}
              for name, sleeves in states.items()}
    relative = three.relative_features(days, prices, ends)
    old_path = SOURCE / 'results.json'
    old = three.read(old_path)['scenarios']
    windows = dict(full=(start, end), fit=(start, '2023-12-31'), test=('2024-01-01', end),
                   wave=('2026-06-23', end), year2018=('2018-01-01', '2018-12-31'),
                   year2022=('2022-01-01', '2022-12-31'))
    results, books = {}, {}
    for scenario, (neutral, slip, cash_yield) in base.SCENARIOS.items():
        dv = dividends['SOXS'] if neutral else {}
        cash = carry if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = base.SHORT_FEE + slip, base.SPOT_FEE + slip
        longs = [mix.long.replay(s, signals, spot_market, spot_divs, cash, long_fee, {})[0] for s in three.SYMBOLS]
        if any(marks[prev[d]]['asset'] == 'SOXL' for marks in longs for d in uncertain):
            raise ValueError('SOXLB_HELD_ACROSS_UNVERIFIED_TOKEN_EVENT')
        cases = {}
        for name, sleeves in levels.items():
            shorts, covers = [], 0
            for s, level in sleeves.items():
                if name == 'clean9_half':
                    a, _ = rearm.replay(bars, ends, relative, dv, forecasts, level, states[name][s],
                                        features[s], base.FUNDING, slip, True, False)
                else:
                    a = mix.targets.direct.replay(bars, ends, relative, dv, forecasts, level, 1., base.FUNDING, slip)
                shorts.append(mix.short_marks(three.sleeve_account(a), bars, sample))
                covers += sum(f['execution_date'] >= start and f['reason'] == 'WEATHER_COVER'
                              and level[f['signal_date']] == .25 for f in a['fills'])
            inputs = base.pack(sample, shorts + longs, [short_fee] * 3 + [long_fee] * 3)
            rows, _ = base.replay(sample, inputs, (.75, .25))
            cases[name] = {w: mix.measure(rows, *dates) for w, dates in windows.items()}
            cases[name].update(covers=covers, min_equity=min(row['intraday_lower_bound'] for row in rows))
            if name in CONTROLS:
                before = old[scenario][CONTROLS[name]]
                assert all(cases[name][w] == before[w] for w in windows) and covers == before['covers']
                if scenario == 'main':
                    assert rows == three.read(SOURCE / 'accounts' / f'{CONTROLS[name]}.json')
            if scenario == 'main':
                books[name] = rows
        results[scenario] = cases
        print(scenario + ' complete', flush=True)

    def fit_rank(name):
        deltas = [v[name]['fit']['calmar'] - v['monthly']['fit']['calmar'] for v in results.values()]
        return min(deltas), sum(deltas)

    names = tuple(ROLLING) + tuple(ADAPTIVE)
    selected = max(names, key=fit_rank)
    main = results['main']
    best = max(names, key=lambda k: main[k]['full']['calmar'])
    evidence = (Path(__file__), SOURCE / 'protocol.json', old_path, signal_path,
                *(SOURCE / 'accounts' / f'{k}.json' for k in CONTROLS.values()))
    hashes = {**protocol['inputs'], **spot_hashes, **checked, **long_checks, **{str(p): sha(p) for p in evidence}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_short_calendar_free_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, funding=base.FUNDING,
        goal=[.75, .25], threshold_pp=5, fit_end='2023-12-31', test_start='2024-01-01',
        rolling=ROLLING, adaptive=ADAPTIVE, quiet_confirmation=2, inverse_momentum_days=10))
    save(folder, 'results.json', dict(scenarios=results, churn=behavior, selected=selected, full_best=best))
    for name in {'monthly', 'clean9', 'clean9_half', selected, best}:
        save(folder, f'accounts/{name}.json', books[name])
    lines = ['# SOXS 普通防守的非日历化每日解除', '',
        f'同窗 {start} 至 {end}。用截至 2023 年的四成本最差 Calmar 改善筛选，2024 年起留后。',
        '滚动累计只使用入险后数据。窗口内清晰天数达标且末尾连续清晰才解除。',
        '自适应按近两日均清晰且市况修复选择快档，否则选择慢档。市况分别用 QQQ 和本尺均在年线上、SOXS 近十日未上涨或二者同时成立。',
        '其余防守按原规则，普通补空仍按完整周。', '',
        '|主情景方案|年化|最大回撤|Calmar|2018 回撤|留后 Calmar|10 日重入险|25% 回补次数|',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    labels = dict(monthly='原月首', daily='纯每日', clean9='连续清晰 9 日', clean9_half='连续清晰 9 日＋首笔半补')
    labels.update({k: f'最近 {n} 日累计 {m}，末尾连续 {t}' for k, (n, m, t) in ROLLING.items()})
    modes = dict(equity='双年线', soxs='SOXS 10 日', joint='双年线和 SOXS 10 日')
    labels.update({k: f'{modes[mode]}快 {fast}／慢 {slow}' for k, (mode, fast, slow) in ADAPTIVE.items()})
    for name, row in main.items():
        f, c = row['full'], behavior[name]
        lines.append(f'|{labels[name]}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                     f'{row["year2018"]["drawdown"]:.2%}|{row["test"]["calmar"]:.3f}|'
                     f'{c["reentries"]}/{c["releases"]}|{row["covers"]}|')
    lines += ['', f'训练选出 {labels[selected]}。全样本主情景最高为 {labels[best]}。',
              '四组旧对照在四情景复现，主情景逐日复现。使用 ETF 历史与资金费年化代理。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
