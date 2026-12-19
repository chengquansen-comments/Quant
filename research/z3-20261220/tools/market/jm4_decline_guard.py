"""Research normal-regime drawdown protection on the frozen JM4 divergence candidate."""
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import jm4_left_exit as left
from .jm4_left_exit import BTC, ETH, SOL, anchors, bollinger, drawdown, hourly, prior, sizing, top_exit


ROOT = prior.ROOT.parent / 'jm4_decline_guard'
SOURCE = left.ROOT / '20261127T035958_935567Z'
BASE = 'rsi_attack_cash'
COSTS = ('main', 'stress')
BASES = {'jm4': 'JM4', 'floor_next_cash': '保底档清仓', BASE: '左侧 RSI 背离清仓'}
EMA = {BTC: 30, ETH: 24, SOL: 18}
RELATIVE = {ETH: (20, .04), SOL: (15, .06)}
SHOCK = {BTC: .03, ETH: .07, SOL: .09}
SHOCK_HOLD, SHOCK_BOUNCE = 3, .04
VOL_FAST, VOL_SLOW, VOL_RATIO = 10, 60, 1.4
SIGNALS = {'all': '三币同步转弱', 'two': '至少两币转弱', 'leg': 'BTC 与本币转弱',
           'relative': '本币均线下且相对走弱', 'vol': '本币均线下且下行波动放大', 'shock': '急跌后限仓',
           'blend': '三币同步转弱或急跌'}


class Case(NamedTuple):
    signal: str
    cap: float
    recovery: int = 2
    legs: tuple[str, ...] = prior.SYMBOLS
    minimum: float = 0.


def specifications():
    cases = {f'{s}_{label}': Case(s, cap) for s in ('all', 'two', 'leg', 'relative', 'vol')
             for label, cap in (('one', 1.), ('half', .5), ('cash', 0.))}
    cases.update({f'{s}_fast': Case(s, 1., recovery=1) for s in ('all', 'leg', 'relative', 'vol')})
    cases.update({f'{s}_sol_half': Case(s, .5, legs=(SOL,)) for s in ('all', 'leg', 'relative', 'vol')})
    cases.update({f'{s}_attack_half': Case(s, .5, minimum=2.) for s in ('all', 'leg', 'relative', 'vol')})
    cases.update(shock_one=Case('shock', 1.), shock_half=Case('shock', .5),
                 shock_sol_half=Case('shock', .5, legs=(SOL,)), blend_one=Case('blend', 1.),
                 blend_half=Case('blend', .5))
    return cases


def price_features(prices, span):
    ema = None
    returns = []
    out = {}
    previous = None
    for day, close in prices.items():
        ema = close if ema is None else ema + (close - ema) * 2 / (span + 1)
        change = 0. if previous is None else close / previous - 1
        if previous is not None:
            returns.append(min(0., math.log1p(change)) ** 2)
        previous = close
        spike = False
        if len(returns) >= VOL_FAST + VOL_SLOW:
            slow = fmean(returns[-(VOL_FAST + VOL_SLOW):-VOL_FAST])
            spike = slow > 0 and fmean(returns[-VOL_FAST:]) >= VOL_RATIO ** 2 * slow
        if len(returns) >= span:
            out[day] = (close < ema, change, spike)
    return out


def features(prices):
    features_by_symbol = {s: price_features(rows, EMA[s]) for s, rows in prices.items()}
    out = {}
    for s in prior.SYMBOLS:
        window, threshold = RELATIVE[s]
        other = SOL if s == ETH else ETH
        days = list(prices[s])
        out[s] = {}
        for i, day in enumerate(days):
            if not all(day in roles for roles in features_by_symbol.values()) or i < window:
                continue
            down, change, vol = features_by_symbol[s][day]
            btc_down, btc_change, _ = features_by_symbol[BTC][day]
            other_down = features_by_symbol[other][day][0]
            then = days[i - window]
            if then not in prices[BTC]:
                continue
            ratio_change = prices[s][day] / prices[s][then] / (prices[BTC][day] / prices[BTC][then]) - 1
            out[s][day] = (prices[s][day], {
                'all': down and btc_down and other_down,
                'two': int(down) + btc_down + other_down >= 2,
                'leg': down and btc_down,
                'relative': down and ratio_change <= -threshold,
                'vol': down and vol,
                'shock': change < -SHOCK[s] and btc_change < -SHOCK[BTC],
            })
    return out


def trend_limits(readings, allowed, signal, recovery):
    active = False
    clear = 0
    dates = set()
    for day, (_, flags) in readings.items():
        if day not in allowed:
            active, clear = False, 0
            continue
        if flags[signal]:
            active, clear = True, 0
        elif active:
            clear += 1
            active = clear < recovery
        if active:
            dates.add(day)
    return dates


def shock_limits(readings, allowed):
    left_days, bounce = 0, 0.
    dates = set()
    for day, (close, flags) in readings.items():
        if day not in allowed:
            left_days = 0
            continue
        if flags['shock']:
            left_days, bounce = SHOCK_HOLD, close * (1 + SHOCK_BOUNCE)
        elif close >= bounce:
            left_days = 0
        if left_days:
            dates.add(day)
            left_days -= 1
    return dates


def target_plan(base, normal, readings, case):
    guards = {s: {} for s in prior.SYMBOLS}
    for s in case.legs:
        allowed = {d for d in normal if base[d][s] > case.cap * prior.WEIGHT and
                   base[d][s] >= case.minimum * prior.WEIGHT}
        if case.signal == 'blend':
            limited = trend_limits(readings[s], allowed, 'all', case.recovery) | shock_limits(readings[s], allowed)
        elif case.signal == 'shock':
            limited = shock_limits(readings[s], allowed)
        else:
            limited = trend_limits(readings[s], allowed, case.signal, case.recovery)
        guards[s] = dict.fromkeys(limited, case.cap * prior.WEIGHT)
    return top_exit.apply_caps(base, guards)


def title(case):
    scope = '仅 SOL' if case.legs == (SOL,) else '两腿'
    activation = '，仅二倍档' if case.minimum else ''
    release = '，首日恢复' if case.recovery == 1 else ''
    return f'{SIGNALS[case.signal]}，{scope}限 {case.cap:g} 倍{activation}{release}'


def render(protocol, result):
    names = {**BASES, **{n: title(c) for n, c in specifications().items()}}
    full = result['evaluation']['full']
    names = sorted(names.items(), key=lambda item: (
        item[0] not in BASES, -min(full[c][item[0]].get('metrics', {}).get('calmar', -math.inf) for c in COSTS)))
    lines = ['# JM4 左侧候选的下跌阶段保护', '',
             '只限制原策略正常档。费用、滑点和小时保护与原账本一致。所有窗口均为已见历史。', '',
             '| 方案 | 全期 Calmar 主／压力 | 全期最大回撤 主／压力 | 全期夏普 主／压力 | 2024 年起 Calmar 主／压力 | 左侧候选峰谷区间回撤 主／压力 | 新减仓日 |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for key, label in names:
        columns = [label]
        for window, section, metric, fmt in (('full', 'metrics', 'calmar', '.3f'),
                ('full', 'metrics', 'drawdown', '.2%'), ('full', 'metrics', 'sharpe', '.3f'),
                ('since2024', 'metrics', 'calmar', '.3f'), ('full', 'left_interval', 'drawdown', '.2%')):
            rows = [result['evaluation'][window][c][key].get(section, {}) for c in COSTS]
            columns.append('／'.join(format(row[metric], fmt) if metric in row else '—' for row in rows))
        columns.append(str(full['main'][key]['changed_days']))
        lines.append('| ' + ' | '.join(columns) + ' |')
    start, end = protocol['left_interval']
    lines += ['', f'左侧候选原峰谷区间为 {start} 至 {end}。',
              '全期改进门槛相对左侧基线按双成本各增加 0.10 计算，已登记 JM4 及保底对照同时列出。']
    return '\n'.join(lines) + '\n'


def run(folder):
    source_result = json.loads((SOURCE / 'results.json').read_bytes())
    archived = source_result['evidence_sha256']
    if any(prior.sha(SOURCE / n) != archived[n] for n in ('protocol.json', 'targets.json')):
        raise ValueError('Archived source evidence differs')
    src = json.loads((SOURCE / 'protocol.json').read_bytes())
    code = src['code_sha256']
    if any(prior.sha(Path(__file__).with_name(n)) != digest for n, digest in code.items()):
        raise ValueError('Archived implementation has changed')
    targets = json.loads((SOURCE / 'targets.json').read_bytes())
    plans = {n: targets[n] for n in BASES}
    base = plans[BASE]
    if prior.sha(prior.btc.SPOT) != src['btc_spot_sha256']:
        raise ValueError('Frozen BTC tape changed')
    tape = list(anchors.tape(json.loads(prior.btc.SPOT.read_bytes())))
    cycle = anchors.cycle_with_line(tape, anchors.levels(tape)[sizing.QUANTILE])
    normal = {d for d in base if cycle[d]['target'] == 'normal' and cycle[d]['reason'] != 'floor'}
    four, funding = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != src['hourly_input_sha256'] or funding != src['funding_input_sha256']:
        raise ValueError('Frozen market evidence has changed')
    prices = {s: {d: close for d, close, *_ in bollinger.daily_bars(s, bars)} for s, bars in four.items()}
    prices[BTC] = {day.isoformat(): close for day, _, close, *_ in tape}
    readings = features(prices)
    cutoff = src['windows']['since2024'][0][:10]
    truncated = features({s: {d: v for d, v in p.items() if d < cutoff} for s, p in prices.items()})
    if truncated != {s: {d: v for d, v in p.items() if d < cutoff} for s, p in readings.items()}:
        raise ValueError('Signals changed after truncating future bars')
    cases = specifications()
    for name, case in cases.items():
        plan = target_plan(base, normal, readings, case)
        if any(v > base[d][s] or (d not in normal and v != base[d][s])
               for d, row in plan.items() for s, v in row.items()):
            raise ValueError(f'Protection changes an out-of-scope target: {name}')
        plans[name] = plan
    protocol = {key: src[key] for key in ('windows', 'seed_usdt', 'fee', 'slippage', 'maintenance', 'drift',
                'btc_spot_sha256', 'hourly_input_sha256', 'funding_input_sha256', 'fixed_interval', 'joint_hourly_drop')}
    peak = source_result['evaluation']['full']['main'][BASE]['metrics']['peak_trough']
    protocol.update(baselines=BASES, case_parameters={n: c._asdict() for n, c in cases.items()}, left_interval=peak,
                    signal_parameters=dict(ema=EMA, relative=RELATIVE, shock=SHOCK, shock_days=SHOCK_HOLD,
                                           shock_bounce=SHOCK_BOUNCE, downside_windows=[VOL_FAST, VOL_SLOW],
                                           downside_ratio=VOL_RATIO),
                    replay_clock=src['market_visibility'], calmar_gate=left.SCORE_GATE, training_end=cutoff,
                    full_and_recent_are_seen=True, source=SOURCE.name,
                    source_hashes={n: prior.sha(SOURCE / n) for n in ('results.json', 'protocol.json', 'targets.json')},
                    code_sha256={**code, Path(__file__).name: prior.sha(__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    evidence = {}
    for filename, payload in (('protocol.json', protocol), ('targets.json', plans)):
        atomic_write(folder / filename, canonical(payload))
        evidence[filename] = prior.sha(folder / filename)
    evaluation, training = {}, {c: {} for c in COSTS}
    daily_anchors = hourly.daily_anchors(four)
    for window, (start_date, end_date) in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, (start_date, end_date))
        bars = {s: [r for r in rows if start <= r[0] < end] for s, rows in market.items()}
        evaluation[window] = {}
        for cost, slip in protocol['slippage'].items():
            scores = evaluation[window][cost] = {}
            for name, plan in plans.items():
                account, _ = hourly.book.replay(bars, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                                                maintenance=protocol['maintenance'], drift=protocol['drift'],
                                                drop=protocol['joint_hourly_drop'], **daily_anchors)
                encoded = canonical(account)
                filename = f'{window}_{cost}_{name}.json'
                digest = hashlib.sha256(encoded).hexdigest()
                if name in BASES and digest != archived[filename]:
                    raise ValueError(f'Baseline failed to reproduce: {filename}')
                ledger = account['ledger']
                result = scores[name] = hourly.four_hour.risk_metrics(account, start, end)
                result['changed_days'] = sum(start_date[:10] <= d < end_date[:10] and row != base[d]
                                             for d, row in plan.items()) if name in cases else 0
                if window == 'full':
                    if ledger[-1]['date'] >= cutoff:
                        first = prior.btc.date_at(start + prior.book.DAY)
                        training[cost][name] = prior.measure(ledger, first, cutoff)
                    for label, interval in (('jm4_interval', protocol['fixed_interval']), ('left_interval', peak)):
                        if ledger[-1]['date'] >= interval[1]:
                            result[label] = drawdown.fixed_interval(ledger, *interval)
                atomic_write(folder / filename, encoded)
                evidence[filename] = digest
    full = evaluation['full']
    frontier = {}
    for n in cases:
        if not all('metrics' in full[c][n] for c in COSTS):
            continue
        frontier[n] = {metric: {c: full[c][n]['metrics'][metric] - full[c][BASE]['metrics'][metric]
                                for c in COSTS} for metric in ('calmar', 'drawdown')}
    passed = [n for n, row in frontier.items() if min(row['calmar'].values()) >= left.SCORE_GATE and
              max(row['drawdown'].values()) < -left.EPS]
    final = dict(evaluation=evaluation, training=training, frontier=frontier, passed=passed, evidence_sha256=evidence)
    atomic_write(folder / 'results.json', canonical(final))
    atomic_write(folder / 'report.md', render(protocol, final).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
