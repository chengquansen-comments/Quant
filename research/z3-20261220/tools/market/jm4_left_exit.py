"""Replay JM4 exits signalled while price is still rising near its highs."""
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean, median, pstdev
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_bollinger as bollinger
from . import eth_sol_bollinger_reversal as reversal
from . import eth_sol_cycle_roll as prior
from . import eth_sol_hourly_guard as hourly
from . import jm2
from . import jm2_drawdown as drawdown
from . import jm3_floor_anchors as anchors
from . import jm3_quantile_floor_sizing as sizing
from . import jm4
from . import jm4_top_exit as top_exit


ROOT = prior.ROOT.parent / 'jm4_left_exit'
SOURCE = top_exit.ROOT / '20261127T034948_437664Z'
ETH, SOL = prior.SYMBOLS
BTC = 'BTCUSDT'
BASES = {'jm4': 'JM4', 'floor_next_cash': '保底上轨次日确认清触发腿',
         'floor_cash_sol2_one': '保底清仓＋SOL 当日反转限一倍'}
HOLD, HIGH_DAYS, Z_DAYS, REL_DAYS = 5, 60, 40, 10
NEAR, STRICT_Z, STRICT_RSI, PRIOR_RSI = .98, .3, 3, 65
SCORE_GATE, EPS = .1, 1e-10


class Thresholds(NamedTuple):
    z: float
    rsi: int
    divergence: int
    relative: float
    volume: float
    gain: float
    continuation: float


THRESHOLDS = {
    ETH: Thresholds(2.4, 72, 5, .03, 1.5, .010, .03),
    SOL: Thresholds(2.6, 77, 7, .05, 1.7, .015, .05),
    BTC: Thresholds(2.4, 73, 5, 0., math.inf, 0., .03),
}
SIGNALS = {'heat': '过热', 'hot': '过热严档', 'rsi': 'RSI 背离', 'relative': '对 BTC 相对背离',
           'volume': '放量滞涨', 'breadth': 'BTC 近高且两币相对走弱'}


class Case(NamedTuple):
    signal: str
    legs: tuple[str, ...]
    minimum: float
    cap: float
    btc: bool = False


def specifications():
    cases = {}
    for signal in ('heat', 'hot', 'rsi', 'relative', 'volume'):
        for scope, legs, minimum, cap in (
                ('eth_one', (ETH,), 1.4, 1.), ('sol_one', (SOL,), 1.4, 1.),
                ('both_one', prior.SYMBOLS, 1.4, 1.), ('attack_half', prior.SYMBOLS, 2., .5),
                ('attack_cash', prior.SYMBOLS, 2., 0.)):
            cases[f'{signal}_{scope}'] = Case(signal, legs, minimum, cap)
    for signal in ('heat', 'rsi', 'breadth'):
        cases[f'btc_{signal}_one'] = Case(signal, prior.SYMBOLS, 1.4, 1., True)
        cases[f'btc_{signal}_attack_half'] = Case(signal, prior.SYMBOLS, 2., .5, True)
    return cases


def features(daily, closes, symbol):
    rule = THRESHOLDS[symbol]
    btc = closes[BTC]
    own = reversal.features(daily)
    logs = [math.log(row[1]) for row in daily]
    out = {}
    for i in range(HIGH_DAYS, len(daily)):
        day, close, _, _, volume = daily[i]
        yesterday = daily[i - 1][1]
        change = close / yesterday - 1
        near = (change > 0 and logs[i] >= math.log(NEAR) + max(logs[i-HIGH_DAYS:i])
                and close > fmean(row[1] for row in daily[i-19:i+1]))
        sample = logs[i-Z_DAYS:i]
        mean = fmean(sample)
        sd = pstdev(sample, mean)
        z = (logs[i] - mean) / sd if sd else 0.
        rsi = own[day].rsi
        peak = max(daily[i-30:i-4], key=lambda row: row[1])
        peak_rsi = own[peak[0]].rsi
        before = daily[i-REL_DAYS][0]
        relative = symbol != BTC and close > closes[symbol][before] and before in btc and day in btc and (
            close / closes[symbol][before] / (btc[day] / btc[before]) <= 1 - rule.relative)
        breadth = symbol == BTC and all(
            day in closes[s] and before in closes[s] and
            closes[s][day] / closes[s][before] / (close / closes[BTC][before]) <= 1 - THRESHOLDS[s].relative
            for s in prior.SYMBOLS)
        volume_spike = volume > rule.volume * fmean(row[4] for row in daily[i-20:i])
        out[day] = (close, {
            'heat': near and z >= rule.z and rsi >= rule.rsi,
            'hot': near and z >= rule.z + STRICT_Z and rsi >= rule.rsi + STRICT_RSI,
            'rsi': near and close > peak[1] and peak_rsi >= PRIOR_RSI and peak_rsi - rsi >= rule.divergence,
            'relative': near and relative,
            'volume': near and volume_spike and change <= rule.gain,
            'breadth': near and breadth,
        })
    return out


def pulses(readings, allowed, signal, continuation):
    limited, events = set(), []
    remaining, level, previous = 0, 0., False
    for day, (close, conditions) in readings.items():
        if day not in allowed:
            remaining, previous = 0, False
            continue
        fires = conditions[signal]
        if remaining and close > level:
            remaining = 0
        elif not remaining and fires and not previous:
            remaining, level = HOLD, close * (1 + continuation)
            events.append(day)
        if remaining:
            limited.add(day)
            remaining -= 1
        previous = fires
    return limited, events


def build_targets(base, normal, readings, case):
    allowed = {s: top_exit.normal_signal_days(base, normal, s, case.minimum) for s in case.legs}
    security = {s: set() for s in case.legs}
    events = {}
    if case.btc:
        active, events[BTC] = pulses(readings[BTC], set.union(*allowed.values()), case.signal,
                                    THRESHOLDS[BTC].continuation)
        for s in case.legs:
            security[s] = active & allowed[s]
    else:
        for s in case.legs:
            security[s], events[s] = pulses(readings[s], allowed[s], case.signal, THRESHOLDS[s].continuation)
    cap = case.cap * prior.WEIGHT
    guards = {s: dict.fromkeys(security.get(s, ()), cap) for s in prior.SYMBOLS}
    return top_exit.apply_caps(base, guards), events


def forward(prices, dates):
    days = list(prices)
    indexes = {d: i for i, d in enumerate(days)}
    paths = []
    for d in dates:
        i = indexes[d]
        if i + HOLD < len(days):
            paths.append([prices[day] / prices[d] - 1 for day in days[i+1:i+1+HOLD]])
    return dict(samples=len(paths), median_end=median(p[-1] for p in paths) if paths else None,
                median_min=median(min(p) for p in paths) if paths else None)


def title(case):
    scope = 'BTC 联动' if case.btc else '、'.join(s.removesuffix('USDT') for s in case.legs)
    return f'{scope} {SIGNALS[case.signal]}，{case.minimum:g} 倍档限 {case.cap:g} 倍'


def render(protocol, final):
    names = {**BASES, **{n: title(c) for n, c in specifications().items()}}
    lines = ['# JM4 左侧逃顶历史回测', '',
             '触发日仍收涨且接近前高。分币使用独立阈值，原日线、小时保护和成本沿用冻结版本。',
             '候选以保底档清仓为基础。2024 年起独立起算，所有窗口已见。', '',
             '| 方案 | 全期 Calmar 主／压力 | 全期回撤 主／压力 | 全期夏普 主／压力 | 2024 年起 Calmar 主／压力 | 原峰谷区间回撤 主／压力 | 左侧改变目标日 |',
             '|---|---:|---:|---:|---:|---:|---:|']
    data = final['evaluation']
    def values(window, name, section, key, fmt):
        metrics = (data[window][c][name].get(section, {}) for c in ('main', 'stress'))
        return '／'.join(format(row[key], fmt) if key in row else '—' for row in metrics)
    for n, label in names.items():
        columns = [label, values('full', n, 'metrics', 'calmar', '.3f'),
                   values('full', n, 'metrics', 'drawdown', '.2%'),
                   values('full', n, 'metrics', 'sharpe', '.3f'),
                   values('since2024', n, 'metrics', 'calmar', '.3f'),
                   values('full', n, 'fixed_interval', 'drawdown', '.2%'),
                   str(data['full']['main'][n]['changed_days'])]
        lines.append('| ' + ' | '.join(columns) + ' |')
    lines += ['', '## 左侧信号触发后的五个日收盘', '',
              '| 方案 | 信号标的 | 完整样本 | 末日收益中位数 | 五日最低收盘收益中位数 |',
              '|---|---|---:|---:|---:|']
    for n, items in final['forward'].items():
        for s, row in items.items():
            end = '—' if row['median_end'] is None else f'{row["median_end"]:.2%}'
            low = '—' if row['median_min'] is None else f'{row["median_min"]:.2%}'
            lines.append(f'| {names[n]} | {s} | {row["samples"]} | {end} | {low} |')
    left, right = protocol['fixed_interval']
    lines.extend(['', f'原峰谷区间为 {left} 至 {right}。五日走势用来解释信号，实际持仓收益含成本和复利。'])
    return '\n'.join(lines) + '\n'


def run(folder):
    registration = jm4.verify_replay()
    if canonical(registration) != jm4.REGISTRATION.read_bytes():
        raise ValueError('JM4 registration differs from source')
    archived = json.loads((SOURCE / 'results.json').read_bytes())['evidence_sha256']
    for name in ('protocol.json', 'targets.json'):
        if prior.sha(SOURCE / name) != archived[name]:
            raise ValueError(f'Archived input differs: {name}')
    previous = json.loads((SOURCE / 'protocol.json').read_bytes())
    archived_impl = previous['code_sha256']
    if any(prior.sha(Path(__file__).with_name(name)) != digest for name, digest in archived_impl.items()):
        raise ValueError('Archived implementation has changed')
    old_targets = json.loads((SOURCE / 'targets.json').read_bytes())
    plans = {name: old_targets[name] for name in BASES}
    base = plans['floor_next_cash']
    if prior.sha(prior.btc.SPOT) != previous['btc_spot_sha256']:
        raise ValueError('Frozen BTC tape changed')
    btc_raw = json.loads(prior.btc.SPOT.read_bytes())
    btc = list(anchors.tape(btc_raw))
    cycle = anchors.cycle_with_line(btc, anchors.levels(btc)[sizing.QUANTILE])
    normal = {d for d in base if cycle[d]['target'] == 'normal' and cycle[d]['reason'] != 'floor'}
    four, funding = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != previous['hourly_input_sha256'] or funding != previous['funding_input_sha256']:
        raise ValueError('Frozen market evidence has changed')
    daily = {s: list(bollinger.daily_bars(s, rows)) for s, rows in four.items()}
    daily[BTC] = [(r[0].isoformat(), r[2], float(raw[2]), r[3], r[4])
                  for r, raw in zip(btc, btc_raw['klines'], strict=True)]
    closes = {s: {row[0]: row[1] for row in rows} for s, rows in daily.items()}
    readings = {s: features(rows, closes, s) for s, rows in daily.items()}
    recent_date = previous['windows']['since2024'][0][:10]
    past = {s: [row for row in rows if row[0] < recent_date] for s, rows in daily.items()}
    past_prices = {s: {row[0]: row[1] for row in rows} for s, rows in past.items()}
    for s, rows in past.items():
        if features(rows, past_prices, s) != {d: item for d, item in readings[s].items() if d < recent_date}:
            raise ValueError(f'Signal changes on a truncated input: {s}')
    cases = specifications()
    events = {}
    for name, case in cases.items():
        plans[name], events[name] = build_targets(base, normal, readings, case)
        if any(v > base[d][s] or (d not in normal and v != base[d][s])
               for d, row in plans[name].items() for s, v in row.items()):
            raise ValueError(f'Left-side exit changes an out-of-scope target: {name}')

    protocol = {key: previous[key] for key in ('windows', 'seed_usdt', 'fee', 'slippage', 'maintenance', 'drift',
                'btc_spot_sha256', 'hourly_input_sha256', 'funding_input_sha256', 'fixed_interval')}
    protocol.update(baselines=BASES, case_parameters={n: c._asdict() for n, c in cases.items()},
                    source=SOURCE.name, source_hashes={n: prior.sha(SOURCE / n)
                                                     for n in ('results.json', 'protocol.json', 'targets.json')},
                    code_sha256={**archived_impl, Path(__file__).name: prior.sha(__file__)},
                    thresholds={s: {k: v for k, v in rule._asdict().items() if math.isfinite(v)}
                                for s, rule in THRESHOLDS.items()},
                    signal_parameters=dict(near=NEAR, high_days=HIGH_DAYS, z_days=Z_DAYS, relative_days=REL_DAYS,
                                           hold=HOLD, strict_z=STRICT_Z, strict_rsi=STRICT_RSI, prior_rsi=PRIOR_RSI,
                                           trend_days=20, divergence_window=[30, 5], volume_days=20),
                    evaluation_parameters=dict(calmar_gate=SCORE_GATE, training_end=recent_date,
                                               full_and_recent_are_seen=True),
                    market_visibility='completed 20:00 UTC daily bars and frozen hourly replay',
                    joint_hourly_drop=jm2.PARAMETERS['joint_minimum_hourly_drop'])
    folder.mkdir(parents=True, exist_ok=False)
    evidence = {}
    for filename, payload in (('protocol.json', protocol), ('targets.json', plans), ('exit_events.json', events)):
        atomic_write(folder / filename, canonical(payload))
        evidence[filename] = prior.sha(folder / filename)
    stats, training = {}, {c: {} for c in protocol['slippage']}
    daily_anchors = hourly.daily_anchors(four)
    for window, (left, right) in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, (left, right))
        rows = {s: [r for r in bars if start <= r[0] < end] for s, bars in market.items()}
        stats[window] = {}
        for cost, slip in protocol['slippage'].items():
            summary = stats[window][cost] = {}
            for name, plan in plans.items():
                account, _ = hourly.book.replay(rows, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                                                maintenance=protocol['maintenance'], drift=protocol['drift'],
                                                drop=protocol['joint_hourly_drop'], **daily_anchors)
                encoded = canonical(account)
                ledger = account['ledger']
                filename = f'{window}_{cost}_{name}.json'
                digest = hashlib.sha256(encoded).hexdigest()
                if name in BASES and digest != archived[filename]:
                    raise ValueError(f'Baseline failed to reproduce: {filename}')
                result = summary[name] = hourly.four_hour.risk_metrics(account, start, end)
                result['changed_days'] = sum(left[:10] <= d < right[:10] and row != base[d]
                                             for d, row in plan.items()) if name in cases else 0
                if window == 'full':
                    if ledger[-1]['date'] >= recent_date:
                        first = prior.btc.date_at(start + prior.book.DAY)
                        training[cost][name] = prior.measure(ledger, first, recent_date)
                    if ledger[-1]['date'] >= protocol['fixed_interval'][1]:
                        result['fixed_interval'] = drawdown.fixed_interval(ledger, *protocol['fixed_interval'])
                atomic_write(folder / filename, encoded)
                evidence[filename] = digest
    early = {name: min(training[c][name]['calmar'] - training[c]['floor_next_cash']['calmar'] for c in training)
             for name in cases if all(name in training[c] and training[c][name]['drawdown'] <
                                      training[c]['floor_next_cash']['drawdown'] - EPS for c in training)}
    span = protocol['windows']['full'][0][:10], protocol['windows']['full'][1][:10]
    outcomes = {name: {s: forward({d: price for d, price in closes[s].items() if d <= span[1]},
                                  [d for d in dates if span[0] <= d < span[1]])
                       for s, dates in sides.items()} for name, sides in events.items()}
    final = dict(evaluation=stats, training=training, training_rank=sorted(early, key=lambda n: (-early[n], n)),
                 forward=outcomes, evidence_sha256=evidence)
    atomic_write(folder / 'results.json', canonical(final))
    atomic_write(folder / 'report.md', render(protocol, final).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
