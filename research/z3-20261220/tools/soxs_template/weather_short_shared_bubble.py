"""Replay the long leg's shared SOXX bubble clock on the SOXS short leg."""
import datetime as dt
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_short_narrow_yearline as prior
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

base, early, mix, three, grid = prior.base, prior.early, prior.mix, prior.three, prior.grid
SOURCE = three.ROOT / 'research/weather_short_narrow_yearline_20261107T014045_888281Z'
RULES = {
    'original': ('原版各尺泡沫', 'local', False),
    'shared_fixed': ('共用 SOXX 固定观察期＋破线回补25%', 'fixed', False),
    'shared_early': ('共用 SOXX 提前解除＋破线回补25%', 'early', False),
    'flat_fixed': ('共用 SOXX 固定观察期内全平', 'fixed', True),
    'flat_early': ('共用 SOXX 观察期全平，可提前解除', 'early', True),
}


def bubble_levels(days, features, strict, bridge, shared, flat):
    risk = {d: (features[d]['raw'] if shared is None else
                features[d]['relative'] or shared[d] and features[d]['year_ratio'] < 1.) for d in days}
    ordinary = grid.prior.weather_policy.schedule(days, risk, 'monthly')
    levels = {d: max(1. if strict[d]['extra_active'] or (flat and shared[d]) else 0.,
                     .75 if bridge[d] else 0., .25 if ordinary[d]['active'] else 0.) for d in days}
    return ordinary, levels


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
    fixed = {d: trace[d]['bubble_active'] for d in days}
    early_gate = {d: observed[d]['active'] if d in observed else fixed[d] for d in days}
    gates = dict(local=None, fixed=fixed, early=early_gate)
    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    spot_divs = {**distributions, 'SOXL': {d: n for d, n in distributions['SOXL'].items() if d < first_spot}}
    prev = dict(zip(sample[1:], sample))
    uncertain = (set(distributions['SOXL']) & set(spot)) | {first_spot}
    signal_path = mix.sizes.SOURCE / 'signals.json'
    bridge = three.read(signal_path)['active']
    schedules = {name: {s: bubble_levels(days, rows, strict[s], bridge, gates[clock], flat)
                        for s, rows in features.items()} for name, (_, clock, flat) in RULES.items()}
    assert all(schedules['original'][s][0][d]['active'] == strict[s][d]['original_active']
               for s in three.SYMBOLS for d in days)
    relative = three.relative_features(days, prices, ends)
    old_path = SOURCE / 'results.json'
    old = three.read(old_path)['scenarios']
    windows = dict(full=(start, end), test=('2024-01-01', end), wave=('2026-06-23', end),
                   year2022=('2022-01-01', '2022-12-31'), covid=('2020-02-19', '2020-04-30'))
    results, books = {}, {}
    for scenario, (neutral, slip, cash_yield) in base.SCENARIOS.items():
        dv = dividends['SOXS'] if neutral else {}
        cash = carry if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = base.SHORT_FEE + slip, base.SPOT_FEE + slip
        longs = [mix.long.replay(s, signals, spot_market, spot_divs, cash, long_fee, {})[0] for s in three.SYMBOLS]
        if any(marks[prev[d]]['asset'] == 'SOXL' for marks in longs for d in uncertain):
            raise ValueError('SOXLB_HELD_ACROSS_UNVERIFIED_TOKEN_EVENT')
        cases = {}
        for name, sleeves in schedules.items():
            shorts, flat_days = [], set(sample)
            for s, (_, levels) in sleeves.items():
                a = mix.targets.direct.replay(bars, ends, relative, dv, forecasts, levels, 1., base.FUNDING, slip)
                flat_days.intersection_update(r['date'] for r in a['ledger'] if r['short_shares'] == 0)
                shorts.append(mix.short_marks(three.sleeve_account(a), bars, sample))
            inputs = base.pack(sample, shorts + longs, [short_fee] * 3 + [long_fee] * 3)
            portfolio, _ = base.replay(sample, inputs, (.75, .25))
            standalone, _ = base.replay(sample, inputs, (1., 0.))
            cases[name] = dict(portfolio={w: mix.measure(portfolio, *dates) for w, dates in windows.items()},
                               standalone={w: mix.measure(standalone, *dates) for w, dates in windows.items()},
                               no_short_days=len(flat_days),
                               min_equity=min(row['intraday_lower_bound'] for row in portfolio + standalone))
            if name == 'original':
                assert all(cases[name]['portfolio'][w] == old[scenario]['monthly'][w] for w in ('full', 'test', 'wave'))
                if scenario == 'main':
                    assert portfolio == three.read(SOURCE / 'accounts/monthly.json')
            if scenario == 'main':
                books[name] = dict(portfolio=portfolio, standalone=standalone)
        results[scenario] = cases
        print(scenario + ' complete', flush=True)

    evidence = (Path(__file__), SOURCE / 'protocol.json', old_path, SOURCE / 'accounts/monthly.json', signal_path)
    hashes = {**protocol['inputs'], **spot_hashes, **checked, **long_checks, **{str(p): sha(p) for p in evidence}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_short_shared_bubble_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, funding=base.FUNDING,
        goal=[.75, .25], threshold_pp=5, variants=RULES, ordinary_exit='first_session_close_of_month'))
    save(folder, 'results.json', dict(scenarios=results, early_release_dates=releases,
        observed_sleeve_days={s: sum(rows[d]['bubble_active'] for d in sample) for s, rows in features.items()},
        shared_observation_days={k: sum(g[d] for d in sample) for k, g in gates.items() if g is not None}))
    for name, book in books.items():
        save(folder, f'accounts/{name}.json', book)
    lines = ['# 短腿共用长腿 SOXX 泡沫观察期', '',
        f'同窗 {start} 至 {end}。75/25、SOXS 资金费 5.7%，长腿用原提前解除研究版。',
        '比较各尺独立、共用 SOXX 固定 504 日、共用 SOXX 四条件提前解除。保留破本尺年线才触发 25% 的版本。',
        '另测观察期内全部回补 SOXS 空仓的严格对照。普通 25% 仍在月首复核，普通补空仍按完整周。', '',
        '|成本情景|方案|75/25 年化|最大回撤|Calmar|空腿年化|空腿回撤|空腿 Calmar|2022 组合收益|近期回撤|空腿零仓日|',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for name, row in cases.items():
            p, s = row['portfolio'], row['standalone']['full']
            f = p['full']
            lines.append(f'|{scenario}|{RULES[name][0]}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                         f'{s["cagr"]:.2%}|{s["drawdown"]:.2%}|{s["calmar"]:.3f}|'
                         f'{p["year2022"]["return_in_window"]:.2%}|{p["wave"]["drawdown"]:.2%}|{row["no_short_days"]}|')
    lines += ['', '四情景复现原版，主情景逐日账本一致。资金费和成交采用历史近似。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
