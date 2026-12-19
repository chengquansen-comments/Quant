"""Compare evidence-based daily releases by the cause of SOXS defense."""
import datetime as dt
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_short_release_grid as grid
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

base, early, mix, three = grid.base, grid.early, grid.mix, grid.three
SOURCE = three.ROOT / 'research/weather_short_release_grid_20261107T001620_204862Z'
CONTROLS = {
    'monthly': grid.RULES['monthly'], 'daily': grid.RULES['daily'],
    'clean9': grid.Release('连续 9 日无风险', clean=9),
}
RULES = {
    'rel_slow': ('相对追平／泡沫月首', 'slow', 0),
    'rel_fast': ('相对短线修复／泡沫月首', 'fast', 0),
    'rel_either': ('相对双路径／泡沫月首', 'either', 0),
    'bubble2': ('相对月首／泡沫站回年线两日', 'monthly', 2),
    'slow_bubble2': ('相对追平／泡沫站回年线两日', 'slow', 2),
    'fast_bubble2': ('相对短线修复／泡沫站回年线两日', 'fast', 2),
    'either_bubble2': ('相对双路径／泡沫站回年线两日', 'either', 2),
    'either_bubble1': ('相对双路径／泡沫站回年线一日', 'either', 1),
    'either_bubble3': ('相对双路径／泡沫站回年线三日', 'either', 3),
}


def repair_features(days, rows, returns, sector, symbol):
    dates = sorted(returns[symbol])
    before20 = dict(zip(dates[20:], dates))
    own, spy = returns[symbol], returns['SPY']
    prior_up = False
    output = {}
    for d in days:
        day20 = before20[d]
        strong = sector[d]['above20'] and sector[d]['rising20']
        relative20 = own[d] / own[day20] - spy[d] / spy[day20]
        output[d] = {**rows[d], 'fast_repair': strong and prior_up and relative20 > 0}
        prior_up = strong
    return output


def reason_schedule(days, features, relative_rule, bubble_days):
    relative, bubble, above_year = False, False, 0
    previous_month = None
    states = {}
    for day in days:
        row = features[day]
        month_first = day[:7] != previous_month
        if row['relative']:
            relative = True
        elif relative:
            slow = row['relative_return'] >= 0
            fast = row['raw'] is False and row['fast_repair']
            repaired = {'monthly': month_first, 'slow': slow, 'fast': fast, 'either': slow or fast}[relative_rule]
            if repaired:
                relative = False
        if row['bubble']:
            bubble, above_year = True, 0
        elif bubble:
            above_year = above_year + 1 if row['year_ratio'] >= 1 else 0
            if (above_year >= bubble_days if bubble_days else month_first):
                bubble = False
        states[day] = relative or bubble
        previous_month = day[:7]
    return states


def churn(days, states, features, start):
    counts = dict(releases=0, reentries=0, qqq_flip_exits=0)
    for s, active in states.items():
        for i in range(1, len(days) - 10):
            day, previous = days[i], days[i - 1]
            if day < start or active[day] or not active[previous]:
                continue
            counts['releases'] += 1
            counts['reentries'] += any(active[d] for d in days[i + 1:i + 11])
            row, before = features[s][day], features[s][previous]
            counts['qqq_flip_exits'] += before['relative'] and not row['qqq_above'] and row['relative_return'] < 0
    return counts


def run():
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_hashes = base.read_spot(grid.prior.SPOT)
    read_short = mix.sizes.previous.inputs
    source, captured = observe(read_short, {read_short: lambda v: (v['raw_risk'], v['tr'], v['sector'])})
    raw, returns, sector = captured[read_short]
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = source
    features = {s: repair_features(days, rows, returns, sector[s], s)
                for s, rows in grid.release_features(days, returns, raw).items()}
    bundle, captured = observe(mix.long.long_inputs, {mix.long.long_inputs: lambda v: v['bubble']},
                               days, prices, dividends)
    market, distributions, signals, carry, long_checks, _ = bundle
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (protocol['start'], protocol['end'])
    assert list(spot) == [d for d in sample if d >= next(iter(spot))]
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
    states = {name: {s: grid.release_schedule(days, features[s], ends, rule) for s in three.SYMBOLS}
              for name, rule in CONTROLS.items()}
    states.update({name: {s: reason_schedule(days, features[s], rel, n) for s in three.SYMBOLS}
                   for name, (_, rel, n) in RULES.items()})
    assert all(states['monthly'][s][d] == strict[s][d]['original_active'] for s in three.SYMBOLS for d in days)
    behavior = {name: churn(sample, sleeves, features, start) for name, sleeves in states.items()}
    levels = {name: {s: {d: max(1. if strict[s][d]['extra_active'] else 0., .75 if bridge[d] else 0.,
                              .25 if state[d] else 0.) for d in days} for s, state in sleeves.items()}
              for name, sleeves in states.items()}
    relative = three.relative_features(days, prices, ends)
    old_path = SOURCE / 'results.json'
    old = three.read(old_path)['scenarios']
    results, books = {}, {}
    windows = dict(full=(start, end), fit=(start, '2023-12-31'), test=('2024-01-01', end),
                   wave=('2026-06-23', end), year2018=('2018-01-01', '2018-12-31'),
                   year2022=('2022-01-01', '2022-12-31'))
    for scenario, (neutral, slip, cash_yield) in base.SCENARIOS.items():
        dv = dividends['SOXS'] if neutral else {}
        cash = carry if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = base.SHORT_FEE + slip, base.SPOT_FEE + slip
        longs = [mix.long.replay(s, signals, spot_market, spot_divs, cash, long_fee, {})[0] for s in three.SYMBOLS]
        if any(marks[prev[d]]['asset'] == 'SOXL' for marks in longs for d in uncertain):
            raise ValueError('SOXLB_HELD_ACROSS_UNVERIFIED_TOKEN_EVENT')
        variants = {}
        for name, sleeves in levels.items():
            shorts = {s: three.sleeve_account(mix.targets.direct.replay(
                bars, ends, relative, dv, forecasts, level, 1., base.FUNDING, slip)) for s, level in sleeves.items()}
            inputs = base.pack(sample, [mix.short_marks(a, bars, sample) for a in shorts.values()] + longs,
                               [short_fee] * 3 + [long_fee] * 3)
            rows, _ = base.replay(sample, inputs, (.75, .25))
            fills = [(s, f) for s, a in shorts.items() for f in a['fills'] if f['execution_date'] >= start]
            variants[name] = {w: mix.measure(rows, *dates) for w, dates in windows.items()}
            variants[name].update(
                covers=sum(f['reason'] == 'WEATHER_COVER' and sleeves[s][f['signal_date']] == .25 for s, f in fills),
                refills=sum(f['reason'] == 'REFILL' for _, f in fills),
                min_equity=min(row['intraday_lower_bound'] for row in rows))
            if name in CONTROLS:
                assert all(variants[name][w] == old[scenario][name]['portfolio'][w] for w in windows)
                assert variants[name]['covers'] == old[scenario][name]['ordinary_covers']
                if scenario == 'main' and name in ('monthly', 'daily'):
                    assert rows == three.read(SOURCE / 'accounts' / f'{name}.json')['portfolio']
            if scenario == 'main':
                books[name] = rows
        results[scenario] = variants
        print(scenario + ' complete', flush=True)

    def fit_rank(name):
        differences = [v[name]['fit']['calmar'] - v['monthly']['fit']['calmar'] for v in results.values()]
        return min(differences), sum(differences)

    selected = max(RULES, key=fit_rank)
    main = results['main']
    best = max(RULES, key=lambda k: main[k]['full']['calmar'])
    paths = (Path(__file__), SOURCE / 'protocol.json', old_path, signal_path,
             SOURCE / 'accounts/monthly.json', SOURCE / 'accounts/daily.json')
    hashes = {**protocol['inputs'], **spot_hashes, **checked, **long_checks, **{str(p): sha(p) for p in paths}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_short_reason_release_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, funding=base.FUNDING, goal=[.75, .25],
        threshold_pp=5, fit_end='2023-12-31', test_start='2024-01-01', rules=RULES,
        relative_fast='both_raw_clear_own_above_rising_MA20_two_closes_relative20_positive',
        unchanged_entry=True, reentry_horizon=10))
    save(folder, 'results.json', dict(scenarios=results, churn=behavior, selected=selected, full_best=best))
    for name in {'monthly', 'clean9', selected, best}:
        save(folder, f'accounts/{name}.json', books[name])
    lines = ['# SOXS 普通防守按入险原因每日解除', '',
        f'同窗 {start} 至 {end}。以截至 2023 年的四情景最差 Calmar 改善筛选，2024 年起留后。',
        '相对修复慢线为本尺半年总收益追平 SPY。快线要求两条原始风险都消失，本尺连续两日站在上升的 MA20 上，且近 20 日总收益跑赢 SPY。双路径取先达者。',
        '泡沫破位解除另测连续收回自身 MA200。两因各自锁定，普通防守只有在两把锁都打开时才解除。补空仍按完整周。',
        '重新入险比例按每份普通防守解除后 10 个已完成交易日统计，尾端不足 10 日的解除不纳入分母。', '',
        '|主情景方案|年化|最大回撤|Calmar|2018 回撤|留后 Calmar|10 日内重新入险|25% 回补次数|',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for name, row in main.items():
        label = CONTROLS[name].label if name in CONTROLS else RULES[name][0]
        f, h = row['full'], behavior[name]
        lines.append(f'|{label}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                     f'{row["year2018"]["drawdown"]:.2%}|{row["test"]["calmar"]:.3f}|'
                     f'{h["reentries"]}/{h["releases"]}|{row["covers"]}|')
    lines += ['', f'训练选出 {RULES[selected][0]}。主情景全期最高候选为 {RULES[best][0]}。',
              '月首、每日、连续 9 日对照在四成本情景复现。使用 ETF 历史、SOXS 资金费年化代理和开盘成交近似。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
