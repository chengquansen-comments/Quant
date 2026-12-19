"""Use 38% SOXX drawdown for the shared bubble's early release on both legs."""
from dataclasses import asdict
import datetime as dt
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_bubble_release_grid as grid, weather_shared_bubble_leg_mix as ratio
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

base, early, mix, three = ratio.base, ratio.early, ratio.mix, ratio.three
SOURCE = three.ROOT / 'research/weather_shared_bubble_leg_mix_20261107T020333_063476Z'
VERSION = 'soxs-soxl-weather-shared-soxx-early38-75-25-v1'
RULES = {'40': grid.Release(depth=.40), '38': grid.Release(depth=.38)}


def run():
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_hashes = base.read_spot(grid.SPOT)
    read_short = mix.sizes.previous.inputs
    source, captured = observe(read_short, {read_short: lambda v: (v['raw_risk'], v['tr'])})
    raw, returns = captured[read_short]
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = source
    features = ratio.grid.release_features(days, returns, raw)
    bundle, captured = observe(mix.long.long_inputs, {
        mix.long.long_inputs: lambda v: (v['bubble'], {'SOXX': v['tr'], 'SPY': v['index']['SPY']})
    }, days, prices, dividends)
    market, distributions, signals, cash_rate, long_checks, _ = bundle
    trace, histories = captured[mix.long.long_inputs]
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (protocol['start'], protocol['end'])
    first_spot = next(iter(spot))
    assert list(spot) == [d for d in sample if d >= first_spot]
    closes = {s: {d: market[s][d]['close'] for d in days} for s in ('SOXX', 'QQQ', 'SPY')}
    vol = early.qqq_volatility(days, closes['QQQ'])
    sahm = {d: v['SOXX']['sahm'] for d, v in signals.items()}
    (latest_day, _, latest_hashes), captured = observe(early.latest_gate, {
        early.latest_gate: lambda v: (v['next_trace'], v['soxx'], v['qqq'], v['new']['sahm'])
    }, grid.LATEST, trace, histories, closes, sahm)
    new_trace, latest_soxx, latest_qqq, latest_sahm = captured[early.latest_gate]
    latest_vol = early.qqq_volatility(list(latest_qqq), latest_qqq)
    signal_path = mix.sizes.SOURCE / 'signals.json'
    bridge = three.read(signal_path)['active']
    variants, audits = {}, {}
    for name, rule in RULES.items():
        state, releases = grid.release_path(trace, closes['SOXX'], vol, sahm, rule)
        extended, _ = grid.release_path(new_trace, latest_soxx, latest_vol, {**sahm, latest_day: latest_sahm}, rule)
        assert all(state[d] == extended[d] for d in sample)
        gates = {d: state[d]['active'] if d in state else trace[d]['bubble_active'] for d in days}
        levels = {s: ratio.shared.bubble_levels(days, rows, strict[s], bridge, gates, False)[1]
                  for s, rows in features.items()}
        config = {d: {s: {**r, 'bubble': gates[d]} for s, r in rows.items()} for d, rows in signals.items()}
        variants[name] = levels, config
        audits[name] = dict(releases=releases, latest=dict(date=latest_day, **extended[latest_day]))

    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    spot_divs = {**distributions, 'SOXL': {d: v for d, v in distributions['SOXL'].items() if d < first_spot}}
    prev = dict(zip(sample[1:], sample))
    uncertain = (set(distributions['SOXL']) & set(spot)) | {first_spot}
    relative = three.relative_features(days, prices, ends)
    old_path, account_path = SOURCE / 'results.json', SOURCE / 'accounts/75.json'
    old = three.read(old_path)['scenarios']
    old_ledger = three.read(account_path)
    windows = dict(full=(start, end), fit=(start, '2023-12-31'), test=('2024-01-01', end),
        wave=('2026-06-23', end), year2022=('2022-01-01', '2022-12-31'), covid=('2020-02-19', '2020-04-30'))
    results, books = {}, {}
    for scenario, (neutral, slip, cash_yield) in base.SCENARIOS.items():
        dv = dividends['SOXS'] if neutral else {}
        cash = cash_rate if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = base.SHORT_FEE + slip, base.SPOT_FEE + slip
        cases = {}
        for name, (levels, config) in variants.items():
            shorts = [three.sleeve_account(mix.targets.direct.replay(
                bars, ends, relative, dv, forecasts, level, 1., base.FUNDING, slip)) for level in levels.values()]
            longs = [mix.long.replay(s, config, spot_market, spot_divs, cash, long_fee, {})[0] for s in three.SYMBOLS]
            if any(marks[prev[d]]['asset'] == 'SOXL' for marks in longs for d in uncertain):
                raise ValueError('SOXLB_HELD_ACROSS_UNVERIFIED_TOKEN_EVENT')
            inputs = base.pack(sample, [mix.short_marks(a, bars, sample) for a in shorts] + longs,
                               [short_fee] * 3 + [long_fee] * 3)
            portfolio, moves = base.replay(sample, inputs, (.75, .25))
            standalone, _ = base.replay(sample, inputs, (1., 0.))
            cases[name] = dict(portfolio={w: mix.measure(portfolio, *dates) for w, dates in windows.items()},
                               short={w: mix.measure(standalone, *dates) for w, dates in windows.items()},
                               rebalances=moves)
            if name == '40':
                assert all(cases[name]['portfolio'][w] == old[scenario]['75'][w] for w in windows)
                assert all(cases[name]['short'][w] == old[scenario]['100'][w] for w in windows)
                assert moves == old[scenario]['75']['rebalances']
                if scenario == 'main':
                    assert portfolio == old_ledger
            if scenario == 'main':
                books[name] = dict(portfolio=portfolio, short=standalone)
        results[scenario] = cases
        print(scenario + ' complete', flush=True)

    evidence = (Path(__file__), SOURCE / 'protocol.json', old_path, account_path, signal_path)
    hashes = {**protocol['inputs'], **spot_hashes, **latest_hashes, **checked, **long_checks, **{str(p): sha(p) for p in evidence}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_shared_bubble_depth38_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, version=VERSION, funding=base.FUNDING,
        goal=[.75, .25], threshold_pp=5, selected_rule=asdict(RULES['38']), observed_on=latest_day))
    save(folder, 'results.json', dict(scenarios=results, gate=audits))
    for name, rows in books.items():
        save(folder, f'accounts/{name}.json', rows)
    lines = ['# 双腿共用 SOXX 的 38% 提前解除线', '',
        f'同窗 {start} 至 {end}。使用独立版本 {VERSION}。',
        'SOXX 从本轮最高收盘回撤至少 38%，泡沫读数熄灭、Sahm 小于 0.50、QQQ 20 日波动率小于 30% 同一收盘达标后解除。',
        '75/25、分层 5 点、SOXS 资金费 5.7%。空腿各尺破年线的 25% 防守仍在月首复核。', '',
        '|成本情景|回撤门槛|年化|最大回撤|Calmar|2022 收益|留后 Calmar|近期回撤|',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for name, row in cases.items():
            p = row['portfolio']
            f = p['full']
            lines.append(f'|{scenario}|{name}%|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                         f'{p["year2022"]["return_in_window"]:.2%}|{p["test"]["calmar"]:.3f}|{p["wave"]["drawdown"]:.2%}|')
    for name, value in audits.items():
        last = value['latest']
        lines.append(f'\n{name}% 版提前解除日 {", ".join(r["date"] for r in value["releases"]) or "无"}。'
                     f'{latest_day} 收盘观察期{"生效中" if last["active"] else "已解除"}。')
    lines += ['', '四情景复现 40% 原组合和纯空腿对照，主情景组合逐日一致。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
