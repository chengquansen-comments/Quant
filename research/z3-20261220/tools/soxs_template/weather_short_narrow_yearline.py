"""Test near-MA200 fast paths for the daily 7/20 SOXS release."""
import datetime as dt
from itertools import product
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_short_price_timing_release as timing
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

base, early, mix, three, grid, daily = timing.base, timing.early, timing.mix, timing.three, timing.grid, timing.daily
attribution = timing.attribution
SOURCE = three.ROOT / 'research/weather_short_price_timing_20261107T011732_673808Z'
RULES = {f'{s}_{w:g}_{mode}': (s, w / 100, mode == 'repair')
         for s, w, mode in product(('own', 'qqq', 'both'), (.5, 1., 2., 3.), ('plain', 'repair'))}
FOCUS_DATES = ('2018-11-30', '2025-04-10', '2025-04-11', '2025-04-17', '2025-04-25')


def near_yearline(row, scope, width):
    q = row['qqq_ratio'] >= 1 - width if scope in ('qqq', 'both') else row['qqq_above']
    own = row['year_ratio'] >= 1 - width if scope in ('own', 'both') else row['year_ratio'] >= 1
    return q and own


def narrow_schedule(days, rows, scope, width, repair):
    active, clear, standard, narrow = False, 0, 0, 0
    states, fast_events = {}, []
    for d in days:
        r = rows[d]
        if r['raw'] is True:
            active, clear, standard, narrow = True, 0, 0, 0
        elif active:
            clean = r['raw'] is False
            clear = clear + 1 if clean else 0
            standard = standard + 1 if clean and r['qqq_above'] and r['year_ratio'] >= 1 else 0
            near = clean and near_yearline(r, scope, width) and (not repair or r['ma20_repair'])
            narrow = narrow + 1 if near else 0
            alternate = narrow >= 2 and (not repair or r['relative20'] > 0)
            if clear >= 20 or (clear >= 7 and (standard >= 2 or alternate)):
                active = False
                if clear < 20 and standard < 2 and alternate:
                    fast_events.append(dict(date=d, clear_days=clear, qqq_gap=r['qqq_ratio'] - 1,
                                            sleeve_gap=r['year_ratio'] - 1, relative20=r['relative20']))
        states[d] = active
    return states, fast_events


def narrow_features(days, features, returns, sector):
    result = {}
    for s, rows in features.items():
        dates = sorted(returns[s])
        indexes = {d: i for i, d in enumerate(dates)}
        qqq, own, spy = (returns[k] for k in ('QQQ', s, 'SPY'))
        output = {}
        for d in days:
            i = indexes[d]
            qratio = qqq[d] / (math.fsum(qqq[x] for x in dates[i - 199:i + 1]) / 200)
            assert (qratio > 1) == rows[d]['qqq_above']
            day20 = dates[i - 20]
            f = sector[s][d]
            output[d] = {**rows[d], 'qqq_ratio': qratio, 'ma20_repair': f['above20'] and f['rising20'],
                         'relative20': own[d] / own[day20] - spy[d] / spy[day20]}
        result[s] = output
    return result


def run():
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_hashes = base.read_spot(grid.prior.SPOT)
    read_short = mix.sizes.previous.inputs
    source, captured = observe(read_short, {read_short: lambda v: (v['raw_risk'], v['tr'], v['sector'])})
    raw, returns, sector = captured[read_short]
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = source
    features = narrow_features(days, grid.release_features(days, returns, raw), returns, sector)
    states = {name: {s: grid.release_schedule(days, features[s], ends, daily.rearm.reason.CONTROLS[name])
                     for s in three.SYMBOLS} for name in ('monthly', 'clean9')}
    states['equity7_20'] = {s: daily.adaptive_schedule(days, raw[s], {
        d: r['qqq_above'] and r['year_ratio'] >= 1. for d, r in rows.items()}, 7, 20) for s, rows in features.items()}
    events = {}
    for name, rule in RULES.items():
        replay = {s: narrow_schedule(days, rows, *rule) for s, rows in features.items()}
        states[name] = {s: state for s, (state, _) in replay.items()}
        events[name] = [{**event, 'sleeve': s} for s, (_, records) in replay.items() for event in records]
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
            if name not in RULES:
                assert all(cases[name][w] == old[scenario][name][w] for w in windows)
                if scenario == 'main' and name != 'clean9':
                    assert rows == three.read(SOURCE / 'accounts' / f'{name}.json')
            if scenario == 'main':
                books[name] = rows
        results[scenario] = cases
        print(scenario + ' complete', flush=True)

    def fit_rank(name):
        deltas = [v[name]['fit']['calmar'] - v['equity7_20']['fit']['calmar'] for v in results.values()]
        return min(deltas), sum(deltas)

    selected = max(RULES, key=fit_rank)
    main = results['main']
    best = max(RULES, key=lambda k: main[k]['full']['calmar'])
    focus = {name: dict(dec2018=sum(e.get('fill', {}).get('date') == '2018-12-03' for rows in v.values() for e in rows),
                        april2025={s: next((e.get('fill', {}).get('date') for e in v[s]
                                           if e['last_raw'] == '2025-03-25'), None) for s in ('SOXX', 'XSD')})
             for name, v in episodes.items()}
    evidence = (Path(__file__), SOURCE / 'protocol.json', old_path, signal_path,
                SOURCE / 'accounts/monthly.json', SOURCE / 'accounts/equity7_20.json')
    hashes = {**protocol['inputs'], **spot_hashes, **checked, **long_checks, **{str(p): sha(p) for p in evidence}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_short_narrow_yearline_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, funding=base.FUNDING,
        goal=[.75, .25], threshold_pp=5, fit_end='2023-12-31', test_start='2024-01-01',
        rules=RULES, base='equity7_20', unchanged_refill_size=True))
    save(folder, 'results.json', dict(scenarios=results, churn=churn, fast_events=events, focus=focus,
        focus_features={s: {d: rows[d] for d in FOCUS_DATES} for s, rows in features.items()},
        selected=selected, full_best=best))
    save(folder, 'episodes.json', episodes)
    for name in {'monthly', 'equity7_20', selected, best}:
        save(folder, f'accounts/{name}.json', books[name])
    labels = dict(monthly='月首', clean9='连续 9 日', equity7_20='双年线 7／20 日')
    scope_names = dict(own='本尺', qqq='QQQ', both='双尺')
    labels.update({n: f'{scope_names[s]} {w:.1%}' + ('＋短线修复' if confirm else '，仅窄带')
                   for n, (s, w, confirm) in RULES.items()})
    lines = ['# 7／20 日年线窄快线', '',
        f'同窗 {start} 至 {end}。75/25，SOXS 资金费 5.7%，普通补空按原 100% 目标。',
        '旧 7 日快档仍可使用。窄快档也要连续 7 日无原风险，且最后两收盘均满足指定年线缓冲。',
        '带短线修复的候选还要求两收盘本尺在上升 MA20 上，并且当前近 20 日总收益跑赢 SPY。',
        '20 日慢档、日线入险和完整周补空照原规则。训练截至 2023 年，2024 年起留后。', '',
        '|主情景方案|年化|最大回撤|Calmar|2018 回撤|2025 收益|留后 Calmar|10 日重入险|窄快放行次数|',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name, row in main.items():
        f, h = row['full'], churn[name]
        added = sum(start <= e['date'] <= end for e in events.get(name, ()))
        lines.append(f'|{labels[name]}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                     f'{row["year2018"]["drawdown"]:.2%}|{row["year2025"]["return_in_window"]:.2%}|'
                     f'{row["test"]["calmar"]:.3f}|{h["reentries"]}/{h["releases"]}|{added}|')
    lines += ['', f'训练选出 {labels[selected]}。主情景全期最高候选为 {labels[best]}。',
              '三组旧对照在四情景复现。个别历史窗口的日线与逐笔配对见结果。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
