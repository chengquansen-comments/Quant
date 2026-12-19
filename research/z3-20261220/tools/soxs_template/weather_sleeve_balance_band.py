"""Test an opening weight band for the weekly short and monthly long sleeves."""
import datetime as dt
from itertools import product
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from .weather_short_sleeve_balance import EQUAL, balance, mix, three
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha

SOURCE = three.ROOT / 'research/weather_both_legs_balance_20261106T150049_654657Z'
REFERENCE = 'weekly_monthly'
BAND = .05


def threshold_dates(days, sleeves, seed, scheduled, fee):
    units = seed
    triggered = set()
    for prior, day in zip(days, days[1:]):
        if prior not in scheduled:
            continue
        parts = [sleeve[day] for sleeve in sleeves]
        opens = [part['before_open'] for part in parts]
        values = [unit * nav for unit, nav in zip(units, opens, strict=True)]
        total = math.fsum(values)
        deviation = max(abs(value / total - target) for value, target in zip(values, EQUAL, strict=True))
        if deviation + 1e-12 < BAND:
            continue
        exposure = [part['pre_notional'] / nav for part, nav in zip(parts, opens, strict=True)]
        net, _ = mix.net_transfer(values, EQUAL, exposure, fee)
        units = [net * target / nav for target, nav in zip(EQUAL, opens, strict=True)]
        triggered.add(prior)
    return triggered


def run():
    source_protocol = three.read(SOURCE / 'protocol.json')
    inputs = source_protocol['inputs']
    verify_hashes(inputs)
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = mix.sizes.previous.inputs()
    market, distributions, signals, carry, long_checks, _ = mix.long.long_inputs(days, prices, dividends)
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (source_protocol['start'], source_protocol['end'])
    weekly, monthly = (set(source_protocol['signal_dates'][k]) for k in ('weekly', 'monthly'))
    next_open = dict(zip(sample, sample[1:]))
    assert weekly == set(next_open) & ends
    assert monthly == {d for d, following in next_open.items() if d[:7] != following[:7]}
    monthly_targets = dict.fromkeys(monthly, (.75, .25))
    signal_path = mix.sizes.SOURCE / 'signals.json'
    active = three.read(signal_path)['active']
    levels = {s: {d: max(1. if v['extra_active'] else .25 if v['original_active'] else 0.,
                         .75 if active[d] else 0.) for d, v in rows.items()} for s, rows in strict.items()}
    relative = three.relative_features(days, prices, ends)
    funding = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    reference_path = SOURCE / 'accounts' / f'{REFERENCE}.json'
    previous = three.read(SOURCE / 'results.json')['scenarios']
    previous_account = three.read(reference_path)
    results, accounts = {}, {}

    for scenario, old in previous.items():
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
        legs = {}
        for side, marks, seed, schedule in (('short', short_marks, short_seed, weekly),
                                            ('long', long_marks, EQUAL, monthly)):
            selected = threshold_dates(sample, marks, seed, schedule, fee)
            legs[side] = [balance(sample, marks, seed, dates, fee) for dates in (schedule, selected)]
            actual = legs[side][1][1]
            assert [e['signal_date'] for e in actual] == sorted(selected)
            assert all(next_open[e['signal_date']] == e['execution_date'] and
                       max(abs(w - target) for w, target in zip(e['before_weights'], EQUAL, strict=True))
                       + 1e-12 >= BAND for e in actual)
        outcomes = {}
        for short_band, long_band in product((0, 1), repeat=2):
            name = f'{short_band * 5}_{long_band * 5}'
            short_leg, short_events = legs['short'][short_band]
            long_leg, long_events = legs['long'][long_band]
            rows, outer = mix.mix(sample, (short_leg, long_leg), (.75, .25), monthly_targets, fee)
            full = mix.measure(rows, start, end)
            wave = mix.measure(rows, '2026-06-23', end)
            account = dict(ledger=rows, outer_allocations=outer,
                           short_transfers=short_events, long_transfers=long_events)
            if name == '0_0':
                assert full == old[REFERENCE]['full'] and wave == old[REFERENCE]['wave']
                if scenario == 'neutralized_main':
                    assert canonical(account) == canonical(previous_account)
            outcomes[name] = dict(full=full, wave=wave,
                checks=dict(short=len(short_events), long=len(long_events)),
                paid=dict(short=sum(e['fee'] > 1e-12 for e in short_events),
                          long=sum(e['fee'] > 1e-12 for e in long_events)),
                minimum_intraday_equity=min(row['intraday_lower_bound'] for row in rows))
            if scenario == 'neutralized_main':
                accounts[name] = account
        results[scenario] = outcomes
        print(scenario + ' complete', flush=True)

    evidence = (Path(__file__), SOURCE / 'protocol.json', SOURCE / 'results.json', reference_path, signal_path)
    checks = {**inputs, **checked, **long_checks, **{str(p): sha(p) for p in evidence}}
    verify_hashes(checks)
    folder = three.ROOT / 'research' / ('weather_sleeve_band_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=checks, start=start, end=end, band=BAND,
        reference=REFERENCE, evaluate_at='scheduled_next_open', short='weekly', long='monthly',
        outer_weights=(.75, .25), whole_leg_reset=True))
    save(folder, 'results.json', dict(scenarios=results, benchmark_parities=len(results)))
    for name, account in accounts.items():
        save(folder, f'accounts/{name}.json', account)
    lines = ['# 三份等权再平衡的 5 个百分点门槛', '',
        f'回测 {start} 至 {end}。最近波段从 2026-06-22 收盘起。',
        '空腿每周检查，长腿每月检查。按下一开盘估值，任一份与三分之一相差至少 5 个百分点时整腿调回等权。',
        '长短腿之间维持原月度 75/25，继续按各份名义变动绝对额计摩擦。', '',
        '|成本情景|空腿门槛|长腿门槛|年化|最大回撤|Calmar|近期收益|近期回撤|空/长计费次数|',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, variants in results.items():
        for name, result in variants.items():
            short, long = name.split('_')
            f, w, count = result['full'], result['wave'], result['paid']
            lines.append(f'|{scenario}|{short}个百分点|{long}个百分点|{f["cagr"]:.2%}|'
                         f'{f["drawdown"]:.2%}|{f["calmar"]:.3f}|{w["return_in_window"]:.2%}|'
                         f'{w["drawdown"]:.2%}|{count["short"]}/{count["long"]}|')
    lines += ['', '四情景均复现零门槛对照，主情景复现逐日账本。采用 ETF 历史行情与资金费代理。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
