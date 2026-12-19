"""Research the bubble release gate independently of the long-leg recovery rules."""
from dataclasses import asdict, dataclass
import datetime as dt
from itertools import product
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_bubble_early_release as early, weather_soxlb_leg_mix as base
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

mix, three = base.mix, base.three
SOURCE = three.ROOT / 'research/weather_bubble_early_release_20261106T230815_563135Z'
SPOT = three.ROOT / 'research/weather_soxlb_spot_20261106T224728_198025Z/manifest.json'
LATEST = three.ROOT / 'research/weather_early_latest_20261106T230700_641994Z/manifest.json'
REFERENCE = 'd40_v30'


@dataclass(frozen=True)
class Release:
    depth: float | None = .40
    vol: float | None = .30
    sahm: float | None = .50
    raw_off: bool = True
    consecutive: int = 1
    latch_depth: bool = False


RULES = {'fixed': None}
RULES.update({f'd{d}_v{v}': Release(d / 100, v / 100) for d, v in product((30, 35, 40, 45), (25, 30, 35, 40))})
RULES.update(confirm2=Release(consecutive=2), confirm3=Release(consecutive=3),
             latch40=Release(latch_depth=True), latch35=Release(depth=.35, latch_depth=True),
             no_depth=Release(depth=None), no_vol=Release(vol=None), no_sahm=Release(sahm=None),
             no_raw_off=Release(raw_off=False))


def release_path(bubble, soxx, volatility, sahm, rule):
    armed, expiry, entry, peak = True, None, None, None
    deep_seen, streak = False, 0
    observed, releases = {}, []
    for i, (day, row) in enumerate(bubble.items()):
        raw = row['bubble_raw']
        active = expiry is not None and i < expiry
        price = soxx.get(day)
        if not active and row['bubble_ready']:
            if not raw:
                armed = True
            elif armed:
                entry, expiry, peak, active, armed = day, i + 504, price, True, False
                deep_seen, streak = False, 0
        if active and price is not None and peak is not None:
            peak = max(peak, price)
        if day not in sahm:
            continue
        drawdown = 1 - price / peak if active and price is not None and peak is not None else None
        risk, vol = sahm[day], volatility.get(day)
        triggered = False
        if active and rule is not None:
            depth_ok = rule.depth is None or (drawdown is not None and drawdown + 1e-12 >= rule.depth)
            deep_seen |= depth_ok
            passes = ((deep_seen if rule.latch_depth else depth_ok)
                      and (not rule.raw_off or not raw)
                      and (rule.sahm is None or risk is not None and risk < rule.sahm)
                      and (rule.vol is None or vol is not None and vol < rule.vol))
            streak = streak + 1 if passes else 0
            if streak >= rule.consecutive:
                expiry, active, armed, triggered = None, False, not raw, True
                releases.append(dict(date=day, episode=entry, drawdown=drawdown, qqq_vol=vol, sahm=risk, bubble_raw=raw))
        observed[day] = dict(episode=entry, active=active, released=triggered,
                             drawdown=drawdown, qqq_vol=vol, sahm=risk, bubble_raw=raw)
    return observed, releases


def run():
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_hashes = base.read_spot(SPOT)
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = mix.sizes.previous.inputs()
    data, captured = observe(mix.long.long_inputs, {
        mix.long.long_inputs: lambda v: (v['bubble'], {'SOXX': v['tr'], 'SPY': v['index']['SPY']})
    }, days, prices, dividends)
    market, distributions, signals, carry, long_checks, _ = data
    trace, histories = captured[mix.long.long_inputs]
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (protocol['start'], protocol['end'])
    first_spot = next(iter(spot))
    assert list(spot) == [d for d in sample if d >= first_spot]
    closes = {s: {d: market[s][d]['close'] for d in days} for s in ('SOXX', 'QQQ', 'SPY')}
    sahm = {d: r['SOXX']['sahm'] for d, r in signals.items()}
    volatility = early.qqq_volatility(days, closes['QQQ'])
    (latest_day, _, latest_hashes), captured = observe(early.latest_gate, {
        early.latest_gate: lambda v: (v['next_trace'], v['soxx'], v['qqq'], v['new']['sahm'])
    }, LATEST, trace, histories, closes, sahm)
    latest_trace, latest_soxx, latest_qqq, latest_sahm = captured[early.latest_gate]
    latest_vol = early.qqq_volatility(list(latest_qqq), latest_qqq)
    variants, gate_results = {}, {}
    for name, rule in RULES.items():
        path, releases = release_path(trace, closes['SOXX'], volatility, sahm, rule)
        latest, all_releases = release_path(latest_trace, latest_soxx, latest_vol, {**sahm, latest_day: latest_sahm}, rule)
        assert all(latest[d]['active'] == path[d]['active'] for d in sample)
        if name == 'fixed':
            assert all(path[d]['active'] == signals[d]['SOXX']['bubble'] for d in sample)
        elif name == REFERENCE:
            previous_path, _ = early.bubble_path(trace, closes['SOXX'], volatility, sahm, early=True)
            assert all(path[d]['active'] == previous_path[d]['active'] for d in sample)
        variants[name] = {d: {s: {**r, 'bubble': path[d]['active']} for s, r in v.items()} for d, v in signals.items()}
        gate_results[name] = dict(releases=releases, latest=dict(date=latest_day, **latest[latest_day]),
            this_episode_release=next((r['date'] for r in all_releases if r['episode'] == '2026-05-26'), None))

    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    spot_divs = {**distributions, 'SOXL': {d: n for d, n in distributions['SOXL'].items() if d < first_spot}}
    prev = dict(zip(sample[1:], sample))
    uncertain = (set(distributions['SOXL']) & set(spot)) | {first_spot}
    signal_path = mix.sizes.SOURCE / 'signals.json'
    active = three.read(signal_path)['active']
    levels = {s: {d: max(1. if v['extra_active'] else .25 if v['original_active'] else 0.,
                         .75 if active[d] else 0.) for d, v in rows.items()} for s, rows in strict.items()}
    relative = three.relative_features(days, prices, ends)
    previous_path = SOURCE / 'results.json'
    previous = three.read(previous_path)['scenarios']
    results = {}
    for scenario, (neutral, slip, cash_yield) in base.SCENARIOS.items():
        dv = dividends['SOXS'] if neutral else {}
        cash = carry if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = base.SHORT_FEE + slip, base.SPOT_FEE + slip
        shorts = [three.sleeve_account(mix.targets.direct.replay(
            bars, ends, relative, dv, forecasts, levels[s], 1., base.FUNDING, slip)) for s in three.SYMBOLS]
        short_marks = [mix.short_marks(a, bars, sample) for a in shorts]
        cases = {}
        for name, config in variants.items():
            longs = [mix.long.replay(s, config, spot_market, spot_divs, cash, long_fee, {}) for s in three.SYMBOLS]
            blocked = sorted(d for d in uncertain if any(marks[prev[d]]['asset'] == 'SOXL' for marks, _ in longs))
            if blocked:
                longs = [mix.long.replay(s, config, market, distributions, cash, long_fee, {}) for s in three.SYMBOLS]
            orders = [f for _, fills in longs for f in fills if f['asset'] == 'SOXL' and f['date'] >= first_spot]
            inputs = base.pack(sample, short_marks + [marks for marks, _ in longs], [short_fee] * 3 + [long_fee] * 3)
            rows, moves = base.replay(sample, inputs, (.75, .25))
            windows = {'full': (start, end), 'year2022': ('2022-01-01', '2022-12-31'),
                       'test': ('2024-01-01', end), 'wave': ('2026-06-23', end)}
            cases[name] = {k: mix.measure(rows, *dates) for k, dates in windows.items()}
            cases[name].update(rebalances=moves, spot_fills=None if blocked else len(orders),
                               first_soxlb_buy=None if blocked else min((f['date'] for f in orders if f['amount'] > 0), default=None),
                               proxy_only_events=blocked, minimum_intraday_equity=min(r['intraday_lower_bound'] for r in rows))
            if name in ('fixed', REFERENCE):
                label = 'fixed' if name == 'fixed' else 'early'
                assert all(cases[name][k] == previous[scenario][label][k]
                           for k in ('full', 'wave', 'year2022', 'rebalances'))
                if scenario == 'main':
                    assert rows == three.read(SOURCE / 'accounts' / f'{label}.json')
        results[scenario] = cases
        print(scenario + ' complete', flush=True)

    def score(name):
        deltas = [cases[name]['full']['calmar'] - cases[REFERENCE]['full']['calmar'] for cases in results.values()]
        return min(deltas), sum(deltas)

    grid_best = max((name for name in RULES if name.startswith('d')), key=score)
    paths = (Path(__file__), SOURCE / 'protocol.json', previous_path, signal_path,
             SOURCE / 'accounts/fixed.json', SOURCE / 'accounts/early.json')
    hashes = {**protocol['inputs'], **spot_hashes, **latest_hashes, **checked, **long_checks,
              **{str(p): sha(p) for p in paths}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_bubble_release_grid_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, latest=latest_day, funding=base.FUNDING,
         goal=[.75, .25], threshold_pp=5, rules={k: asdict(v) if v else None for k, v in RULES.items()},
         rule_effect='long_global_bubble_permission_only'))
    save(folder, 'results.json', dict(scenarios=results, gate=gate_results, grid_best=grid_best))
    lines = ['# 泡沫观察期提前解除门槛网格', '',
        f'同窗 {start} 至 {end}。最新门禁另核验至 {latest_day}。空腿资金费 5.7%，长腿执行原恢复规则。',
        '主网格固定泡沫读数熄灭和 Sahm 低于 0.50，扫回撤 30/35/40/45% 与波动率 25/30/35/40%。',
        '附加对照测试连续确认、记住本轮曾达回撤线和逐项移除门槛。需要未核验代币分配或上市换仓时，整组用 ETF 代理并单列。',
        '', '|规则|年化|最大回撤|Calmar|2022 收益|近期回撤|2022 解除|本轮解除|首笔 SOXLB 买入|',
        '|---|---:|---:|---:|---:|---:|---|---|---|']
    for name, r in results['main'].items():
        f = r['full']
        release_dates = gate_results[name]
        first = next((v['date'] for v in release_dates['releases'] if v['date'].startswith('2022')), '—')
        current = release_dates['this_episode_release'] or '—'
        trade = 'ETF 代理' if r['proxy_only_events'] else r['first_soxlb_buy'] or '—'
        lines.append(f'|{name}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                     f'{r["year2022"]["return_in_window"]:.2%}|{r["wave"]["drawdown"]:.2%}|{first}|{current}|{trade}|')
    lines += ['', f'主网格按四情景最小 Calmar 改善排序，历史最高为 {grid_best}。该排序使用全样本，属于事后诊断。',
              '四情景固定版和 40/30 原提前版复现，主情景逐日净值复现。泡沫解除只开放三倍仓资格。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
