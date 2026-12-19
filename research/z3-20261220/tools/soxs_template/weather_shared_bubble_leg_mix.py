"""Sweep the outer allocation after sharing SOXX's early-release bubble on both legs."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_short_shared_bubble as shared
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

base, early, mix, three, grid = shared.base, shared.early, shared.mix, shared.three, shared.grid
SOURCE = three.ROOT / 'research/weather_short_shared_bubble_20261107T015714_404983Z'


def run():
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_hashes = base.read_spot(grid.prior.SPOT)
    read_short = mix.sizes.previous.inputs
    source, captured = observe(read_short, {read_short: lambda v: (v['raw_risk'], v['tr'])})
    raw, returns = captured[read_short]
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = source
    features = grid.release_features(days, returns, raw)
    bundle, captured = observe(mix.long.long_inputs, {mix.long.long_inputs: lambda v: v['bubble']},
                               days, prices, dividends)
    market, distributions, signals, carry, long_checks, _ = bundle
    trace = captured[mix.long.long_inputs]
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (protocol['start'], protocol['end'])
    first_spot = next(iter(spot))
    assert list(spot) == [d for d in sample if d >= first_spot]
    sahm = {d: r['SOXX']['sahm'] for d, r in signals.items()}
    soxx, qqq = ({d: market[s][d]['close'] for d in days} for s in ('SOXX', 'QQQ'))
    observed, releases = early.bubble_path(trace, soxx, early.qqq_volatility(days, qqq), sahm, early=True)
    signals = {d: {s: {**r, 'bubble': observed[d]['active']} for s, r in v.items()} for d, v in signals.items()}
    gate = {d: observed[d]['active'] if d in observed else trace[d]['bubble_active'] for d in days}
    signal_path = mix.sizes.SOURCE / 'signals.json'
    bridge = three.read(signal_path)['active']
    levels = {s: shared.bubble_levels(days, rows, strict[s], bridge, gate, False)[1]
              for s, rows in features.items()}
    relative = three.relative_features(days, prices, ends)
    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    spot_divs = {**distributions, 'SOXL': {d: n for d, n in distributions['SOXL'].items() if d < first_spot}}
    prev = dict(zip(sample[1:], sample))
    uncertain = (set(distributions['SOXL']) & set(spot)) | {first_spot}
    old_path, account_path = SOURCE / 'results.json', SOURCE / 'accounts/shared_early.json'
    old = three.read(old_path)
    assert releases == old['early_release_dates']
    archived = three.read(account_path)
    windows = dict(full=(start, end), fit=(start, '2023-12-31'), test=('2024-01-01', end),
        wave=('2026-06-23', end), year2022=('2022-01-01', '2022-12-31'), covid=('2020-02-19', '2020-04-30'))
    results = {}
    main_inputs = None
    for scenario, (neutral, slip, cash_yield) in base.SCENARIOS.items():
        dv = dividends['SOXS'] if neutral else {}
        cash = carry if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = base.SHORT_FEE + slip, base.SPOT_FEE + slip
        longs = [mix.long.replay(s, signals, spot_market, spot_divs, cash, long_fee, {})[0] for s in three.SYMBOLS]
        if any(marks[prev[d]]['asset'] == 'SOXL' for marks in longs for d in uncertain):
            raise ValueError('SOXLB_HELD_ACROSS_UNVERIFIED_TOKEN_EVENT')
        shorts = [three.sleeve_account(mix.targets.direct.replay(
            bars, ends, relative, dv, forecasts, level, 1., base.FUNDING, slip)) for level in levels.values()]
        marks = [mix.short_marks(a, bars, sample) for a in shorts] + longs
        inputs = base.pack(sample, marks, [short_fee] * 3 + [long_fee] * 3)
        if scenario == 'main':
            main_inputs = inputs
        cases = {}
        for p in range(101):
            rows, moves = base.replay(sample, inputs, (p / 100, (100 - p) / 100))
            case = {w: mix.measure(rows, *dates) for w, dates in windows.items()}
            case.update(rebalances=moves, min_equity=min(r['intraday_lower_bound'] for r in rows))
            if p in (75, 100):
                kind = 'portfolio' if p == 75 else 'standalone'
                reference = old['scenarios'][scenario]['shared_early'][kind]
                assert all(case[w] == r for w, r in reference.items())
                if scenario == 'main':
                    assert rows == archived[kind]
            cases[str(p)] = case
        results[scenario] = cases
        print(scenario + ' complete', flush=True)

    def rank(p, window):
        deltas = [v[str(p)][window]['calmar'] - v['75'][window]['calmar'] for v in results.values()]
        return min(deltas), math.fsum(deltas)

    fit_selected = max(range(101), key=lambda p: rank(p, 'fit'))
    robust_full = max(range(101), key=lambda p: rank(p, 'full'))
    robust_holdout = max(range(101), key=lambda p: rank(p, 'test'))
    main = results['main']
    main_full = max(range(101), key=lambda p: main[str(p)]['full']['calmar'])
    main_holdout = max(range(101), key=lambda p: main[str(p)]['test']['calmar'])
    evidence = (Path(__file__), SOURCE / 'protocol.json', old_path, account_path, signal_path)
    hashes = {**protocol['inputs'], **spot_hashes, **checked, **long_checks, **{str(p): sha(p) for p in evidence}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_shared_bubble_leg_mix_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, funding=base.FUNDING, threshold_pp=5,
        short_policy='shared_SOXX_early_bubble_own_MA200_25pct_cover_month_start_unlock',
        leg_weights_pp=list(range(101)), within_leg='equal', fit_end='2023-12-31', test_start='2024-01-01'))
    save(folder, 'results.json', dict(scenarios=results, fit_selected=fit_selected, robust_full=robust_full,
        robust_holdout=robust_holdout, main_full=main_full, main_holdout=main_holdout))
    assert main_inputs is not None
    for p in {75, fit_selected, robust_full, robust_holdout, main_full, main_holdout}:
        rows, _ = base.replay(sample, main_inputs, (p / 100, (100 - p) / 100))
        save(folder, f'accounts/{p}.json', rows)
    lines = ['# 共用 SOXX 提前解除版的空多配比', '',
        f'同窗 {start} 至 {end}。全网格 101 档。各腿内部等权，每日按全仓 5 点分层再平衡。',
        '两腿共用 SOXX 泡沫观察和提前解除。空腿各份破自身年线回补 25%，月首复核防守锁，普通补空按完整周。',
        'SOXS 年化名义资金费 5.7%。训练截至 2023 年，2024 年起留后。', '',
        '|主情景空／多|全期年化|最大回撤|Calmar|2022 年收益|留后年化|留后回撤|留后 Calmar|近期回撤|',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for p in sorted(set(range(0, 101, 5)) | {fit_selected, robust_full, robust_holdout, main_full, main_holdout}):
        row = main[str(p)]
        f, t = row['full'], row['test']
        lines.append(f'|{p}/{100-p}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                     f'{row["year2022"]["return_in_window"]:.2%}|{t["cagr"]:.2%}|{t["drawdown"]:.2%}|'
                     f'{t["calmar"]:.3f}|{row["wave"]["drawdown"]:.2%}|')
    lines += ['', f'训练四情景稳健 Calmar 档为 {fit_selected}/{100-fit_selected}。',
              f'主情景全期最高 Calmar 为 {main_full}/{100-main_full}，四情景全期稳健档为 {robust_full}/{100-robust_full}。',
              f'主情景留后最高为 {main_holdout}/{100-main_holdout}，四情景留后稳健档为 {robust_holdout}/{100-robust_holdout}。',
              '四情景复现原 75/25 和 100/0 对照，主情景逐日一致。价格及资金费使用历史近似。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
