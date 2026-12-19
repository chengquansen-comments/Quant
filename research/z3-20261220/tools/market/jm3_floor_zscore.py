"""Vary exposure with completed-day Z-scores within the existing quantile floor."""
import datetime as dt
import itertools
import json
import math
from pathlib import Path
from statistics import fmean, pstdev
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_bollinger as bollinger
from . import eth_sol_cycle_roll as prior
from . import eth_sol_hourly_guard as hourly
from . import jm2
from . import jm3
from . import jm3_floor_anchors as anchors
from . import jm3_quantile_floor_sizing as sizing


SOURCE = sizing.ROOT / '20261127T015932_399345Z'
ROOT = prior.ROOT.parent / 'jm3_floor_zscore'
LOOKBACKS = (20, 40)
SLOPES = (.15, .30)
MIN_GEAR, MAX_GEAR, GEAR_STEP = .5, 1.5, .25
REFERENCES = {'jm3': 'JM3 原版', 'q25': '分位线下固定一倍', 'tilt65': '分位线下一倍，强弱 65／35'}
INPUTS = {'btc': 'BTC 共同', 'leg': '各币价格', 'relative': '各币对 BTC'}


class Rule(NamedTuple):
    source: str
    days: int
    direction: int
    slope: float
    wait_rising: bool = False


def grid():
    rules = [Rule(src, days, direction, slope)
             for src, days, direction, slope in itertools.product(INPUTS, LOOKBACKS, (-1, 1), SLOPES)]
    rules.extend(Rule(src, 20, -1, slope, True) for src, slope in itertools.product(('leg', 'relative'), SLOPES))
    return {f'{r.source}_{r.days}_{"low" if r.direction < 0 else "trend"}_{r.slope:g}'
            + ('_rising' if r.wait_rising else ''): r for r in rules}


def zscores(price, days):
    values, result = [], {}
    for day, close in price.items():
        values.append(math.log(close))
        if len(values) < days:
            continue
        window = values[-days:]
        average = fmean(window)
        deviation = pstdev(window, average)
        result[day] = (values[-1] - average) / deviation if deviation else 0.
    return result


def zprofiles(btc, alternatives):
    relative = {s: {day: close / btc[day] for day, close in closes.items()}
                for s, closes in alternatives.items()}
    out = {}
    for days in LOOKBACKS:
        common = zscores(btc, days)
        out[days] = {'btc': dict.fromkeys(prior.SYMBOLS, common),
                     'leg': {s: zscores(prices, days) for s, prices in alternatives.items()},
                     'relative': {s: zscores(prices, days) for s, prices in relative.items()}}
    return out


def gear(z, previous, rule):
    target = min(MAX_GEAR, max(MIN_GEAR, 1. + rule.direction * rule.slope * z))
    if rule.wait_rising and target > 1. and (previous is None or z <= previous):
        target = 1.
    return GEAR_STEP * math.floor(target / GEAR_STEP + .5)


def target_plan(base, floor_days, z, rule):
    previous = dict.fromkeys(prior.SYMBOLS)
    plan = {}
    for day, weights in base.items():
        current = {s: z[s].get(day) for s in prior.SYMBOLS}
        if day in floor_days:
            if any(value is None for value in current.values()):
                raise ValueError(f'Z-score unavailable on floor day {day}')
            weights = {s: prior.WEIGHT * gear(current[s], previous[s], rule) for s in prior.SYMBOLS}
        plan[day] = weights
        previous = current
    return plan


def exposure_counts(plan, days, left, right):
    lifts = [sum(plan[d].values()) for d in days if left <= d < right]
    return dict(min_floor_gross=min(lifts), max_floor_gross=max(lifts),
                below_one_days=sum(x < 1 for x in lifts), above_one_days=sum(x > 1 for x in lifts))


def label(rule):
    kind = '低位加仓' if rule.direction < 0 else '走强加仓'
    confirmation = '，回升才加仓' if rule.wait_rising else ''
    return f'{INPUTS[rule.source]} {rule.days} 日，{kind}，斜率 {rule.slope:g}{confirmation}'


def report(params, values, names):
    lines = ['# 730 日 25% 分位保底档的 Z-score 仓位控制', '',
             '标准分数取过去 20 或 40 个已完成日收盘的自然对数，并按总体标准差标准化。'
             '在保底日把一倍加或减斜率乘标准分数，按 0.25 倍归位并限制在 0.5 至 1.5 倍。'
             'BTC 共用同一倍数，两个独立方案分别计算两条腿。', '',
             '训练按 2024 年以前两成本相对固定一倍的最小 Calmar 增量排序。'
             '2024 年起独立起算，属于已见历史。', '',
             '| 方式 | 训练最小 Calmar 增量 | 全期 Calmar 主／压力 | 2024 年起 Calmar 主／压力 |',
             '|---|---:|---:|---:|']
    training, results = values['training_min_gains'], values['evaluation']
    order = [*REFERENCES, *values['training_order'],
             *(name for name in names if name not in REFERENCES and name not in values['training_order'])]
    for name in order:
        calmar = ['／'.join(f'{row["calmar"]:.3f}' if row else '触线' for row in
                     (results[w][c][name].get('metrics') for c in ('main', 'stress')))
                  for w in results]
        gain = '—' if name not in training else f'{training[name]:+.3f}'
        lines.append('| ' + ' | '.join([names[name], gain, *calmar]) + ' |')
    for w, by_cost in results.items():
        left, right = params['windows'][w]
        lines.extend(['', f'## {left} 至 {right} UTC', '',
                      '| 方式 | 每边滑点 | 年化 | 最大回撤 | 夏普率 | 保底日均倍数 | 倍数范围 | 增仓日／减仓日 |',
                      '|---|---:|---:|---:|---:|---:|---:|---:|'])
        for c, cases in by_cost.items():
            for name in order:
                row = cases[name]
                risk = row.get('metrics')
                values = [f'{risk["cagr"]:.2%}', f'{risk["drawdown"]:.2%}', f'{risk["sharpe"]:.3f}'] if risk else [
                    f'触线中止（{prior.utc_time(row["margin_event"]["timestamp"])}）', '—', '—']
                row_detail = [names[name], f'{params["slippage"][c]:.2%}', *values,
                              f'{row["average_floor_gross"]:.3f}',
                              f'{row["min_floor_gross"]:.3f}–{row["max_floor_gross"]:.3f}',
                              f'{row["above_one_days"]}／{row["below_one_days"]}']
                lines.append('| ' + ' | '.join(row_detail) + ' |')
    return '\n'.join(lines) + '\n'


def run(folder):
    frozen = jm3.verify_replay()
    if canonical(frozen) != jm3.REGISTRATION.read_bytes():
        raise ValueError('JM3 registration differs from source')
    source = json.loads((SOURCE / 'protocol.json').read_bytes())
    saved = json.loads((SOURCE / 'targets.json').read_bytes())
    states = json.loads((sizing.SOURCE / 'btc_states.json').read_bytes())[sizing.QUANTILE]
    code = source['code_sha256']
    if any(prior.sha(Path(__file__).with_name(name)) != digest for name, digest in code.items()):
        raise ValueError('Frozen research implementation has changed')
    spot_path = prior.btc.SPOT
    if prior.sha(spot_path) != source['btc_spot_sha256']:
        raise ValueError('BTC tape differs from frozen research')
    daily = list(anchors.tape(json.loads(spot_path.read_bytes())))
    btc = {date.isoformat(): close for date, _, close, *_ in daily}
    four, funding = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != source['hourly_input_sha256'] or funding != source['funding_input_sha256']:
        raise ValueError('Hourly and funding inputs differ from source')
    alternatives = {s: {d: close for d, close, *_ in bollinger.daily_bars(s, rows)} for s, rows in four.items()}
    scores = zprofiles(btc, alternatives)
    cutoff = source['windows']['since2024'][0][:10]
    prefix = zprofiles({d: c for d, c in btc.items() if d < cutoff},
                       {s: {d: c for d, c in prices.items() if d < cutoff} for s, prices in alternatives.items()})
    for days, inputs in prefix.items():
        for src, series in inputs.items():
            for s, data in series.items():
                if data != {d: val for d, val in scores[days][src][s].items() if d < cutoff}:
                    raise ValueError(f'Z-score changed when appending data: {src}/{days}/{s}')
    base = saved['q25']
    floor_days = {d for d in base if states[d]['reason'] == 'floor'}
    rules = grid()
    names = {**REFERENCES, **{name: label(r) for name, r in rules.items()}}
    plans = {name: saved[name] for name in REFERENCES}
    plans.update({name: target_plan(base, floor_days, scores[r.days][r.source], r) for name, r in rules.items()})
    protocol = {k: source[k] for k in ('windows', 'seed_usdt', 'fee', 'slippage', 'maintenance', 'drift',
                                        'btc_spot_sha256', 'funding_input_sha256', 'hourly_input_sha256')}
    protocol.update(source_run=SOURCE.name, jm3_registration_sha256=prior.sha(jm3.REGISTRATION),
                    source_evidence={name: prior.sha(SOURCE / name) for name in (
                        'protocol.json', 'targets.json', 'results.json')},
                    code_sha256={**code, Path(__file__).name: prior.sha(__file__)},
                    rules={name: val._asdict() for name, val in rules.items()}, names=names,
                    gear_limits=[MIN_GEAR, MAX_GEAR], gear_step=GEAR_STEP, training_end=cutoff,
                    floor_day_count=len(floor_days))
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    atomic_write(folder / 'target_weights.json', canonical(plans))
    daily_anchors = hourly.daily_anchors(four)
    results, training = {}, {cost: {} for cost in protocol['slippage']}
    for w, (left, right) in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, (left, right))
        rows = {s: [r for r in bars if start <= r[0] < end] for s, bars in market.items()}
        results[w] = {}
        for cost, slip in protocol['slippage'].items():
            cases = results[w][cost] = {}
            for name, plan in plans.items():
                account, _ = hourly.book.replay(
                    rows, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                    maintenance=protocol['maintenance'], drift=protocol['drift'],
                    drop=jm2.PARAMETERS['joint_minimum_hourly_drop'], **daily_anchors)
                book = canonical(account)
                filename = f'{w}_{cost}_{name}.json'
                if name in REFERENCES and book != (SOURCE / filename).read_bytes():
                    raise ValueError(f'Baseline does not reproduce in {filename}')
                ledger = account['ledger']
                summary = hourly.four_hour.risk_metrics(account, start, end)
                summary.update(sizing.floor_stats(ledger, plan, floor_days, left[:10], right[:10]))
                summary.update(exposure_counts(plan, floor_days, left[:10], right[:10]))
                cases[name] = summary
                if w == 'full':
                    first_close = prior.btc.date_at(start + prior.book.DAY)
                    training[cost][name] = prior.measure(ledger, first_close, cutoff) if ledger[-1]['date'] >= cutoff else None
                atomic_write(folder / filename, book)
    gains = {name: min(training[c][name]['calmar'] - training[c]['q25']['calmar'] for c in training)
             for name in rules if all(training[c][name] is not None for c in training)}
    result = dict(evaluation=results, training=training, training_min_gains=gains,
                  training_order=sorted(gains, key=lambda n: (-gains[n], n)))
    atomic_write(folder / 'results.json', canonical(result))
    atomic_write(folder / 'report.md', report(protocol, result, names).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
