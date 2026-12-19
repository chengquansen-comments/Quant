"""Optimize the ordinary SOXS defense release clock without changing entry."""
from dataclasses import asdict, dataclass
import datetime as dt
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_short_daily_release as prior, weather_signals
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

base, early, mix, three = prior.base, prior.early, prior.mix, prior.three
SOURCE = three.ROOT / 'research/weather_short_daily_release_20261106T235936_747570Z'


@dataclass(frozen=True)
class Release:
    label: str
    clean: int = 1
    min_lock: int = 0
    buffer: float = 0.
    clock: str = 'daily'


RULES = {'monthly': Release('原月首', clock='monthly'), 'daily': Release('原每日'),
         'weekly': Release('完整周末检查解除', clock='weekly')}
RULES.update({f'clean{n}': Release(f'连续 {n} 日无风险', clean=n) for n in (2, 3, 5, 8, 10, 15, 20)})
RULES.update({f'lock{n}': Release(f'至少锁 {n} 日', min_lock=n) for n in (5, 10, 15, 20)})
RULES.update(lock10_clean3=Release('至少锁 10 日＋连续清晰 3 日', clean=3, min_lock=10),
             lock20_clean5=Release('至少锁 20 日＋连续清晰 5 日', clean=5, min_lock=20))
RULES.update({f'band{n}': Release(f'{n} 点退出缓冲', buffer=n / 100) for n in (1, 2, 3)})
RULES.update(band1_clean3=Release('1 点退出缓冲＋连续清晰 3 日', clean=3, buffer=.01),
             band2_clean5=Release('2 点退出缓冲＋连续清晰 5 日', clean=5, buffer=.02),
             bubble_daily=Release('泡沫破位每日／相对弱势月首', clock='bubble_daily'),
             relative_daily=Release('相对弱势每日／泡沫破位月首', clock='relative_daily'))


def release_schedule(days, features, ends, rule):
    if rule.clock in ('bubble_daily', 'relative_daily'):
        branch = 'bubble' if rule.clock == 'bubble_daily' else 'relative'
        states = [prior.weather_policy.schedule(days, {d: features[d][k] for d in days},
                                                'daily' if k == branch else 'monthly')
                  for k in ('bubble', 'relative')]
        return {d: any(s[d]['active'] for s in states) for d in days}
    if rule.clock == 'monthly' or rule == RULES['daily']:
        states = prior.weather_policy.schedule(days, {d: features[d]['raw'] for d in days}, rule.clock)
        return {d: r['active'] for d, r in states.items()}
    active, entered, clean = False, None, 0
    output = {}
    for i, day in enumerate(days):
        row = features[day]
        if row['raw'] is True:
            if not active:
                active, entered = True, i
            clean = 0
        elif active:
            buffered = (not rule.buffer or (
                (not row['qqq_above'] or row['relative_return'] >= rule.buffer)
                and (not row['bubble_active'] or row['year_ratio'] >= 1 + rule.buffer)))
            clean = clean + 1 if row['raw'] is False and buffered else 0
            if (rule.clock != 'weekly' or day in ends) and clean >= rule.clean and i - entered >= rule.min_lock:
                active = False
        output[day] = active
    return output


def release_features(days, total_returns, raw):
    result = {}
    for s in three.SYMBOLS:
        dates = sorted(total_returns[s])
        own, qqq, spy = ({d: total_returns[k][d] for d in dates} for k in (s, 'QQQ', 'SPY'))
        rows = weather_signals.build(dates, own, qqq, spy, [])['rows']
        result[s] = {}
        for d in days:
            r = rows[d]
            assert r['risks']['price_combined'] == raw[s][d] and r['ready']
            result[s][d] = dict(raw=raw[s][d], relative=r['relative126_risk'],
                bubble=r['risks']['bubble_trend'], bubble_active=r['bubble_active'],
                qqq_above=qqq[d] > r['qqq_ma200'], relative_return=r['relative126'],
                year_ratio=own[d] / r['ma200'])
    return result


def run():
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_hashes = base.read_spot(prior.SPOT)
    read_short = mix.sizes.previous.inputs
    source, captured = observe(read_short, {read_short: lambda v: (v['raw_risk'], v['tr'])})
    raw, returns = captured[read_short]
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = source
    features = release_features(days, returns, raw)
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
    states = {name: {s: release_schedule(days, features[s], ends, rule) for s in three.SYMBOLS}
              for name, rule in RULES.items()}
    assert all(states['monthly'][s][d] == strict[s][d]['original_active'] for s in three.SYMBOLS for d in days)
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
            portfolio, _ = base.replay(sample, inputs, (.75, .25))
            standalone, _ = base.replay(sample, inputs, (1., 0.))
            fills = [(s, f) for s, a in shorts.items() for f in a['fills'] if f['execution_date'] >= start]
            variants[name] = dict(
                portfolio={w: mix.measure(portfolio, *dates) for w, dates in windows.items()},
                standalone={w: mix.measure(standalone, *dates) for w, dates in windows.items()},
                ordinary_covers=sum(f['reason'] == 'WEATHER_COVER' and sleeves[s][f['signal_date']] == .25
                                    for s, f in fills),
                ordinary_refills=sum(f['reason'] == 'REFILL' for _, f in fills),
                locked_sleeve_days=sum(v[d] for v in states[name].values() for d in sample),
                min_equity=min(row['intraday_lower_bound'] for row in portfolio + standalone))
            if name in ('monthly', 'daily'):
                for k in ('portfolio', 'standalone'):
                    assert all(variants[name][k][w] == old[scenario][name][k][w] for w in ('full', 'wave', 'year2022'))
                assert variants[name]['ordinary_covers'] == old[scenario][name]['ordinary_fills']
                assert variants[name]['ordinary_refills'] == old[scenario][name]['ordinary_refills']
                if scenario == 'main':
                    assert dict(portfolio=portfolio, standalone=standalone) == three.read(SOURCE / 'accounts' / f'{name}.json')
            if scenario == 'main':
                books[name] = dict(portfolio=portfolio, standalone=standalone)
        results[scenario] = variants
        print(scenario + ' complete', flush=True)

    def score(name):
        deltas = [v[name]['portfolio']['fit']['calmar'] - v['monthly']['portfolio']['fit']['calmar']
                  for v in results.values()]
        return min(deltas), sum(deltas)

    candidates = [k for k in RULES if k not in ('monthly', 'daily')]
    selected = max(candidates, key=score)
    main = results['main']
    best = max(candidates, key=lambda name: main[name]['portfolio']['full']['calmar'])
    paths = (Path(__file__), SOURCE / 'protocol.json', old_path, signal_path,
             SOURCE / 'accounts/monthly.json', SOURCE / 'accounts/daily.json')
    hashes = {**protocol['inputs'], **spot_hashes, **checked, **long_checks, **{str(p): sha(p) for p in paths}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_short_release_grid_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, funding=base.FUNDING, goal=[.75, .25],
        threshold_pp=5, fit_end='2023-12-31', test_start='2024-01-01',
        rules={k: asdict(v) for k, v in RULES.items()}, changed='ordinary_25_percent_exit_only'))
    save(folder, 'results.json', dict(scenarios=results, selected=selected, full_best=best))
    for name in {'monthly', 'daily', selected, best}:
        save(folder, f'accounts/{name}.json', books[name])
    lines = ['# SOXS 空腿普通防守解除优化', '',
        f'同窗 {start} 至 {end}。75/25 分层每日 5 点，SOXS 资金费 5.7%，长腿沿用提前解除。',
        '普通 25% 入险仍按每日原信号。退出缓冲要求泡沫期本尺高于 MA200 指定比例，并在 QQQ 年线上时要求本尺半年领先 SPY 指定百分点。',
        '最短锁定天数从触发后的交易日开始计。完整周补空、75% 和全平门禁照原规则。',
        '用截至 2023 年四成本情景最弱 Calmar 改善排序，2024 年起留后。全期最高另列为回看。',
        '', '|主情景规则|组合年化|最大回撤|Calmar|留后 Calmar|2018 回撤|2022 收益|近期回撤|25% 回补次数|',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name, r in main.items():
        p = r['portfolio']
        f = p['full']
        lines.append(f'|{RULES[name].label}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                     f'{p["test"]["calmar"]:.3f}|{p["year2018"]["drawdown"]:.2%}|'
                     f'{p["year2022"]["return_in_window"]:.2%}|{p["wave"]["drawdown"]:.2%}|{r["ordinary_covers"]}|')
    lines += ['', f'训练选出 {RULES[selected].label}。主情景全期最高候选为 {RULES[best].label}。',
              '两组旧基准四情景复现，主情景逐日一致。空腿单独和其他成本见完整结果。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
