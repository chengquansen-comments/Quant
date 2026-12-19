"""Compare exposure rules on the frozen JM3 730-day 25% floor signal."""
import datetime as dt
import json
import math
from pathlib import Path
from statistics import fmean
from typing import NamedTuple

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_bollinger as bollinger
from . import eth_sol_cycle_roll as prior
from . import eth_sol_hourly_guard as hourly
from . import jm2
from . import jm3
from . import jm3_floor as floor
from . import jm3_floor_anchors as anchors


SOURCE = anchors.ROOT / '20261127T014948_670918Z'
ROOT = prior.ROOT.parent / 'jm3_quantile_floor_sizing'
QUANTILE = 'quantile_25'
LOOKBACK = 20
FIXED = {'cash': 0., 'half': .5, 'three_quarters': .75, 'one_and_quarter': 1.25}
TILTS = {'tilt60': .60, 'tilt65': .65}
NAMES = {'jm3': 'JM3 原版', 'q25': '分位线下一倍', 'cash': '分位线下空仓', 'half': '固定 0.5 倍',
         'three_quarters': '固定 0.75 倍', 'one_and_quarter': '固定 1.25 倍',
         'btc_half_wait': 'BTC 反弹确认，等待时半倍', 'btc_cash_wait': 'BTC 反弹确认，等待时空仓',
         'leg_trend': '两币各自按均线调档', 'relative_strength': '按各币对 BTC 相对强弱',
         'btc_then_legs': '先看 BTC，再看各币均线',
         'btc_boost': '总仓一倍，BTC 确认后 1.25 倍', 'leg_boost': '各腿一倍，独立确认后 1.25 倍',
         'tilt60': '总仓一倍，强弱分配 60／40', 'tilt65': '总仓一倍，强弱分配 65／35'}


class Signal(NamedTuple):
    trend: bool
    return_20d: float


def signals(closes):
    history, result = [], {}
    for day, close in closes.items():
        history.append(close)
        if len(history) <= LOOKBACK:
            continue
        before = history[-LOOKBACK - 1]
        result[day] = Signal(close > before and close > fmean(history[-LOOKBACK:]), close / before - 1)
    return result


def allocation(name, btc, legs):
    if name in FIXED:
        return dict.fromkeys(prior.SYMBOLS, prior.WEIGHT * FIXED[name])
    if name in ('btc_half_wait', 'btc_cash_wait'):
        standby = .5 if name == 'btc_half_wait' else 0.
        return dict.fromkeys(prior.SYMBOLS, prior.WEIGHT * (1. if btc.trend else standby))
    if name == 'btc_boost':
        return dict.fromkeys(prior.SYMBOLS, prior.WEIGHT * (1.25 if btc.trend else 1.))
    if name == 'leg_boost':
        return {s: prior.WEIGHT * (1.25 if state.trend else 1.) for s, state in legs.items()}
    if name in TILTS:
        winners = [s for s, state in legs.items() if state.return_20d >= btc.return_20d]
        if len(winners) != 1:
            return dict.fromkeys(prior.SYMBOLS, prior.WEIGHT)
        return {s: TILTS[name] if s == winners[0] else 1 - TILTS[name] for s in prior.SYMBOLS}
    if name == 'relative_strength':
        return {s: prior.WEIGHT * (1. if state.return_20d >= btc.return_20d else .5)
                for s, state in legs.items()}
    if name == 'btc_then_legs' and not btc.trend:
        return dict.fromkeys(prior.SYMBOLS, prior.WEIGHT * .5)
    if name in ('leg_trend', 'btc_then_legs'):
        return {s: prior.WEIGHT * (1. if state.trend else .5) for s, state in legs.items()}
    raise ValueError(f'Unknown floor allocation {name}')


def target_plan(name, base, floor_days, btc, legs):
    return {d: (allocation(name, btc[d], {s: data[d] for s, data in legs.items()}) if d in floor_days else weights)
            for d, weights in base.items()}


def floor_stats(ledger, plan, floor_days, left, right):
    subset = {d for d in floor_days if left <= d < right}
    logs = [math.log(b['nav'] / a['nav']) for a, b in zip(ledger, ledger[1:]) if a['date'] in subset]
    mean = {s: fmean(plan[d][s] for d in subset) if subset else 0. for s in prior.SYMBOLS}
    return dict(floor_days=len(subset), average_floor_gross=sum(mean.values()), average_floor_by_symbol=mean,
                floor_window_return=math.expm1(math.fsum(logs)) if len(logs) == len(subset) else None)


def report(protocol, results):
    data, training = results['evaluation'], results['training']
    lines = ['# 730 日 25% 分位线以下的持仓回测', '',
             '候选只对分位线状态机已经确认的保底日调整仓位。所有信号取已完成日线。'
             '均线确认要求收盘高于本币 20 日均线且均线上行。相对强弱比较币种和 BTC 的近 20 日收益。', '',
             '首轮结果复核后追加确认加仓和总仓约束测试。确认加仓从一倍提高至 1.25 倍。'
             '总仓约束版在两币中仅一币跑赢 BTC 时，调整强弱腿比例，总名义保持一倍。补测沿用同一已看历史。', '',
             '训练排名以 2024 年前对比分位线下一倍的最小两成本 Calmar 增量为准。'
             '全期双成本另外对比 JM3，2024 年起属于已见历史。', '',
             '| 方案 | 全期 Calmar 主／压力 | 2024 年起 Calmar 主／压力 | 训练相对固定一倍 Calmar 增量 主／压力 |',
             '|---|---:|---:|---:|']
    for name, title in NAMES.items():
        calmar = ['／'.join(f'{m["calmar"]:.3f}' if m else '触线' for m in (
            data[w][c][name].get('metrics') for c in ('main', 'stress'))) for w in data]
        delta = ['—' if training[c][name] is None else
                 f'{training[c][name]["calmar"] - training[c]["q25"]["calmar"]:+.3f}' for c in ('main', 'stress')]
        lines.append('| ' + ' | '.join([title, *calmar, '／'.join(delta)]) + ' |')
    for label, by_cost in data.items():
        left, right = protocol['windows'][label]
        lines.extend(['', f'## {left} 至 {right} UTC', '',
                      '| 方案 | 每边滑点 | 年化收益 | 最大回撤 | 夏普率 | 保底日均目标倍数 | 保底日收益连乘 |',
                      '|---|---:|---:|---:|---:|---:|---:|'])
        for cost, cases in by_cost.items():
            for name, row in cases.items():
                m = row.get('metrics')
                values = [f'{m["cagr"]:.2%}', f'{m["drawdown"]:.2%}', f'{m["sharpe"]:.3f}'] if m else [
                    f'触线中止（{prior.utc_time(row["margin_event"]["timestamp"])}）', '—', '—']
                net = row['floor_window_return']
                lines.append('| ' + ' | '.join([NAMES[name], f'{protocol["slippage"][cost]:.2%}', *values,
                                                f'{row["average_floor_gross"]:.3f}',
                                                f'{net:.2%}' if net is not None else '—']) + ' |')
    return '\n'.join(lines) + '\n'


def run(folder):
    registered = jm3.verify_replay()
    if canonical(registered) != jm3.REGISTRATION.read_bytes():
        raise ValueError('JM3 registration differs from source')
    source = json.loads((SOURCE / 'protocol.json').read_bytes())
    old = json.loads((SOURCE / 'targets.json').read_bytes())
    states = json.loads((SOURCE / 'btc_states.json').read_bytes())[QUANTILE]
    code = source['code_sha256']
    if any(prior.sha(Path(__file__).with_name(name)) != digest for name, digest in code.items()):
        raise ValueError('Archived implementation has changed')
    spot_path = prior.btc.SPOT
    if prior.sha(spot_path) != source['btc_spot_sha256']:
        raise ValueError('BTC tape has changed')
    daily = list(anchors.tape(json.loads(spot_path.read_bytes())))
    if anchors.cycle_with_line(daily, anchors.levels(daily)[QUANTILE]) != states:
        raise ValueError('Quantile floor cycle differs from its frozen state')
    four, funding = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != source['hourly_input_sha256'] or funding != source['funding_input_sha256']:
        raise ValueError('Market evidence differs from JM3')
    btc_closes = {d.isoformat(): close for d, _, close, *_ in daily}
    alt_closes = {s: {d: close for d, close, *_ in bollinger.daily_bars(s, rows)} for s, rows in four.items()}
    btc, legs = signals(btc_closes), {s: signals(closes) for s, closes in alt_closes.items()}
    base = old[QUANTILE]
    dates = {d for d in base if states[d]['reason'] == 'floor'}
    if not all(all(value == prior.WEIGHT for value in base[d].values()) for d in dates):
        raise ValueError('Expected one-times exposure on all frozen floor days')
    plans = {'jm3': old['original'], 'q25': base}
    plans.update({name: target_plan(name, base, dates, btc, legs) for name in NAMES if name not in plans})
    for name, plan in plans.items():
        if name != 'jm3' and any(d not in dates and weights != base[d] for d, weights in plan.items()):
            raise ValueError(f'Non-floor targets changed for {name}')
    cutoff = source['windows']['since2024'][0][:10]
    protocol = {k: source[k] for k in ('windows', 'seed_usdt', 'fee', 'slippage', 'maintenance', 'drift',
                                        'btc_spot_sha256', 'funding_input_sha256', 'hourly_input_sha256')}
    protocol.update(source_floor_run=SOURCE.name, jm3_registration_sha256=prior.sha(jm3.REGISTRATION),
                    source_evidence={name: prior.sha(SOURCE / name) for name in (
                        'protocol.json', 'targets.json', 'btc_states.json', 'results.json')},
                    code_sha256={**code, Path(__file__).name: prior.sha(__file__)},
                    cases=NAMES, fixed_gears=FIXED, relative_tilts=TILTS, lookback=LOOKBACK, cutoff=cutoff,
                    floor_episode_count=len(floor.floor_episodes(states, base)))
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    atomic_write(folder / 'targets.json', canonical(plans))
    daily_anchors = hourly.daily_anchors(four)

    results, training = {}, {cost: {} for cost in protocol['slippage']}
    for label, (left, right) in protocol['windows'].items():
        start, stop = map(bollinger.to_stamp, (left, right))
        rows = {s: [r for r in bars if start <= r[0] < stop] for s, bars in market.items()}
        results[label] = {}
        for cost, slip in protocol['slippage'].items():
            cases = results[label][cost] = {}
            for name, plan in plans.items():
                account, _ = hourly.book.replay(
                    rows, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                    maintenance=protocol['maintenance'], drift=protocol['drift'],
                    drop=jm2.PARAMETERS['joint_minimum_hourly_drop'], **daily_anchors)
                evidence = canonical(account)
                if name in ('jm3', 'q25'):
                    origin = 'original' if name == 'jm3' else QUANTILE
                    if evidence != (SOURCE / f'{label}_{cost}_{origin}.json').read_bytes():
                        raise ValueError(f'{name} baseline differs in {label}/{cost}')
                ledger = account['ledger']
                summary = hourly.four_hour.risk_metrics(account, start, stop)
                summary.update(floor_stats(ledger, plan, dates, left[:10], right[:10]))
                cases[name] = summary
                if label == 'full':
                    first_close = prior.btc.date_at(start + prior.book.DAY)
                    training[cost][name] = prior.measure(ledger, first_close, cutoff) if ledger[-1]['date'] >= cutoff else None
                atomic_write(folder / f'{label}_{cost}_{name}.json', evidence)
    gains = {name: min(training[c][name]['calmar'] - training[c]['q25']['calmar'] for c in training)
             for name in NAMES if name != 'jm3' and all(training[c][name] is not None for c in training)}
    result = dict(evaluation=results, training=training, min_training_deltas=gains,
                  training_rank=sorted(gains, key=lambda name: (-gains[name], name)))
    atomic_write(folder / 'results.json', canonical(result))
    atomic_write(folder / 'report.md', report(protocol, result).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
