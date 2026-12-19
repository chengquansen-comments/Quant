"""Research earlier and deeper high-zone exits on fixed JM4 targets."""
import datetime as dt
import hashlib
import json
from pathlib import Path
from statistics import fmean
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_bollinger as bollinger
from . import eth_sol_bollinger_reversal as reversal
from . import eth_sol_bollinger_reversal_tune as timing
from . import eth_sol_cycle_roll as prior
from . import eth_sol_hourly_guard as hourly
from . import jm2
from . import jm2_drawdown as drawdown
from . import jm3_floor_anchors as anchors
from . import jm3_quantile_floor_sizing as sizing
from . import jm4
from . import jm4_floor_reversal as floor_reversal


ROOT = prior.ROOT.parent / 'jm4_top_exit'
FLOOR_SOURCE = floor_reversal.ROOT / '20261127T033403_435845Z'
HIGH_LOOKBACK, ARM_DAYS, TREND_DAYS, VOLUME_DAYS = 60, 10, 10, 20
NEAR_HIGH, VOLUME_RATIO = .98, 1.3
ADX, RSI = 30, 55
ETH, SOL = prior.SYMBOLS


class Case(NamedTuple):
    title: str
    signal: str
    cap: float
    drop: float = 0.
    floor: bool = False
    normal_legs: tuple[str, ...] = ()
    normal_minimum: float = 2.
    normal_maximum_days: int | None = None


CASES = {
    'jm4': Case('JM4 原版', 'none', 0.),
    'floor_next_half': Case('保底上轨次日确认，半倍', 'next', .5, floor=True),
    'floor_next_cash': Case('保底上轨次日确认，清该腿', 'next', 0., floor=True),
    'floor_same_half': Case('保底当天冲高回落，半倍', 'same', .5, floor=True),
    'floor_same_cash': Case('保底当天冲高回落，清该腿', 'same', 0., floor=True),
    'all_same_half': Case('有仓时当天冲高回落，半倍', 'same', .5),
    'all_same_cash': Case('有仓时当天冲高回落，清该腿', 'same', 0.),
    'leg_break3_one': Case('各币自高点跌 3% 并破十日线，限一倍', 'leg', 1., .03),
    'leg_break3_half': Case('各币自高点跌 3% 并破十日线，限半倍', 'leg', .5, .03),
    'leg_break5_one': Case('各币自高点跌 5% 并破十日线，限一倍', 'leg', 1., .05),
    'leg_break5_half': Case('各币自高点跌 5% 并破十日线，限半倍', 'leg', .5, .05),
    'leg_break5_cash': Case('各币自高点跌 5% 并破十日线，清该腿', 'leg', 0., .05),
    'btc_break3_one': Case('BTC 自高点跌 3% 并破十日线，限一倍', 'btc', 1., .03),
    'btc_break5_one': Case('BTC 自高点跌 5% 并破十日线，限一倍', 'btc', 1., .05),
    'btc_break5_half': Case('BTC 自高点跌 5% 并破十日线，限半倍', 'btc', .5, .05),
    'btc_break5_cash': Case('BTC 自高点跌 5% 并破十日线，清两腿', 'btc', 0., .05),
    'volume_half': Case('各币高位放量破前低，限半倍', 'volume', .5),
    'volume_cash': Case('各币高位放量破前低，清该腿', 'volume', 0.),
    'combined': Case('BTC 破位限一倍＋本币破位限半倍', 'combined', .5, .05),
    'floor_cash_eth2_one': Case('保底清仓＋ETH 二倍以上冲高回落限一倍', 'floor_plus_same', 1., normal_legs=(ETH,)),
    'floor_cash_eth2_cash': Case('保底清仓＋ETH 二倍以上冲高回落清仓', 'floor_plus_same', 0., normal_legs=(ETH,)),
    'floor_cash_sol2_one': Case('保底清仓＋SOL 二倍以上冲高回落限一倍', 'floor_plus_same', 1., normal_legs=(SOL,)),
    'floor_cash_sol2_cash': Case('保底清仓＋SOL 二倍以上冲高回落清仓', 'floor_plus_same', 0., normal_legs=(SOL,)),
    'floor_cash_both2_one': Case('保底清仓＋各币二倍以上冲高回落限一倍', 'floor_plus_same', 1., normal_legs=prior.SYMBOLS),
    'floor_cash_both2_cash': Case('保底清仓＋各币二倍以上冲高回落清仓', 'floor_plus_same', 0., normal_legs=prior.SYMBOLS),
    'floor_cash_eth14_half': Case('保底清仓＋ETH 常规档冲高回落限半倍', 'floor_plus_same', .5,
                                  normal_legs=(ETH,), normal_minimum=1.4),
    'floor_cash_sol14_half': Case('保底清仓＋SOL 常规档冲高回落限半倍', 'floor_plus_same', .5,
                                  normal_legs=(SOL,), normal_minimum=1.4),
    'floor_cash_sol2_cash_1d': Case('保底清仓＋SOL 二倍以上反转清最多一天', 'floor_plus_same', 0.,
                                    normal_legs=(SOL,), normal_maximum_days=1),
    'floor_cash_sol2_cash_2d': Case('保底清仓＋SOL 二倍以上反转清最多两天', 'floor_plus_same', 0.,
                                    normal_legs=(SOL,), normal_maximum_days=2),
    'floor_cash_sol2_cash_3d': Case('保底清仓＋SOL 二倍以上反转清最多三天', 'floor_plus_same', 0.,
                                    normal_legs=(SOL,), normal_maximum_days=3),
    'floor_cash_sol2_one_1d': Case('保底清仓＋SOL 二倍以上反转限一倍最多一天', 'floor_plus_same', 1.,
                                   normal_legs=(SOL,), normal_maximum_days=1),
    'floor_cash_sol2_one_3d': Case('保底清仓＋SOL 二倍以上反转限一倍最多三天', 'floor_plus_same', 1.,
                                   normal_legs=(SOL,), normal_maximum_days=3),
}


class TrendDay(NamedTuple):
    armed: bool
    drawdown: float
    below: bool
    above: bool
    volume_break: bool


def trend_features(daily):
    closes, volumes, near = [], [], []
    previous_low = None
    out = {}
    for d, close, _, low, volume in daily:
        if len(closes) >= HIGH_LOOKBACK:
            high = max(closes[-HIGH_LOOKBACK:])
            mean = fmean([*closes[-(TREND_DAYS - 1):], close])
            armed = any(near[-ARM_DAYS:])
            volume_break = close < previous_low and volume > VOLUME_RATIO * fmean(volumes[-VOLUME_DAYS:])
            out[d] = TrendDay(armed, 1 - close / high, close < mean, close > mean, volume_break)
            near.append(close >= NEAR_HIGH * high)
        closes.append(close)
        volumes.append(volume)
        previous_low = low
    return out


def trend_exits(zones, allowed, drop, use_volume):
    active = False
    recovered = 0
    limited, entries = set(), []
    for day, fields in zones.items():
        if day not in allowed:
            active = False
            recovered = 0
            continue
        if active:
            recovered = recovered + 1 if fields.above else 0
            if recovered >= 2:
                active = False
        else:
            breaks = fields.volume_break if use_volume else fields.below and fields.drawdown >= drop
            if fields.armed and breaks:
                active, recovered = True, 0
                entries.append(day)
        if active:
            limited.add(day)
    return limited, entries


def same_day_exits(readings, allowed, maximum_days=None):
    age, previous = 0, None
    limited, entries = set(), []
    for day, row in readings.items():
        if day not in allowed or not row.middle < row.close < row.upper:
            age = 0
        elif age:
            age += 1
        elif (previous is not None and row.high >= row.upper and row.rsi > RSI
              and row.adx < ADX and row.close < previous.close):
            age = 1
            entries.append(day)
        if age and (maximum_days is None or age <= maximum_days):
            limited.add(day)
        previous = row
    return limited, entries


def apply_caps(base, guards):
    return {d: {s: min(target, guards[s].get(d, target)) for s, target in weights.items()}
            for d, weights in base.items()}


def normal_signal_days(base, normal_days, symbol, minimum):
    threshold = prior.WEIGHT * minimum
    return {d for d in normal_days if base[d][symbol] >= threshold}


def report(protocol, data):
    lines = ['# JM4 更早、更深的高位退出回测', '',
             '在已完成日线下测试上轨当天回落、高位短趋势破位和高位放量破前低。'
             '同一基础目标逐腿限仓。BTC 信号对两腿共同限仓。叠加版本都保留保底档次日确认清该腿，'
             '并在指定的本币常规仓位上测试当天反转。限时版本从反转日开始计日。', '',
             '训练截止 2024 年初。训练中两种成本的回撤均下降才参与按最小 Calmar 增量排序。'
             '2024 年起独立起算，属于已见历史。', '',
             '| 方案 | 全期 Calmar 主／压力 | 全期最大回撤 主／压力 | 2024 年起 Calmar 主／压力 | 2024 年起最大回撤 主／压力 |',
             '|---|---:|---:|---:|---:|']
    evaluation = data['evaluation']
    order = ['jm4', *data['training_rank'], *(k for k in CASES if k != 'jm4' and k not in data['training_rank'])]
    for name in order:
        columns = [CASES[name].title]
        for w in ('full', 'since2024'):
            metrics = [evaluation[w][c][name].get('metrics') for c in ('main', 'stress')]
            columns += ['／'.join(f'{x["calmar"]:.3f}' if x else '触线' for x in metrics),
                        '／'.join(f'{x["drawdown"]:.2%}' if x else '—' for x in metrics)]
        lines.append('| ' + ' | '.join(columns) + ' |')
    left, right = protocol['fixed_interval']
    lines.extend(['', f'## 固定长回撤阶段 {left} 至 {right}', '',
                  '| 方案 | 主／压力区间回撤 | 主／压力区间收益 | 主／压力全期年化 | 全期减仓日 |',
                  '|---|---:|---:|---:|---:|'])
    for name in order:
        cases = [evaluation['full'][c][name] for c in ('main', 'stress')]
        columns = [CASES[name].title]
        for k in ('drawdown', 'return_in_interval'):
            columns.append('／'.join(f'{x["fixed_interval"][k]:.2%}' if 'fixed_interval' in x else '—' for x in cases))
        columns.append('／'.join(f'{x["metrics"]["cagr"]:.2%}' if 'metrics' in x else '—' for x in cases))
        columns.append(str(cases[0]['changed_days']))
        lines.append('| ' + ' | '.join(columns) + ' |')
    return '\n'.join(lines) + '\n'


def run(folder):
    frozen = jm4.verify_replay()
    if canonical(frozen) != jm4.REGISTRATION.read_bytes():
        raise ValueError('JM4 registration differs from source')
    source = json.loads((jm4.SOURCE / 'protocol.json').read_bytes())
    prior_floor = json.loads((FLOOR_SOURCE / 'protocol.json').read_bytes())
    code = prior_floor['code_sha256']
    if any(prior.sha(Path(__file__).with_name(name)) != digest for name, digest in code.items()):
        raise ValueError('Archived implementation has changed')
    base = json.loads((jm4.SOURCE / 'target_weights.json').read_bytes())[jm4.CASE]
    if prior.sha(prior.btc.SPOT) != source['btc_spot_sha256']:
        raise ValueError('Frozen BTC tape changed')
    tape_source = json.loads(prior.btc.SPOT.read_bytes())
    tape = list(anchors.tape(tape_source))
    btc = [(row[0].isoformat(), row[2], float(raw[2]), row[3], row[4])
           for row, raw in zip(tape, tape_source['klines'], strict=True)]
    cycle = anchors.cycle_with_line(tape, anchors.levels(tape)[sizing.QUANTILE])
    floor_days = {d for d in base if cycle[d]['reason'] == 'floor'}
    normal_days = {d for d in base if cycle[d]['target'] == 'normal'} - floor_days
    all_held = {s: {d for d, weights in base.items() if weights[s] > 0} for s in prior.SYMBOLS}
    btc_held = set.union(*all_held.values())
    four, funding = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if funding != source['funding_input_sha256'] or hashes != source['hourly_input_sha256']:
        raise ValueError('Frozen market evidence has changed')
    alt = {s: list(bollinger.daily_bars(s, rows)) for s, rows in four.items()}
    readings = {s: reversal.features(bars) for s, bars in alt.items()}
    trends = {s: trend_features(bars) for s, bars in alt.items()}
    btc_trends = trend_features(btc)
    floor_exits = {}
    for s in prior.SYMBOLS:
        allowed = floor_days & all_held[s]
        decisions = {d: {'cycle': 'normal' if d in allowed else 'cash'} for d in base}
        floor_exits[s] = timing.active_dates(decisions, readings[s], 'high', timing.Params(ADX, RSI, 1, 0.))
    cases, events = {}, {}
    for name, case in CASES.items():
        caps = {s: {} for s in prior.SYMBOLS}
        labels = {}
        if case.signal in ('btc', 'combined'):
            days, labels['BTCUSDT'] = trend_exits(btc_trends, btc_held, case.drop, False)
            btc_cap = prior.WEIGHT * (1. if case.signal == 'combined' else case.cap)
            caps = {s: dict.fromkeys(days & all_held[s], btc_cap) for s in prior.SYMBOLS}
        for s in prior.SYMBOLS:
            allowed = floor_days & all_held[s] if case.floor else all_held[s]
            label = s
            if case.signal in ('next', 'floor_plus_same'):
                floor_cap = case.cap if case.signal == 'next' else 0.
                active, entries = floor_exits[s]
                caps[s].update(dict.fromkeys(active, prior.WEIGHT * floor_cap))
                labels[s] = list(entries)
                if s not in case.normal_legs:
                    continue
                allowed = normal_signal_days(base, normal_days, s, case.normal_minimum)
                active, entry_dates = same_day_exits(readings[s], allowed, case.normal_maximum_days)
                label = f'{s}_normal'
            elif case.signal == 'same':
                active, entry_dates = same_day_exits(readings[s], allowed)
            elif case.signal in ('leg', 'volume', 'combined'):
                active, entry_dates = trend_exits(trends[s], allowed, case.drop, case.signal == 'volume')
            else:
                continue
            labels[label] = entry_dates
            cap = prior.WEIGHT * case.cap
            for d in active:
                caps[s][d] = min(caps[s].get(d, cap), cap)
        cases[name] = apply_caps(base, caps)
        events[name] = labels
    previous_targets = json.loads((FLOOR_SOURCE / 'targets.json').read_bytes())['wide_high']
    if cases['floor_next_half'] != previous_targets:
        raise ValueError('Prior high-reversal target differs')
    for plan in cases.values():
        if any(row[s] > base[d][s] for d, row in plan.items() for s in prior.SYMBOLS):
            raise ValueError('An exit rule raised exposure above the JM4 target')
    interval = frozen['metrics']['full']['main']['metrics']['peak_trough']
    protocol = {k: source[k] for k in ('windows', 'seed_usdt', 'fee', 'slippage', 'maintenance', 'drift',
                                        'btc_spot_sha256', 'hourly_input_sha256', 'funding_input_sha256')}
    protocol.update(jm4_sha256=prior.sha(jm4.REGISTRATION),
                    market_visibility='BTC spot and ETH/SOL completed daily bars at 20:00 UTC; original hourly replay',
                    source_hashes={name: prior.sha(FLOOR_SOURCE / name)
                                   for name in ('protocol.json', 'targets.json', 'results.json')},
                    code_sha256={**code, Path(__file__).name: prior.sha(__file__)},
                    case_parameters={n: c._asdict() for n, c in CASES.items()}, fixed_interval=interval,
                    parameters=dict(high_days=HIGH_LOOKBACK, high_distance=1-NEAR_HIGH, armed_days=ARM_DAYS,
                                    trend_days=TREND_DAYS, volume_days=VOLUME_DAYS, volume_ratio=VOLUME_RATIO,
                                    adx=ADX, rsi=RSI, restore_days=2))
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    atomic_write(folder / 'targets.json', canonical(cases))
    atomic_write(folder / 'exit_events.json', canonical(events))
    evidence = {name: prior.sha(folder / name) for name in ('protocol.json', 'targets.json', 'exit_events.json')}
    cutoff = protocol['windows']['since2024'][0][:10]
    daily_anchors = hourly.daily_anchors(four)
    results, training = {}, {c: {} for c in protocol['slippage']}
    for w, (left, right) in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, (left, right))
        rows = {s: [r for r in bars if start <= r[0] < end] for s, bars in market.items()}
        results[w] = {}
        for c, slip in protocol['slippage'].items():
            summaries = results[w][c] = {}
            for name, plan in cases.items():
                account, _ = hourly.book.replay(
                    rows, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                    maintenance=protocol['maintenance'], drift=protocol['drift'],
                    drop=jm2.PARAMETERS['joint_minimum_hourly_drop'], **daily_anchors)
                data = canonical(account)
                if name == 'jm4' and data != (jm4.SOURCE / f'{w}_{c}_{jm4.CASE}.json').read_bytes():
                    raise ValueError(f'JM4 reference does not reproduce: {w}/{c}')
                if name == 'floor_next_half' and data != (FLOOR_SOURCE / f'{w}_{c}_wide_high.json').read_bytes():
                    raise ValueError(f'Prior high-reversal book differs: {w}/{c}')
                ledger = account['ledger']
                stats = hourly.four_hour.risk_metrics(account, start, end)
                stats['changed_days'] = sum(left[:10] <= d < right[:10] and row != base[d] for d, row in plan.items())
                summaries[name] = stats
                if w == 'full':
                    first_close = prior.btc.date_at(start + prior.book.DAY)
                    training[c][name] = prior.measure(ledger, first_close, cutoff) if ledger[-1]['date'] >= cutoff else None
                    if ledger[-1]['date'] >= interval[-1]:
                        stats['fixed_interval'] = drawdown.fixed_interval(ledger, *interval)
                filename = f'{w}_{c}_{name}.json'
                atomic_write(folder / filename, data)
                evidence[filename] = hashlib.sha256(data).hexdigest()
    advances = {n: min(training[c][n]['calmar'] - training[c]['jm4']['calmar'] for c in training)
                for n in cases if n != 'jm4' and all(training[c][n] is not None and
                    training[c][n]['drawdown'] < training[c]['jm4']['drawdown'] for c in training)}
    final = dict(evaluation=results, training=training, training_delta=advances, evidence_sha256=evidence,
                 training_rank=sorted(advances, key=lambda n: (-advances[n], n)))
    atomic_write(folder / 'results.json', canonical(final))
    atomic_write(folder / 'report.md', report(protocol, final).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
