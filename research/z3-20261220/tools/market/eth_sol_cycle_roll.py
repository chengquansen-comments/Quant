"""Replay the equal-budget ETH/SOL rolling portfolio using frozen public market data."""
import datetime as dt
import json
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from tools.soxs_template.outer_research_study import sha
from tools.soxs_template.weather_mix_study import measure
from . import aiyuan_btc_cycle_perp as btc
from . import eth_sol_roll_book as book
from . import eth_sol_roll_inputs as inputs
from . import eth_sol_roll_signals as signals


SYMBOLS = book.SYMBOLS
WEIGHT = .50
GEARS = {'high': 1.5, 'mid': 3., 'low': 3.5}
CYCLE_REFERENCE = {'normal': 1.4, 'spot': 1., 'cash': 0.}
NAMES = {'cycle_roll': '园园周期＋短线换档', 'range_roll': '仅短线换档',
         'fixed_3x': '固定三倍', 'fixed_1x': '固定一倍', 'cycle_reference': '园园原倍数迁移'}
DRIFT = .10
RECENT = '2024-01-01'
ROOT = btc.SPOT.parents[1] / 'eth_sol_cycle_roll'
BTC_REFERENCE = btc.SPOT.parents[1] / 'aiyuan_btc_cycle_perp_20261120T012619_083886Z/results.json'


def close_zones(rows):
    # A day at 20:00 includes only bars that have already closed by that timestamp.
    daily = {btc.date_at(r[0] + btc.STEP): r[5] for r in rows
             if (r[0] + btc.STEP) % btc.spot.DAY == btc.spot.OFFSET}
    return signals.zones(daily)


def targets_for(cycle, zones):
    range_roll = {s: WEIGHT * GEARS[zones[s]] for s in SYMBOLS}
    one = dict.fromkeys(SYMBOLS, WEIGHT)
    return {
        'cycle_roll': range_roll if cycle == 'normal' else one,
        'range_roll': range_roll,
        'fixed_3x': dict.fromkeys(SYMBOLS, WEIGHT * 3.),
        'fixed_1x': one,
        'cycle_reference': dict.fromkeys(SYMBOLS, WEIGHT * CYCLE_REFERENCE[cycle]),
    }


def prepare(markets, cycles):
    by_symbol = {s: close_zones(markets[s]) for s in SYMBOLS}
    first_day = max(min(cycles), *(min(by_symbol[s]) for s in SYMBOLS))
    first = max(markets[s][0][0] for s in SYMBOLS)
    end = min(markets[s][-1][0] + btc.STEP for s in SYMBOLS)
    first = next((row[0] for row in markets[SYMBOLS[0]] if first <= row[0] < end
                  and row[0] % btc.spot.DAY == btc.spot.OFFSET and btc.date_at(row[0]) >= first_day), end)
    end -= (end - btc.spot.OFFSET) % btc.spot.DAY
    if end <= first:
        raise ValueError('No complete trading session after signal warm-up')
    window = {s: [r for r in markets[s] if first <= r[0] < end] for s in SYMBOLS}
    for s in SYMBOLS:
        if [r[0] for r in window[s]] != list(range(first, end, btc.STEP)):
            raise ValueError(f'Incomplete four-hour market for {s}')
    targets = {name: {} for name in NAMES}
    decisions = {}
    for stamp in range(first, end, btc.spot.DAY):
        day = btc.date_at(stamp)
        state = cycles[day]
        readings = {s: by_symbol[s][day] for s in SYMBOLS}
        weights = targets_for(state['target'], {s: readings[s]['zone'] for s in SYMBOLS})
        for name in NAMES:
            targets[name][day] = weights[name]
        decisions[day] = dict(cycle=state['target'], reason=state['reason'], assets=readings,
                              cycle_roll=weights['cycle_roll'], range_roll=weights['range_roll'])
    return window, targets, decisions, first, end


def summary(account, start, end):
    result = {key: account[key] for key in ('status', 'fees', 'net_funding_paid', 'lowest_margin_ratio')}
    result['fills_count'] = len(account['fills'])
    if account['status'] == 'complete':
        result['metrics'] = measure(account['ledger'], btc.date_at(start + btc.spot.DAY), btc.date_at(end))
    else:
        result['margin_event'] = account['margin_event']
        result['last_completed_close'] = account['ledger'][-1]
    return result


def report(results, protocol):
    lines = ['# ETH 与 SOL 全仓滚仓回放', '',
             'ETH 与 SOL 各占一半资金预算。每天 UTC 20:00 收盘确认，两币分别按近 20 个收盘价的位置换档。'
             '上方 20% 取 1.5 倍，中间取 3 倍，下方 20% 取 3.5 倍。周期组合只在 BTC 周期常态启用换档，其余日子持一倍。'
             '例如 ETH 在高位、SOL 在低位，进攻时两腿分别持有组合净值的 0.75 倍和 1.75 倍，总名义为 2.5 倍。', '',
             '每个窗口以 100,000 USDT 独立起算。成交手续费每边 0.05%，滑点每边取 0.05% 或 0.25%，另计历史资金费。'
             '回撤取逐日收盘净值。每四小时将两币在该根的最低标记价同时代入全仓账户，检测权益是否低至总名义的 3%。'
             '两币可能在四小时内的不同时刻见低，触线日期表示保守压力检查首次触发的 UTC 区间。', '']
    for label, cases in results.items():
        left, right = protocol['windows'][label]
        lines += [f'## {left} 至 {right}', '',
                  '| 方案 | 滑点 | 状态 | 累计收益 | 年化 | 最大收盘回撤 | 风险触发区间起点（UTC） |',
                  '|---|---|---|---:|---:|---:|---|']
        for name, human_name in NAMES.items():
            for cost, slip in btc.COSTS.items():
                result = cases[cost][name]
                if result['status'] == 'complete':
                    stats = result['metrics']
                    values = ['完成', f"{stats['return_in_window']:.2%}", f"{stats['cagr']:.2%}",
                              f"{stats['drawdown']:.2%}", '—']
                else:
                    values = ['触线中止', '—', '—', '—', utc_time(result['margin_event']['timestamp'])]
                lines.append('| ' + ' | '.join([human_name, f'{slip:.2%}', *values]) + ' |')
        lines.append('')
    return '\n'.join(lines)


def utc_time(stamp):
    return dt.datetime.fromtimestamp(stamp / 1000, UTC).strftime('%Y-%m-%d %H:%M')


def run(folder):
    market, evidence = inputs.load_market()
    btc_hash = sha(btc.SPOT)
    if btc_hash != json.loads(BTC_REFERENCE.read_bytes())['spot_sha256']:
        raise ValueError('BTC cycle input differs from the frozen reference')
    daily = list(btc.spot.bars(json.loads(btc.SPOT.read_bytes())))
    cycles = signals.cycle(daily)
    window, targets, decisions, first, end = prepare(market, cycles)
    recent = int(dt.datetime.fromisoformat(RECENT).replace(hour=20, tzinfo=UTC).timestamp() * 1000)
    starts = {'full': first}
    if first < recent < end:
        starts['since2024'] = recent
    modules = [Path(__file__), Path(inputs.__file__), Path(book.__file__), Path(signals.__file__),
               *(Path(btc.__file__).with_name(f'aiyuan_btc_cycle_{name}.py')
                 for name in ('perp', 'spot', 'handoff', 'aligned'))]
    protocol = dict(symbols=SYMBOLS, weight_per_leg=WEIGHT, cycle_source='floor_reentry_weight_10pp',
                    close_window=signals.WINDOW, high=signals.HIGH, low=signals.LOW, gears=GEARS,
                    strategies=NAMES, cycle_reference_gears=CYCLE_REFERENCE, defensive_gear=1.,
                    seed_usdt=btc.SEED, fee=btc.FEE, slippage=btc.COSTS, drift=DRIFT,
                    decision='20:00 UTC completed close, fill at following futures open',
                    funding='each settlement on inventory held at that time; opening settlement before orders',
                    risk='same-bar joint mark lows; stop on equity / gross notional <= 3%',
                    maintenance=btc.MAINTENANCE, windows={k: [utc_time(s), utc_time(end)] for k, s in starts.items()},
                    evidence=evidence, btc_spot_sha256=btc_hash, btc_reference_sha256=sha(BTC_REFERENCE),
                    code_sha256={p.name: sha(p) for p in modules})
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    atomic_write(folder / 'decisions.json', canonical(decisions))
    results = {}
    for label, start in starts.items():
        subset = {s: [r for r in window[s] if r[0] >= start] for s in SYMBOLS}
        results[label] = {}
        for cost, slip in btc.COSTS.items():
            cases = {}
            for name, plan in targets.items():
                account = book.replay(subset, plan, slip, seed=btc.SEED, fee=btc.FEE,
                                      maintenance=btc.MAINTENANCE, drift=DRIFT)
                cases[name] = summary(account, start, end)
                atomic_write(folder / f'{label}_{cost}_{name}.json', canonical(account))
            results[label][cost] = cases
    atomic_write(folder / 'results.json', canonical(results))
    atomic_write(folder / 'report.md', report(results, protocol).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
