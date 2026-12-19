"""Compare equal-weight clocks inside both legs of the monthly 75/25 champion."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_mix_study as mix
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha

three = mix.three
SOURCE = three.ROOT / 'research/weather_mix_20261106T124649_975546Z'
RECORD = three.ROOT / 'research_champions/soxs_soxl_monthly_75_25_v1.json'
CHAMPION = 'monthly75_independent'
EQUAL = (1 / 3,) * 3
LABELS = {'drift': '自然漂移', 'weekly': '周度等权', 'monthly': '月度等权'}


def balance(days, sleeves, initial_weights, signal_days, fee):
    units = initial_weights
    marks, events = {}, []
    prior = None
    for day in days:
        parts = [sleeve[day] for sleeve in sleeves]
        opens = [part['before_open'] for part in parts]
        values = [u * nav for u, nav in zip(units, opens, strict=True)]
        before_open = math.fsum(values)
        pre_notional = math.fsum(u * r['pre_notional'] for u, r in zip(units, parts, strict=True))
        if prior in signal_days:
            exposure = [r['pre_notional'] / nav for r, nav in zip(parts, opens, strict=True)]
            net, cost = mix.net_transfer(values, EQUAL, exposure, fee)
            if net <= 0:
                raise ValueError(f'SLEEVE_TRANSFER_NONPOSITIVE:{day}')
            units = [net * w / nav for w, nav in zip(EQUAL, opens, strict=True)]
            events.append(dict(signal_date=prior, execution_date=day, fee=cost,
                               before_weights=[v / before_open for v in values]))
        closes = [u * r['nav'] for u, r in zip(units, parts, strict=True)]
        nav = math.fsum(closes)
        low_nav = min(before_open, math.fsum(u * r['low_nav'] for u, r in zip(units, parts, strict=True)))
        if min(nav, low_nav) <= 0:
            raise ValueError(f'SLEEVE_BALANCE_NONPOSITIVE:{day}')
        marks[day] = dict(nav=nav, before_open=before_open, low_nav=low_nav,
                          pre_notional=pre_notional, weights=[v / nav for v in closes])
        prior = day
    return marks, events


def leg_variants(sample, baseline, sleeves, seed, clocks, fee):
    untouched, _ = balance(sample, sleeves, seed, set(), fee)
    assert all(math.isclose(untouched[d][k], baseline[d][k], rel_tol=1e-12, abs_tol=1e-12)
               for d in sample for k in ('nav', 'before_open', 'low_nav', 'pre_notional'))
    yield 'drift', (baseline, [], untouched[sample[-1]]['weights'])
    next_open = dict(zip(sample, sample[1:]))
    for name, dates in clocks.items():
        marks, transfers = balance(sample, sleeves, seed, dates, fee)
        assert [e['signal_date'] for e in transfers] == sorted(dates)
        assert all(next_open[e['signal_date']] == e['execution_date'] for e in transfers)
        yield name, (marks, transfers, marks[sample[-1]]['weights'])


def run():
    record = three.read(RECORD)
    verify_hashes(record['frozen_evidence'])
    source = three.read(SOURCE / 'protocol.json')['inputs']
    verify_hashes(source)
    days, bars, ends, prices, dividends, forecasts, _, strict, hashes, _ = mix.sizes.previous.inputs()
    market, distributions, signals, carry, checked, _ = mix.long.long_inputs(days, prices, dividends)
    hashes.update(checked)
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (record['from_date'], record['through_date'])
    next_open = dict(zip(sample, sample[1:]))
    clocks = {'weekly': set(next_open) & ends,
              'monthly': {d for d, following in next_open.items() if d[:7] != following[:7]}}
    monthly_targets = dict.fromkeys(clocks['monthly'], (.75, .25))
    signal_path = mix.sizes.SOURCE / 'signals.json'
    active = three.read(signal_path)['active']
    levels = {s: {d: max(1. if v['extra_active'] else .25 if v['original_active'] else 0.,
                         .75 if active[d] else 0.) for d, v in rows.items()} for s, rows in strict.items()}
    relative = three.relative_features(days, prices, ends)
    funding = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    old = three.read(SOURCE / 'results.json')['scenarios']
    frozen = three.read(SOURCE / 'accounts' / f'{CHAMPION}.json')
    hashes.update({str(p): sha(p) for p in (Path(__file__), RECORD, signal_path)})
    scenarios, accounts = {}, {}

    for neutral in (True, False):
        dv = dividends['SOXS'] if neutral else {}
        for cost, (fund, slip) in {'main': (funding, .001), 'stress': (2 * funding, .003)}.items():
            scenario = ('neutralized' if neutral else 'raw') + '_' + cost
            fee = slip + .00036
            sleeves = {s: three.sleeve_account(mix.targets.direct.replay(
                bars, ends, relative, dv, forecasts, levels[s], 1., fund, slip)) for s in three.SYMBOLS}
            combined = three.combine(sleeves)
            short = mix.short_marks(combined, bars, sample)
            long_sleeves = {s: mix.long.replay(s, signals, market, distributions, carry, fee, {})[0]
                            for s in three.SYMBOLS}
            long = mix.aggregate_long(long_sleeves, sample)
            prior = next(r for r in reversed(combined['ledger']) if r['date'] < start)
            seed = [prior['sleeve_nav'][s] / prior['nav'] for s in three.SYMBOLS]
            sleeve_marks = [mix.short_marks(sleeves[s], bars, sample) for s in three.SYMBOLS]
            shorts = dict(leg_variants(sample, short, sleeve_marks, seed, clocks, fee))
            longs = dict(leg_variants(sample, long, list(long_sleeves.values()), EQUAL, clocks, fee))
            outcomes = {}
            for short_clock, (short_leg, short_transfers, short_weights) in shorts.items():
                for long_clock, (long_leg, long_transfers, long_weights) in longs.items():
                    name = short_clock + '_' + long_clock
                    rows, allocations = mix.mix(sample, (short_leg, long_leg), (.75, .25), monthly_targets, fee)
                    full = mix.measure(rows, start, end)
                    wave = mix.measure(rows, '2026-06-23', end)
                    if name == 'drift_drift':
                        assert full == old[scenario][CHAMPION]['full'] and wave == old[scenario][CHAMPION]['wave']
                        if scenario == 'neutralized_main':
                            assert rows == frozen['ledger']
                    outcomes[name] = dict(full=full, wave=wave,
                        review_counts=dict(short=len(short_transfers), long=len(long_transfers)),
                        paid_transfers=dict(short=sum(e['fee'] > 1e-12 for e in short_transfers),
                                            long=sum(e['fee'] > 1e-12 for e in long_transfers)),
                        minimum_intraday_equity=min(r['intraday_lower_bound'] for r in rows),
                        ending_sleeve_weights=dict(short=dict(zip(three.SYMBOLS, short_weights, strict=True)),
                                                   long=dict(zip(three.SYMBOLS, long_weights, strict=True))))
                    if scenario == 'neutralized_main':
                        accounts[name] = dict(ledger=rows, outer_allocations=allocations,
                                              short_transfers=short_transfers, long_transfers=long_transfers)
            scenarios[scenario] = outcomes
            print(scenario + ' complete', flush=True)

    inputs = {**source, **record['frozen_evidence'], **hashes}
    verify_hashes(inputs)
    folder = three.ROOT / 'research' / ('weather_both_legs_balance_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=inputs, start=start, end=end, weights=EQUAL,
         outer_weights=(.75, .25), sleeves=three.SYMBOLS, sleeve_balance='next_open',
         same_open_order='outer_monthly_then_sleeve_balance', transfer_cost='gross_sleeve_notional',
         signal_dates={name: sorted(schedule) for name, schedule in clocks.items()}))
    save(folder, 'results.json', dict(scenarios=scenarios, benchmark_parities=len(scenarios)))
    for name, account in accounts.items():
        save(folder, f'accounts/{name}.json', account)
    lines = ['# SOXS/SOXL 双腿三份周度与月度等权对照', '',
        f'同窗 {start} 至 {end}。最近波段自 2026-06-22 收盘起。',
        '长短腿之间维持原月度 75/25。每腿分别比较自然漂移、完整周收盘或月末收盘触发等权，下一开盘执行。',
        '调资按比例缩放子账本及其持仓，保留每份风控状态和敞口比例。转移按各份名义变动绝对额计费。同期开盘先做组合调资，再做腿内调资。', '',
        '|成本情景|空腿内部|长腿内部|年化|最大回撤|Calmar|近期收益|近期回撤|空/长等权检查|',
        '|---|---|---|---:|---:|---:|---:|---:|---:|']
    for scenario, variants in scenarios.items():
        for name, result in variants.items():
            f, w = result['full'], result['wave']
            short_clock, long_clock = name.split('_')
            count = result['review_counts']
            lines.append(f'|{scenario}|{LABELS[short_clock]}|{LABELS[long_clock]}|{f["cagr"]:.2%}|'
                         f'{f["drawdown"]:.2%}|{f["calmar"]:.3f}|{w["return_in_window"]:.2%}|'
                         f'{w["drawdown"]:.2%}|{count["short"]}/{count["long"]}|')
    lines += ['', '四个情景均复现冠军指标，主情景复现冠军逐日净值。成本口径沿用 ETF 历史和资金费代理。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
