"""Rebuild the published four-condition early exit for the SOXLB long leg."""
import argparse
import datetime as dt
import math
from pathlib import Path
import statistics

from tools.data_center.storage import UTC, atomic_write, xnys_calendar
from . import weather_soxlb_leg_mix as base
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

mix, three = base.mix, base.three
SOURCE = three.ROOT / 'research/weather_soxlb_leg_mix_20261106T225100_566931Z'


def qqq_volatility(days, closes):
    returns = [math.log(closes[b] / closes[a]) for a, b in zip(days, days[1:])]
    return {d: statistics.stdev(returns[i - 20:i]) * math.sqrt(252)
            for i, d in enumerate(days) if i >= 20}


def bubble_path(bubble, soxx, volatility, sahm, *, early):
    armed, expiry, episode, peak = True, None, None, None
    observed, released = {}, []
    for i, (day, row) in enumerate(bubble.items()):
        raw = row['bubble_raw']
        active = expiry is not None and i < expiry
        price = soxx.get(day)
        if not active and row['bubble_ready']:
            if not raw:
                armed = True
            elif armed:
                episode, expiry, active, armed, peak = day, i + 504, True, False, price
        if active and price is not None and peak is not None:
            peak = max(peak, price)
        if not early:
            assert active == row['bubble_active']
        if day not in sahm:
            continue
        dd = 1 - price / peak if active and price is not None and peak is not None else None
        vol, recession = volatility.get(day), sahm[day]
        checks = dict(drawdown=dd is not None and dd + 1e-12 >= .4, bubble_off=not raw,
                      sahm=recession is not None and recession < .5, qqq_vol=vol is not None and vol < .30)
        release = early and active and all(checks.values())
        if release:
            expiry, active, armed = None, False, True
            released.append(day)
        observed[day] = dict(episode=episode, active=active, released=release, drawdown=dd,
                             peak=peak, soxx_close=price, bubble_raw=raw, sahm=recession, qqq_vol=vol,
                             checks=checks)
    return observed, released


def latest_gate(path, trace, histories, closes, sahm):
    new = three.read(path)
    hashes = {e['path']: e['sha256'] for e in new['evidence'].values()}
    hashes[str(path)] = sha(path)
    verify_hashes(hashes)
    day, previous = new['day'], next(reversed(trace))
    assert xnys_calendar().next_session(previous).date().isoformat() == day
    actions = three.read(new['evidence']['actions']['path'])['corporate_actions']
    normalized = {}
    for s, values in closes.items():
        split = math.prod(r['new_rate'] / r['old_rate'] for kind in ('forward_splits', 'reverse_splits')
                          for r in actions.get(kind, ()) if r['symbol'] == s and r['ex_date'] == previous)
        scale = next((factor for factor in (1., split)
                      if math.isclose(new['previous_price'][s] * factor, values[previous], rel_tol=1e-8)), None)
        if scale is None:
            raise ValueError(f'EARLY_RELEASE_OVERLAP_UNIT_MISMATCH:{s}:{previous}')
        normalized[s] = new['price'][s] * scale
    prev_days = list(trace)
    latest_tr = {s: series[previous] * normalized[s] / closes[s][previous] for s, series in histories.items()}
    raw = (latest_tr['SOXX'] / histories['SOXX'][prev_days[-504]] >= 2 and
           latest_tr['SOXX'] / histories['SOXX'][prev_days[-504]]
           - latest_tr['SPY'] / histories['SPY'][prev_days[-504]] >= 1 and
           latest_tr['SOXX'] / histories['SOXX'][prev_days[-1260]] >= 1.5)
    next_trace = {**trace, day: dict(bubble_ready=True, bubble_raw=raw)}
    soxx = {**closes['SOXX'], day: normalized['SOXX']}
    qqq = {**closes['QQQ'], day: normalized['QQQ']}
    states, _ = bubble_path(next_trace, soxx, qqq_volatility(list(qqq), qqq), {**sahm, day: new['sahm']}, early=True)
    return day, {**states[day], 'soxx_exchange_close': new['price']['SOXX']}, hashes


def run(spot_manifest, latest_manifest):
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_hashes = base.read_spot(spot_manifest)
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = mix.sizes.previous.inputs()
    bundle, captured = observe(mix.long.long_inputs, {
        mix.long.long_inputs: lambda v: (v['bubble'], {'SOXX': v['tr'], 'SPY': v['index']['SPY']})
    }, days, prices, dividends)
    market, distributions, signals, carry, long_checks, _ = bundle
    trace, histories = captured[mix.long.long_inputs]
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (protocol['start'], protocol['end'])
    assert list(spot) == [d for d in sample if d >= next(iter(spot))]
    closes = {s: {d: market[s][d]['close'] for d in days} for s in ('SOXX', 'QQQ', 'SPY')}
    vol = qqq_volatility(days, closes['QQQ'])
    sahm = {d: r['SOXX']['sahm'] for d, r in signals.items()}
    fixed, _ = bubble_path(trace, closes['SOXX'], vol, sahm, early=False)
    early, releases = bubble_path(trace, closes['SOXX'], vol, sahm, early=True)
    assert all(fixed[d]['active'] == signals[d]['SOXX']['bubble'] for d in sample)
    early_signals = {d: {s: {**r, 'bubble': early[d]['active']} for s, r in day.items()}
                     for d, day in signals.items()}
    latest_day, latest, latest_hashes = end, early[end], {}
    if latest_manifest is not None:
        latest_day, latest, latest_hashes = latest_gate(latest_manifest, trace, histories, closes, sahm)
    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    first_spot = next(iter(spot))
    spot_divs = {**distributions, 'SOXL': {d: n for d, n in distributions['SOXL'].items() if d < first_spot}}
    unknown_divs = set(distributions['SOXL']) & set(spot)
    prev = dict(zip(sample[1:], sample))
    signal_path = mix.sizes.SOURCE / 'signals.json'
    active = three.read(signal_path)['active']
    levels = {s: {d: max(1. if v['extra_active'] else .25 if v['original_active'] else 0.,
                         .75 if active[d] else 0.) for d, v in rows.items()} for s, rows in strict.items()}
    relative = three.relative_features(days, prices, ends)
    previous_path = SOURCE / 'results.json'
    previous = three.read(previous_path)['scenarios']
    results, books, trades = {}, {}, {}
    for scenario, (neutral, slip, cash_yield) in base.SCENARIOS.items():
        dv = dividends['SOXS'] if neutral else {}
        cash = carry if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = base.SHORT_FEE + slip, base.SPOT_FEE + slip
        shorts = [three.sleeve_account(mix.targets.direct.replay(
            bars, ends, relative, dv, forecasts, levels[s], 1., base.FUNDING, slip)) for s in three.SYMBOLS]
        short_marks = [mix.short_marks(a, bars, sample) for a in shorts]
        outcomes = {}
        for name, config in (('fixed', signals), ('early', early_signals)):
            longs, soxl_orders = [], []
            for s in three.SYMBOLS:
                marks, fills = mix.long.replay(s, config, spot_market, spot_divs, cash, long_fee, {})
                if any(marks[prev[d]]['asset'] == 'SOXL' for d in unknown_divs | {first_spot}):
                    raise ValueError('SOXLB_HELD_ACROSS_UNVERIFIED_TOKEN_EVENT')
                longs.append(marks)
                soxl_orders.extend({**f, 'sleeve': s} for f in fills if f['asset'] == 'SOXL')
            inputs = base.pack(sample, short_marks + longs, [short_fee] * 3 + [long_fee] * 3)
            rows, moves = base.replay(sample, inputs, (.75, .25))
            outcome = dict(full=mix.measure(rows, start, end), wave=mix.measure(rows, '2026-06-23', end),
                year2022=mix.measure(rows, '2022-01-01', '2022-12-31'),
                spot_fills=sum(f['date'] >= first_spot for f in soxl_orders),
                rebalances=moves, minimum_intraday_equity=min(r['intraday_lower_bound'] for r in rows))
            if name == 'fixed':
                assert all(outcome[k] == previous[scenario]['75'][k] for k in ('full', 'wave', 'rebalances'))
                if scenario == 'main':
                    assert rows == three.read(SOURCE / 'accounts/75.json')
            if scenario == 'main':
                books[name], trades[name] = rows, soxl_orders
            outcomes[name] = outcome
        results[scenario] = outcomes
        print(scenario + ' complete', flush=True)

    evidence = (Path(__file__), SOURCE / 'protocol.json', previous_path, SOURCE / 'accounts/75.json', signal_path)
    hashes = {**protocol['inputs'], **spot_hashes, **checked, **long_checks, **latest_hashes,
              **{str(p): sha(p) for p in evidence}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_bubble_early_release_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, latest=latest_day,
         strategy='soxs-soxl-weather-layered-daily-75-25-band5-bubble-early-v1',
         drawdown_peak='running_SOXX_close_since_bubble_entry', qqq_vol='20_log_returns_sample_stdev_annualized_252',
         funding=.057, goal=[.75, .25], threshold_pp=5, execution='next_open_after_signal_close'))
    save(folder, 'results.json', dict(scenarios=results, releases={d: early[d] for d in releases},
         latest=dict(date=latest_day, **latest), soxl_fills=trades))
    for name, rows in books.items():
        save(folder, f'accounts/{name}.json', rows)
    lines = ['# 晴雨泡沫观察期提前解除', '',
        '已完成收盘时，SOXX 从本轮运行最高收盘回撤至少 40%、泡沫读数熄灭、Sahm 小于 0.50、QQQ 20 日年化波动率小于 30% 须同时成立。',
        '解除只开放三倍仓资格。各尺仍独立判断买入，收盘决策、下一开盘执行。后续泡沫读数再次亮起可开启新观察期。',
        f'同窗 {start} 至 {end}。空腿年化资金费 5.7%，三倍长档上市后用 SOXLB 现货。',
        f'历史提前解除日为 {", ".join(releases) or "无"}。最新单独核验日为 {latest_day}。',
        '', '|成本情景|规则|年化|最大回撤|Calmar|2022 年收益|2022 年回撤|近段回撤|',
        '|---|---|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for name, result in cases.items():
            label = '固定504日' if name == 'fixed' else '可提前解除'
            f, y = result['full'], result['year2022']
            lines.append(f'|{scenario}|{label}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                         f'{y["return_in_window"]:.2%}|{y["drawdown"]:.2%}|{result["wave"]["drawdown"]:.2%}|')
    lines += ['', '固定版四情景复现，主情景逐日账本一致。最新核验仅更新门禁判断，回测维持原有封存窗口。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('spot_manifest', type=Path)
    parser.add_argument('--latest', type=Path)
    args = parser.parse_args()
    run(args.spot_manifest.resolve(), args.latest.resolve() if args.latest else None)
