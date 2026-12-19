"""Compare daily versus month-first release of the ordinary SOXS weather cover."""
import datetime as dt
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_bubble_early_release as early, weather_policy, weather_soxlb_leg_mix as base
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

mix, three = base.mix, base.three
SOURCE = three.ROOT / 'research/weather_bubble_early_release_20261106T230815_563135Z'
SPOT = three.ROOT / 'research/weather_soxlb_spot_20261106T224728_198025Z/manifest.json'


def ordinary_levels(days, raw, strict, bridge, clock):
    ordinary = weather_policy.schedule(days, raw, clock)
    levels = {d: max(1. if strict[d]['extra_active'] else 0., .75 if bridge[d] else 0.,
                     .25 if ordinary[d]['active'] else 0.) for d in days}
    return ordinary, levels


def run():
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_hashes = base.read_spot(SPOT)
    read_short = mix.sizes.previous.inputs
    source, captured = observe(read_short, {read_short: lambda v: v['raw_risk']})
    raw = captured[read_short]
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = source
    bundle, captured = observe(mix.long.long_inputs, {mix.long.long_inputs: lambda v: v['bubble']},
                               days, prices, dividends)
    market, distributions, signals, carry, long_checks, _ = bundle
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (protocol['start'], protocol['end'])
    assert list(spot) == [d for d in sample if d >= next(iter(spot))]
    sahm = {d: r['SOXX']['sahm'] for d, r in signals.items()}
    soxx, qqq = ({d: market[s][d]['close'] for d in days} for s in ('SOXX', 'QQQ'))
    bubble, releases = early.bubble_path(captured[mix.long.long_inputs], soxx, early.qqq_volatility(days, qqq),
                                         sahm, early=True)
    signals = {d: {s: {**r, 'bubble': bubble[d]['active']} for s, r in v.items()} for d, v in signals.items()}
    first_spot = next(iter(spot))
    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    spot_divs = {**distributions, 'SOXL': {d: n for d, n in distributions['SOXL'].items() if d < first_spot}}
    prev = dict(zip(sample[1:], sample))
    uncertain = (set(distributions['SOXL']) & set(spot)) | {first_spot}
    signal_path = mix.sizes.SOURCE / 'signals.json'
    bridge = three.read(signal_path)['active']
    schedules = {clock: {s: ordinary_levels(days, raw[s], strict[s], bridge, clock) for s in three.SYMBOLS}
                 for clock in ('monthly', 'daily')}
    assert all(schedules['monthly'][s][0][d]['active'] == strict[s][d]['original_active']
               for s in three.SYMBOLS for d in days)
    ordinary_stats = {clock: dict(
        locked_sleeve_days=sum(schedule[d]['active'] for schedule, _ in sleeves.values() for d in sample),
        entries=sum(schedule[d]['entering'] for schedule, _ in sleeves.values() for d in sample),
        latest={s: {**schedule[end], 'raw': raw[s][end], 'combined_level': levels[end]}
                for s, (schedule, levels) in sleeves.items()}) for clock, sleeves in schedules.items()}
    relative = three.relative_features(days, prices, ends)
    previous_path = SOURCE / 'results.json'
    previous = three.read(previous_path)
    assert releases == list(previous['releases'])
    results, books = {}, {}
    windows = dict(full=(start, end), test=('2024-01-01', end), wave=('2026-06-23', end),
                   year2022=('2022-01-01', '2022-12-31'), covid=('2020-02-19', '2020-04-30'))
    for scenario, (neutral, slip, cash_yield) in base.SCENARIOS.items():
        dv = dividends['SOXS'] if neutral else {}
        cash = carry if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = base.SHORT_FEE + slip, base.SPOT_FEE + slip
        longs = [mix.long.replay(s, signals, spot_market, spot_divs, cash, long_fee, {})[0] for s in three.SYMBOLS]
        if any(marks[prev[d]]['asset'] == 'SOXL' for marks in longs for d in uncertain):
            raise ValueError('SOXLB_HELD_ACROSS_UNVERIFIED_TOKEN_EVENT')
        cases = {}
        for clock, sleeves in schedules.items():
            shorts = {s: three.sleeve_account(mix.targets.direct.replay(
                bars, ends, relative, dv, forecasts, levels, 1., base.FUNDING, slip))
                for s, (_, levels) in sleeves.items()}
            inputs = base.pack(sample, [mix.short_marks(a, bars, sample) for a in shorts.values()] + longs,
                               [short_fee] * 3 + [long_fee] * 3)
            portfolio, moves = base.replay(sample, inputs, (.75, .25))
            standalone, _ = base.replay(sample, inputs, (1., 0.))
            ordinary_fills = sum(f['execution_date'] >= start and f['reason'] == 'WEATHER_COVER'
                                 and sleeves[s][1][f['signal_date']] == .25
                                 for s, a in shorts.items() for f in a['fills'])
            refills = sum(f['execution_date'] >= start and f['reason'] == 'REFILL'
                          for a in shorts.values() for f in a['fills'])
            cases[clock] = dict(
                portfolio={w: mix.measure(portfolio, *dates) for w, dates in windows.items()},
                standalone={w: mix.measure(standalone, *dates) for w, dates in windows.items()},
                ordinary_fills=ordinary_fills, ordinary_refills=refills, rebalances=moves,
                min_equity=min(r['intraday_lower_bound'] for r in portfolio + standalone))
            if clock == 'monthly':
                ref = previous['scenarios'][scenario]['early']
                assert all(cases[clock]['portfolio'][w] == ref[w] for w in ('full', 'wave', 'year2022'))
                assert moves == ref['rebalances']
                if scenario == 'main':
                    assert portfolio == three.read(SOURCE / 'accounts/early.json')
            if scenario == 'main':
                books[clock] = dict(portfolio=portfolio, standalone=standalone)
        results[scenario] = cases
        print(scenario + ' complete', flush=True)

    paths = (Path(__file__), SOURCE / 'protocol.json', previous_path, SOURCE / 'accounts/early.json', signal_path)
    hashes = {**protocol['inputs'], **spot_hashes, **checked, **long_checks, **{str(p): sha(p) for p in paths}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_short_daily_release_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, funding=base.FUNDING,
        goal=[.75, .25], threshold_pp=5, only_change='ordinary_25_percent_exit_clock',
        entry_clock='completed_daily_close', regular_refill='completed_week_close'))
    save(folder, 'results.json', dict(scenarios=results, ordinary_states=ordinary_stats))
    for name, book in books.items():
        save(folder, f'accounts/{name}.json', book)
    lines = ['# SOXS 普通 25% 防守每日解除对照', '',
        f'同窗 {start} 至 {end}。每天收盘检查普通防守两条原始触发条件，均为假即解除对应份额。',
        '同样每天可触发入险。两尺 75%、三尺全平、其他门禁和完整周补空沿用。',
        '75/25 采用每日分层 5 点规则、SOXS 年化资金费 5.7% 和长腿提前解除研究版。空腿单独组按 100/0 计。',
        '', '|成本情景|解除规则|账户|年化|最大回撤|Calmar|近期回撤|2022 年收益|普通 25% 回补次数|普通补空次数|',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for clock, variant in cases.items():
            label = '月首' if clock == 'monthly' else '每日'
            for kind, account in (('portfolio', '75/25'), ('standalone', '空腿单独')):
                r = variant[kind]
                f = r['full']
                lines.append(f'|{scenario}|{label}|{account}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|'
                             f'{f["calmar"]:.3f}|{r["wave"]["drawdown"]:.2%}|{r["year2022"]["return_in_window"]:.2%}|'
                             f'{variant["ordinary_fills"]}|{variant["ordinary_refills"]}|')
    lines += ['', '四成本情景复现月首版组合指标，主情景逐日净值一致。回补和补空次数为三份底层订单合计。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
