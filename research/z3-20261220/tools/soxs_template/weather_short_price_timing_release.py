"""Test SOXS price-based recovery timing at the original full refill size."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_short_conditional_first_refill as attribution
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

base, early, mix, three, grid = attribution.base, attribution.early, attribution.mix, attribution.three, attribution.grid
daily = attribution.daily
SOURCE = three.ROOT / 'research/weather_short_conditional_refill_20261107T010055_043041Z'
SIGNALS = ('low5', 'low10', 'low20', 'ma20')


def price_signals(bars):
    closes = [bar['close'] for bar in bars]
    result = {name: {} for name in SIGNALS}
    for i, bar in enumerate(bars):
        d = bar['date']
        for n in (5, 10, 20):
            result[f'low{n}'][d] = i >= n and closes[i] < min(closes[i - n:i])
        result['ma20'][d] = (i >= 20 and closes[i] < closes[i - 20]
                             and closes[i] < math.fsum(closes[i - 19:i + 1]) / 20)
    return result


def price_release(days, raw, timing, allowed_days):
    active = False
    states = {}
    for day in days:
        if raw[day] is True:
            active = True
        elif raw[day] is False and timing[day] and day in allowed_days:
            active = False
        states[day] = active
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
    signals_by_price = price_signals(bars)
    states = {name: {s: grid.release_schedule(days, features[s], ends, daily.rearm.reason.CONTROLS[name])
                     for s in three.SYMBOLS} for name in ('monthly', 'clean9')}
    states['equity7_20'] = {s: daily.adaptive_schedule(days, raw[s], {
        d: r['qqq_above'] and r['year_ratio'] >= 1. for d, r in rows.items()}, 7, 20) for s, rows in features.items()}
    candidates = {}
    for name, timing in signals_by_price.items():
        for clock, allowed in (('day', set(days)), ('week', ends)):
            key = f'{name}_{clock}'
            candidates[key] = (name, clock)
            states[key] = {s: price_release(days, raw[s], timing, allowed) for s in three.SYMBOLS}
    assert all(states['monthly'][s][d] == strict[s][d]['original_active'] for s in three.SYMBOLS for d in days)
    signal_path = mix.sizes.SOURCE / 'signals.json'
    bridge = three.read(signal_path)['active']
    levels = {name: {s: {d: max(1. if strict[s][d]['extra_active'] else 0., .75 if bridge[d] else 0.,
                              .25 if state[d] else 0.) for d in days} for s, state in sleeves.items()}
              for name, sleeves in states.items()}
    bundle, captured = observe(mix.long.long_inputs, {mix.long.long_inputs: lambda v: v['bubble']},
                               days, prices, dividends)
    market, distributions, signals, cash_rate, long_checks, _ = bundle
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (protocol['start'], protocol['end'])
    first_spot = next(iter(spot))
    assert list(spot) == [d for d in sample if d >= first_spot]
    sahm = {d: r['SOXX']['sahm'] for d, r in signals.items()}
    soxx, qqq = ({d: market[s][d]['close'] for d in days} for s in ('SOXX', 'QQQ'))
    bubble, _ = early.bubble_path(captured[mix.long.long_inputs], soxx, early.qqq_volatility(days, qqq), sahm, early=True)
    signals = {d: {s: {**r, 'bubble': bubble[d]['active']} for s, r in v.items()} for d, v in signals.items()}
    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    spot_divs = {**distributions, 'SOXL': {d: n for d, n in distributions['SOXL'].items() if d < first_spot}}
    prev = dict(zip(sample[1:], sample))
    uncertain = (set(distributions['SOXL']) & set(spot)) | {first_spot}
    relative = three.relative_features(days, prices, ends)
    old_path = SOURCE / 'results.json'
    old = three.read(old_path)['scenarios']
    windows = dict(full=(start, end), fit=(start, '2023-12-31'), test=('2024-01-01', end),
        wave=('2026-06-23', end), year2018=('2018-01-01', '2018-12-31'), year2025=('2025-01-01', '2025-12-31'))
    results, books, episodes = {}, {}, {}
    churn = {name: daily.rearm.reason.churn(sample, sleeves, features, start) for name, sleeves in states.items()}
    for scenario, (neutral, slip, cash_yield) in base.SCENARIOS.items():
        dv = dividends['SOXS'] if neutral else {}
        cash = cash_rate if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = base.SHORT_FEE + slip, base.SPOT_FEE + slip
        longs = [mix.long.replay(s, signals, spot_market, spot_divs, cash, long_fee, {})[0] for s in three.SYMBOLS]
        if any(marks[prev[d]]['asset'] == 'SOXL' for marks in longs for d in uncertain):
            raise ValueError('SOXLB_HELD_ACROSS_UNVERIFIED_TOKEN_EVENT')
        cases = {}
        carry = attribution.daily_carry(bars, dv, base.FUNDING)
        for name, sleeves in levels.items():
            shorts, covers = [], 0
            if scenario == 'main':
                episodes[name] = {}
            for s, level in sleeves.items():
                a = mix.targets.direct.replay(bars, ends, relative, dv, forecasts, level, 1., base.FUNDING, slip)
                shorts.append(mix.short_marks(three.sleeve_account(a), bars, sample))
                covers += sum(f['execution_date'] >= start and f['reason'] == 'WEATHER_COVER'
                              and level[f['signal_date']] == .25 for f in a['fills'])
                if scenario == 'main':
                    episodes[name][s] = attribution.recovery_events(
                        days, bars, carry, a, states[name][s], raw[s], features[s], start)
            inputs = base.pack(sample, shorts + longs, [short_fee] * 3 + [long_fee] * 3)
            rows, _ = base.replay(sample, inputs, (.75, .25))
            cases[name] = {w: mix.measure(rows, *dates) for w, dates in windows.items()}
            cases[name].update(covers=covers, min_equity=min(row['intraday_lower_bound'] for row in rows))
            if name not in candidates:
                comparisons = {w: '2025' if w == 'year2025' else w for w in windows}
                assert all(cases[name][w] == old[scenario][name][ref] for w, ref in comparisons.items())
                if scenario == 'main':
                    assert rows == three.read(SOURCE / 'accounts' / f'{name}.json')
            if scenario == 'main':
                books[name] = rows
        results[scenario] = cases
        print(scenario + ' complete', flush=True)

    def fit_rank(name):
        deltas = [v[name]['fit']['calmar'] - v['monthly']['fit']['calmar'] for v in results.values()]
        return min(deltas), sum(deltas)

    selected = max(candidates, key=fit_rank)
    main = results['main']
    best = max(candidates, key=lambda k: main[k]['full']['calmar'])
    evidence = (Path(__file__), SOURCE / 'protocol.json', old_path, signal_path,
                *(SOURCE / 'accounts' / f'{name}.json' for name in ('monthly', 'clean9', 'equity7_20')))
    hashes = {**protocol['inputs'], **spot_hashes, **checked, **long_checks, **{str(p): sha(p) for p in evidence}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_short_price_timing_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, funding=base.FUNDING,
        goal=[.75, .25], threshold_pp=5, fit_end='2023-12-31', test_start='2024-01-01',
        only_change='release_timing', candidates=candidates, refill_target=1.))
    focus = {name: dict(dec2018=sum(e.get('fill', {}).get('date') == '2018-12-03' for rows in v.values() for e in rows),
                        april2025={s: next((e.get('fill', {}).get('date') for e in v[s]
                                           if e['last_raw'] == '2025-03-25'), None) for s in ('SOXX', 'XSD')})
             for name, v in episodes.items()}
    save(folder, 'results.json', dict(scenarios=results, churn=churn, focus=focus, selected=selected, full_best=best))
    save(folder, 'episodes.json', episodes)
    for name in {'monthly', 'equity7_20', selected, best}:
        save(folder, f'accounts/{name}.json', books[name])
    labels = dict(monthly='月首', clean9='连续 9 日', equity7_20='双年线 7／20 日')
    names = dict(low5='跌破前 5 日最低收盘', low10='跌破前 10 日最低收盘',
                 low20='跌破前 20 日最低收盘', ma20='收在下行 MA20 下方')
    labels.update({k: names[s] + ('，任一收盘' if clock == 'day' else '，补空周末收盘')
                   for k, (s, clock) in candidates.items()})
    lines = ['# SOXS 普通防守解除的价格时机', '',
        f'同窗 {start} 至 {end}。75/25、SOXS 资金费 5.7%。只变解除时间。',
        '原始风险均为假且 SOXS 价格确认才解除。新低与此前完整收盘比较。周末候选要求完整周收盘时确认。',
        '获准后的普通补空按原净值 100% 目标补足缺口，下一开盘执行。训练截至 2023 年，2024 年起留后。', '',
        '|主情景方案|年化|最大回撤|Calmar|2018 回撤|2025 收益|留后 Calmar|10 日重入险|2018-12-03 首笔补空|',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name, row in main.items():
        f, h = row['full'], churn[name]
        lines.append(f'|{labels[name]}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                     f'{row["year2018"]["drawdown"]:.2%}|{row["year2025"]["return_in_window"]:.2%}|'
                     f'{row["test"]["calmar"]:.3f}|{h["reentries"]}/{h["releases"]}|{focus[name]["dec2018"]}|')
    lines += ['', f'训练选出 {labels[selected]}。主情景全期最高价格候选为 {labels[best]}。',
              '三组旧对照四情景复现。信号与执行采用冻结 ETF 历史及开盘价近似。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
