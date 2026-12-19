"""Replay Bollinger-band reversals within the frozen BTC cycle."""
import datetime as dt
import json
from pathlib import Path
from statistics import fmean, pstdev
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_bollinger as bollinger
from . import eth_sol_cycle_roll as prior
from . import jm1


ROOT = prior.ROOT.parent / 'eth_sol_bollinger_reversal'
THRESHOLDS = {'strict': (20., 35., 65.), 'relaxed': (25., 40., 60.)}
NAMES = {'jm1': 'JM1 突破', 'cycle_reference': '园园原 1.4 倍',
         'strict': '严格反转', 'strict_jm1': 'JM1＋严格反转',
         'relaxed': '宽松反转', 'relaxed_jm1': 'JM1＋宽松反转',
         'relaxed_low_jm1': 'JM1＋仅低位加仓', 'relaxed_high_jm1': 'JM1＋仅高位减仓'}
INDICATOR_DAYS = 14
BAND_DAYS = 20
STDDEVS = 2.
OVERRIDE = {'low': 3., 'high': 1.}


class DailySignal(NamedTuple):
    close: float
    high: float
    low: float
    lower: float
    middle: float
    upper: float
    adx: float
    rsi: float


def wilder(values, previous):
    if previous is None:
        return fmean(values[-INDICATOR_DAYS:])
    return previous + (values[-1] - previous) / INDICATOR_DAYS


def features(daily):
    closes, ranges, pos_di_moves, neg_di_moves, rises, falls, dxs = [], [], [], [], [], [], []
    smooth_range = smooth_pos = smooth_neg = gain = loss = adx = None
    previous = None
    readings = {}
    for day, close, high, low, _ in daily:
        closes.append(close)
        if previous is not None:
            previous_close, previous_high, previous_low = previous
            up = high - previous_high
            down = previous_low - low
            ranges.append(max(high - low, abs(high - previous_close), abs(low - previous_close)))
            pos_di_moves.append(up if up > max(0., down) else 0.)
            neg_di_moves.append(down if down > max(0., up) else 0.)
            rises.append(max(0., close - previous_close))
            falls.append(max(0., previous_close - close))
        previous = close, high, low
        if len(ranges) < INDICATOR_DAYS:
            continue
        smooth_range = wilder(ranges, smooth_range)
        smooth_pos = wilder(pos_di_moves, smooth_pos)
        smooth_neg = wilder(neg_di_moves, smooth_neg)
        gain = wilder(rises, gain)
        loss = wilder(falls, loss)
        rsi = 100. * gain / (gain + loss) if gain + loss else 50.
        pos_di = smooth_pos / smooth_range if smooth_range else 0.
        neg_di = smooth_neg / smooth_range if smooth_range else 0.
        dx = 100. * abs(pos_di - neg_di) / (pos_di + neg_di) if pos_di + neg_di else 0.
        dxs.append(dx)
        if len(dxs) < INDICATOR_DAYS:
            continue
        adx = wilder(dxs, adx)
        if len(closes) >= BAND_DAYS:
            sample = closes[-BAND_DAYS:]
            middle = fmean(sample)
            delta = STDDEVS * pstdev(sample, middle)
            readings[day] = DailySignal(close, high, low, middle - delta, middle, middle + delta, adx, rsi)
    return readings


def reversals(decisions, readings, thresholds, sides=('low', 'high')):
    adx_limit, low_rsi, high_rsi = thresholds
    active = pending = previous = None
    overrides, confirmations = {}, {}
    for day, state in decisions.items():
        today = readings.get(day)
        if state['cycle'] != 'normal' or today is None:
            active = pending = None
            previous = today
            continue
        in_lower_half = today.lower < today.close < today.middle
        in_upper_half = today.middle < today.close < today.upper
        if (active == 'low' and not in_lower_half) or (active == 'high' and not in_upper_half):
            active = None
        if active is None and pending is not None and today.adx < adx_limit:
            if pending == 'low' and in_lower_half and today.close > previous.close:
                active = pending
            elif pending == 'high' and in_upper_half and today.close < previous.close:
                active = pending
            if active:
                confirmations[day] = {'side': active, 'setup': previous._asdict(), 'confirm': today._asdict()}
        pending = None
        if active is None and today.adx < adx_limit:
            if 'low' in sides and today.low <= today.lower and today.rsi < low_rsi:
                pending = 'low'
            elif 'high' in sides and today.high >= today.upper and today.rsi > high_rsi:
                pending = 'high'
        if active:
            overrides[day] = active
        previous = today
    return overrides, confirmations


def overlay(targets, overrides):
    return {day: {s: prior.WEIGHT * OVERRIDE[side] if (side := overrides[s].get(day)) else weight
                  for s, weight in weights.items()} for day, weights in targets.items()}


def report(protocol, counts, results):
    lines = ['# ETH 与 SOL 布林带反转回测', '',
             '两币只在 BTC 周期牛市常态内使用自己的反转信号。'
             '下轨触及后，下一日收涨并回到下轨与中轨之间才升至 3 倍。'
             '上轨触及后，下一日收跌并回到中轨与上轨之间才降至 1 倍。'
             '回到中轨、原方向再次出轨或离开牛市常态时结束。', '',
             '严格版要求 ADX 低于 20，触轨日 RSI 低于 35 或高于 65。'
             '宽松版分别采用 25、40、60。触轨与确认两日都检查 ADX。'
             '纯反转使用原 1.4 倍常态作为待机，叠加版在反转状态结束后恢复 JM1 目标。'
             '用宽松阈值分别关闭一侧信号，诊断低位加仓与高位减仓的贡献。', '',
             '| 阈值 | 标的 | 全期低位确认 | 全期高位确认 | 2024 年起低位确认 | 2024 年起高位确认 |',
             '|---|---|---:|---:|---:|---:|']
    for rule, symbols in counts.items():
        for symbol, data in symbols.items():
            values = [str(data[w][side]) for w in ('full', 'since2024') for side in OVERRIDE]
            lines.append('| ' + ' | '.join([NAMES[rule], symbol, *values]) + ' |')
    for label, costs in results.items():
        start, end = protocol['windows'][label]
        lines.extend(['', f'## {start} 至 {end} UTC', '',
                      '| 方案 | 每边滑点 | 累计收益 | 年化 | 最大收盘回撤 | Calmar |',
                      '|---|---:|---:|---:|---:|---:|'])
        for cost, cases in costs.items():
            for name, case in cases.items():
                metrics = case.get('metrics')
                if metrics is None:
                    timestamp = prior.utc_time(case['margin_event']['timestamp'])
                    values = [f'触线中止（{timestamp} UTC）', '—', '—', '—']
                else:
                    values = [f'{metrics[k]:.2%}' for k in ('return_in_window', 'cagr', 'drawdown')]
                    values.append(f'{metrics["calmar"]:.3f}' if metrics['calmar'] is not None else '—')
                lines.append('| ' + ' | '.join([NAMES[name], f'{protocol["slippage"][cost]:.2%}', *values]) + ' |')
    return '\n'.join(lines) + '\n'


def run(folder):
    frozen = jm1.verify_replay()
    source = json.loads((jm1.SOURCE / 'protocol.json').read_bytes())
    saved = json.loads((jm1.SOURCE / 'targets.json').read_bytes())
    markets, evidence = prior.inputs.load_market()
    if evidence != source['evidence'] or prior.sha(prior.btc.SPOT) != source['btc_spot_sha256']:
        raise ValueError('Market data differs from JM1')
    daily_btc = list(prior.btc.spot.bars(json.loads(prior.btc.SPOT.read_bytes())))
    window, base, decisions, first, end = prior.prepare(markets, prior.signals.cycle(daily_btc))
    if [prior.utc_time(first), prior.utc_time(end)] != source['windows']['full']:
        raise ValueError('Backtest window differs from JM1')
    targets = {'jm1': saved[jm1.CASE], 'cycle_reference': base['cycle_reference']}
    if targets['cycle_reference'] != saved['cycle_reference']:
        raise ValueError('BTC cycle reference differs from the frozen replay')
    protocol = {k: source[k] for k in ('symbols', 'weight_per_leg', 'windows', 'seed_usdt', 'fee',
                                        'slippage', 'maintenance', 'drift', 'decision', 'funding', 'risk',
                                        'evidence', 'btc_spot_sha256', 'pdf_sha256')}
    protocol.update(jm1_source=frozen['source_run'], jm1_evidence=jm1.SOURCE_HASHES,
                    code_sha256={**frozen['code_sha256'], Path(__file__).name: prior.sha(__file__)},
                    adx_rsi_days=INDICATOR_DAYS, band_days=BAND_DAYS, band_stddevs=STDDEVS,
                    thresholds=THRESHOLDS, override_gears=OVERRIDE,
                    side_diagnostics='relaxed threshold, one side at a time, with JM1 fallback',
                    confirmation='next completed day, momentum toward middle; ADX on both days')
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))

    daily = {s: list(bollinger.daily_bars(s, rows)) for s, rows in markets.items()}
    readings = {s: features(rows) for s, rows in daily.items()}
    confirmations, counts = {}, {}
    for rule, thresholds in THRESHOLDS.items():
        overrides, events = {}, {}
        for s, series in readings.items():
            overrides[s], events[s] = reversals(decisions, series, thresholds)
        targets[rule] = overlay(targets['cycle_reference'], overrides)
        targets[f'{rule}_jm1'] = overlay(targets['jm1'], overrides)
        confirmations[rule] = events
        counts[rule] = {
            s: {window_name: {side: sum(r['side'] == side and d >= start[:10] for d, r in by_day.items())
                              for side in OVERRIDE}
                for window_name, (start, _) in protocol['windows'].items()} for s, by_day in events.items()}
    for side in OVERRIDE:
        overrides = {}
        name = f'relaxed_{side}_jm1'
        confirmations[name] = {}
        for s, series in readings.items():
            overrides[s], confirmations[name][s] = reversals(decisions, series, THRESHOLDS['relaxed'], (side,))
        targets[name] = overlay(targets['jm1'], overrides)
    atomic_write(folder / 'confirmations.json', canonical(confirmations))
    atomic_write(folder / 'targets.json', canonical(targets))

    results = {}
    for label, (left, _) in protocol['windows'].items():
        start = bollinger.to_stamp(left)
        rows = {s: [r for r in series if r[0] >= start] for s, series in window.items()}
        results[label] = {}
        for cost, slip in protocol['slippage'].items():
            cases = results[label][cost] = {}
            for name, plan in targets.items():
                account = prior.book.replay(rows, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                                            maintenance=protocol['maintenance'], drift=protocol['drift'])
                cases[name] = prior.summary(account, start, end)
                if name == 'jm1' and cases[name] != frozen['metrics'][label][cost]:
                    raise ValueError(f'JM1 metric differs from frozen ledger: {label}/{cost}')
                atomic_write(folder / f'{label}_{cost}_{name}.json', canonical(account))
    atomic_write(folder / 'results.json', canonical(dict(confirmations=counts, evaluation=results)))
    atomic_write(folder / 'report.md', report(protocol, counts, results).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
