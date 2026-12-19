"""Check both allocation layers against total portfolio equity at every open."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from . import weather_sleeve_balance_band as band
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha

mix, three, EQUAL = band.mix, band.three, band.EQUAL
SOURCE = three.ROOT / 'research/weather_sleeve_band_20261106T213727_273044Z'
OUTER = (.75, .25)
THRESHOLDS = (1, 2, 3, 4, 5, 7.5, 10)


def opening_rebalance(values, exposure, threshold, fee):
    gross = math.fsum(values)
    short, long = math.fsum(values[:3]), math.fsum(values[3:])
    costs = {}
    values = list(values)
    if abs(short / gross - OUTER[0]) > threshold + 1e-12:
        desired = [v / short * OUTER[0] for v in values[:3]]
        desired += [v / long * OUTER[1] for v in values[3:]]
        net, costs['outer'] = mix.net_transfer(values, desired, exposure, fee)
        values = [net * weight for weight in desired]
    total = math.fsum(values)
    for name, span, target in (('short', slice(0, 3), OUTER[0] / 3), ('long', slice(3, 6), OUTER[1] / 3)):
        current = values[span]
        if max(abs(v / total - target) for v in current) > threshold + 1e-12:
            net, costs[name] = mix.net_transfer(current, EQUAL, exposure[span], fee)
            values[span] = [net / 3] * 3
    assert math.isclose(math.fsum(values) + math.fsum(costs.values()), gross, rel_tol=1e-12, abs_tol=1e-12)
    return values, costs


def replay(days, sleeves, seed, threshold, fee):
    units = seed
    rows, events = [], []
    for day in days:
        parts = [sleeve[day] for sleeve in sleeves]
        opens = [part['before_open'] for part in parts]
        values = [unit * nav for unit, nav in zip(units, opens, strict=True)]
        gross = math.fsum(values)
        exposure = [part['pre_notional'] / nav for part, nav in zip(parts, opens, strict=True)]
        after, costs = opening_rebalance(values, exposure, threshold, fee)
        if costs:
            units = [v / nav for v, nav in zip(after, opens, strict=True)]
            net = math.fsum(after)
            events.append(dict(date=day, costs=costs, before_weights=[v / gross for v in values],
                               after_weights=[v / net for v in after]))
        closes = [unit * part['nav'] for unit, part in zip(units, parts, strict=True)]
        nav = math.fsum(closes)
        low = min(gross, math.fsum(after),
                  math.fsum(unit * part['low_nav'] for unit, part in zip(units, parts, strict=True)))
        if min(nav, low) <= 0:
            raise ValueError(f'PORTFOLIO_WEIGHT_BAND_NONPOSITIVE:{day}')
        rows.append(dict(date=day, nav=nav, intraday_lower_bound=low, short_weight=math.fsum(closes[:3]) / nav))
    return rows, events


def metrics(rows, start, end, counts):
    return dict(full=mix.measure(rows, start, end), wave=mix.measure(rows, '2026-06-23', end),
                rebalances=counts, minimum_intraday_equity=min(r['intraday_lower_bound'] for r in rows))


def run():
    protocol_path = SOURCE / 'protocol.json'
    protocol = three.read(protocol_path)
    verify_hashes(protocol['inputs'])
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = mix.sizes.previous.inputs()
    market, distributions, signals, carry, long_checks, _ = mix.long.long_inputs(days, prices, dividends)
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (protocol['start'], protocol['end'])
    weekly = set(sample[:-1]) & ends
    monthly = {d for d, following in zip(sample, sample[1:]) if d[:7] != following[:7]}
    monthly_targets = dict.fromkeys(monthly, OUTER)
    signal_path = mix.sizes.SOURCE / 'signals.json'
    active = three.read(signal_path)['active']
    levels = {s: {d: max(1. if v['extra_active'] else .25 if v['original_active'] else 0.,
                         .75 if active[d] else 0.) for d, v in rows.items()} for s, rows in strict.items()}
    relative = three.relative_features(days, prices, ends)
    funding = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    results_path, account_path = SOURCE / 'results.json', SOURCE / 'accounts/5_5.json'
    previous = three.read(results_path)['scenarios']
    previous_account = three.read(account_path)
    scenarios, accounts = {}, {}
    for scenario, archived in previous.items():
        dv = dividends['SOXS'] if scenario.startswith('neutralized_') else {}
        fund, slip = (2 * funding, .003) if scenario.endswith('_stress') else (funding, .001)
        fee = slip + .00036
        shorts = [three.sleeve_account(mix.targets.direct.replay(
            bars, ends, relative, dv, forecasts, levels[s], 1., fund, slip)) for s in three.SYMBOLS]
        prior = [next(r for r in reversed(a['ledger']) if r['date'] < start)['nav'] for a in shorts]
        short_seed = [n / math.fsum(prior) for n in prior]
        short_marks = [mix.short_marks(a, bars, sample) for a in shorts]
        long_marks = [mix.long.replay(s, signals, market, distributions, carry, fee, {})[0]
                      for s in three.SYMBOLS]
        scheduled = []
        for marks, seed, clock in ((short_marks, short_seed, weekly), (long_marks, EQUAL, monthly)):
            dates = band.threshold_dates(sample, marks, seed, clock, fee)
            scheduled.append(band.balance(sample, marks, seed, dates, fee))
        ((short, short_events), (long, long_events)) = scheduled
        rows, allocations = mix.mix(sample, (short, long), OUTER, monthly_targets, fee)
        counts = dict(outer=len(allocations), short=len(short_events), long=len(long_events))
        reference = metrics(rows, start, end, counts)
        assert all(reference[key] == archived['5_5'][key] for key in ('full', 'wave'))
        if scenario == 'neutralized_main':
            assert canonical(dict(ledger=rows, outer_allocations=allocations, short_transfers=short_events,
                                  long_transfers=long_events)) == canonical(previous_account)
        result = {'reference': reference}
        seed = [OUTER[0] * w for w in short_seed] + [OUTER[1] * w for w in EQUAL]
        for pp in THRESHOLDS:
            rows, events = replay(sample, short_marks + long_marks, seed, pp / 100, fee)
            counts = {name: sum(name in e['costs'] for e in events) for name in ('outer', 'short', 'long')}
            name = str(pp)
            result[name] = metrics(rows, start, end, counts)
            if scenario == 'neutralized_main':
                accounts[name] = dict(ledger=rows, transfers=events)
        scenarios[scenario] = result
        print(scenario + ' complete', flush=True)

    evidence = (Path(__file__), protocol_path, results_path, account_path, signal_path)
    checks = {**protocol['inputs'], **checked, **long_checks, **{str(p): sha(p) for p in evidence}}
    verify_hashes(checks)
    folder = three.ROOT / 'research' / ('weather_portfolio_weight_band_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=checks, start=start, end=end, thresholds_pp=THRESHOLDS,
        denominator='total_portfolio_open_equity', outer_targets=OUTER,
        sleeve_targets=[OUTER[0] / 3] * 3 + [OUTER[1] / 3] * 3,
        sequence='outer_then_both_inner_checks', strict_threshold=True, execution='same_open'))
    save(folder, 'results.json', dict(scenarios=scenarios, benchmark_parities=len(scenarios)))
    for name, account in accounts.items():
        save(folder, f'accounts/{name}.json', account)
    lines = ['# 全仓权重每日阈值再平衡', '',
        f'同窗 {start} 至 {end}。近期波段从 2026-06-22 收盘起。',
        '每天开盘以全组合净值为分母。腿间目标 75% 和 25%，空腿各份目标 25%，长腿各份目标 8⅓%。',
        '先检查腿间，触发时将两腿资本调回 75/25，按原比例缩放每腿三份。再以调资后同一快照检查两腿内部，触发的腿将自身三份均分。',
        '超过阈值才执行，同一开盘估值和模拟成交，按各份名义变动绝对额计费。原风控、恢复和交易费用沿用。', '',
        '|成本情景|每日统一门槛|年化|最大回撤|Calmar|近期收益|近期回撤|腿间 / 空腿内 / 长腿内次数|',
        '|---|---|---:|---:|---:|---:|---:|---:|']
    for scenario, variants in scenarios.items():
        for name, result in variants.items():
            label = '前轮周／月 5 点对照' if name == 'reference' else name + ' 个百分点'
            f, w, n = result['full'], result['wave'], result['rebalances']
            lines.append(f'|{scenario}|{label}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                         f'{w["return_in_window"]:.2%}|{w["drawdown"]:.2%}|{n["outer"]}/{n["short"]}/{n["long"]}|')
    lines += ['', '四成本情景均复现前轮周／月对照，主情景逐日账本一致。ETF 日线开盘价、资金费代理和实际成交口径有差异。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
