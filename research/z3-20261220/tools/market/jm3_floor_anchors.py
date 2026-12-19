"""Compare different BTC support definitions inside the frozen JM3 cycle."""
import datetime as dt
import json
import math
from pathlib import Path
from statistics import fmean, median
from types import FunctionType

from tools.data_center.storage import UTC, atomic_write, canonical
from . import aiyuan_btc_cycle_handoff as handoff
from . import eth_sol_bollinger as bollinger
from . import eth_sol_cycle_roll as prior
from . import eth_sol_hourly_guard as hourly
from . import jm1
from . import jm2
from . import jm2_drawdown as drawdown
from . import jm3
from . import jm3_floor as floor


ROOT = prior.ROOT.parent / 'jm3_floor_anchors'
SOURCE = floor.ROOT / '20261127T013348_754898Z'
WARMUP, WEEK_COUNT, PIVOT_LEFT, PIVOT_RIGHT = 1400, 200, 8, 2
NAMES = {'original': 'JM3 原线', 'weekly_200': '200 周周收盘均线',
         'median_1400': '1,400 日收盘中位数',
         'quantile_25': '730 日收盘 25% 分位', 'quantile_35': '730 日收盘 35% 分位',
         'vwap_730': '730 日成交加权价', 'vwap_1400': '1,400 日成交加权价',
         'weekly_pivot': '已确认周低点'}


def tape(snapshot):
    for (day, opening, close), row in zip(prior.btc.spot.bars(snapshot), snapshot['klines'], strict=True):
        quantity, amount = float(row[5]), float(row[7])
        if not all(math.isfinite(x) and x > 0 for x in (quantity, amount)):
            raise ValueError(f'Invalid BTC trade volumes at {day}')
        yield day, opening, close, float(row[3]), quantity, amount


def quantile(sorted_values, probability):
    index = (len(sorted_values) - 1) * probability
    low = int(index)
    weight = index - low
    return sorted_values[low] * (1 - weight) + sorted_values[low + 1] * weight


def levels(daily):
    closes, quantities, amounts, week = [], [], [], []
    weekly_closes, weekly_lows = [], []
    pivot = None
    lines = {name: {} for name in NAMES}
    for day, _, close, low, quantity, amount in daily:
        closes.append(close)
        quantities.append(quantity)
        amounts.append(amount)
        week.append(low)
        if day.weekday() == 6:
            if len(week) == 7:
                weekly_closes.append(close)
                weekly_lows.append(min(week))
                width = PIVOT_LEFT + PIVOT_RIGHT + 1
                if len(weekly_lows) >= width:
                    window = weekly_lows[-width:]
                    center = window[PIVOT_LEFT]
                    if center < min(window[:PIVOT_LEFT] + window[PIVOT_LEFT + 1:]):
                        pivot = center
            week.clear()
        if len(closes) < WARMUP:
            continue
        date = day.isoformat()
        sample = sorted(closes[-730:])
        values = {
            'original': fmean(closes[-WARMUP:]),
            'weekly_200': fmean(weekly_closes[-WEEK_COUNT:]) if len(weekly_closes) >= WEEK_COUNT else None,
            'median_1400': median(closes[-WARMUP:]),
            'quantile_25': quantile(sample, .25),
            'quantile_35': quantile(sample, .35),
            'vwap_730': math.fsum(amounts[-730:]) / math.fsum(quantities[-730:]),
            'vwap_1400': math.fsum(amounts[-WARMUP:]) / math.fsum(quantities[-WARMUP:]),
            'weekly_pivot': pivot,
        }
        for name, line in values.items():
            if line is not None:
                lines[name][date] = line
    return lines


def cycle_with_line(daily, line):
    factory = handoff.decision_variant

    def substitute(function, before, revised):
        if revised.count(floor.FLOOR_FORMULA) != 1:
            raise ValueError('Archived floor expression differs from expected source')
        revised = revised.replace(floor.FLOOR_FORMULA, 'floor_by_date.get(day)')
        return handoff.local_variant(function, before, revised, extra={'floor_by_date': line})

    builder = FunctionType(factory.__code__, {**factory.__globals__, 'local_variant': substitute})
    decision = builder(*handoff.CASES['floor_reentry_weight_10pp'])
    return decision({day.isoformat(): (opening, max(opening, close), low, close)
                     for day, opening, close, low, _, _ in daily}, {})


def report(protocol, results, training, episodes):
    lines = ['# JM3 BTC 保底线定义对照', '',
             '所有定义使用共同的 1,400 日预热门槛。周线以 UTC 20:00 的周日结束。'
             '周低点确认等待之后两周走完。成交加权价为币安现货累计成交额除以 BTC 成交量。'
             '候选线参与原保底和深坑的交接。', '',
             '训练截至 2024 年初，排序按两种成本较弱的 Calmar 增量。2024 年起从头起算，属于已见历史。', '',
             '| 方式 | 全期 Calmar 主／压力 | 2024 起 Calmar 主／压力 | 训练 Calmar 增量 主／压力 |',
             '|---|---:|---:|---:|']
    for name, title in NAMES.items():
        observations = []
        for window in results:
            values = [results[window][c][name].get('metrics') for c in ('main', 'stress')]
            observations.append('／'.join(f'{m["calmar"]:.3f}' if m else '触线' for m in values))
        delta = ['—' if training[c][name] is None else
                 f'{training[c][name]["calmar"] - training[c]["original"]["calmar"]:+.3f}'
                 for c in ('main', 'stress')]
        lines.append('| ' + ' | '.join([title, *observations, '／'.join(delta)]) + ' |')
    for window, costs in results.items():
        left, right = protocol['windows'][window]
        lines.extend(['', f'## {left} 至 {right} UTC', '',
                      '| 方案 | 每边滑点 | 年化 | 最大回撤 | 夏普率 | 保底日 | 跳过原保底日 | 新增保底日 |',
                      '|---|---:|---:|---:|---:|---:|---:|---:|'])
        for c, cases in costs.items():
            for name, row in cases.items():
                m = row.get('metrics')
                stats = [f'{m["cagr"]:.2%}', f'{m["drawdown"]:.2%}', f'{m["sharpe"]:.3f}'] if m else [
                    f'触线中止（{prior.utc_time(row["margin_event"]["timestamp"])}）', '—', '—']
                fields = [NAMES[name], f'{protocol["slippage"][c]:.2%}', *stats,
                          *(str(row[k]) for k in ('floor_days', 'floor_days_skipped', 'added_floor_days'))]
                lines.append('| ' + ' | '.join(fields) + ' |')
    left, right = protocol['longest_original_floor']
    lines.extend(['', f'## 原版最长保底阶段 {left} 至 {right} UTC', '',
                  '| 方案 | 累计收益 主／压力 |',
                  '|---|---:|'])
    for name in NAMES:
        values = [episodes[c][name] for c in ('main', 'stress')]
        lines.append(f'| {NAMES[name]} | ' + '／'.join(f'{v:.2%}' if v is not None else '—' for v in values) + ' |')
    return '\n'.join(lines) + '\n'


def run(folder):
    registered = jm3.verify_replay()
    if canonical(registered) != jm3.REGISTRATION.read_bytes():
        raise ValueError('JM3 registration differs from its replay')
    source = json.loads((SOURCE / 'protocol.json').read_bytes())
    base = json.loads((jm3.SOURCE / 'targets.json').read_bytes())[jm3.CASE]
    spot_path = prior.btc.SPOT
    if prior.sha(spot_path) != source['btc_spot_sha256']:
        raise ValueError('BTC signal source changed')
    four, funding = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != source['hourly_input_sha256'] or funding != source['funding_input_sha256']:
        raise ValueError('Market evidence differs from the earlier floor study')
    daily = list(tape(json.loads(spot_path.read_bytes())))
    lines = levels(daily)
    original = prior.signals.cycle([(d, o, c) for d, o, c, *_ in daily])
    cycles = {name: cycle_with_line(daily, line) for name, line in lines.items()}
    if cycles['original'] != original:
        raise ValueError('Original BTC cycle does not reproduce')
    cutoff = source['windows']['since2024'][0][:10]
    prefix = [row for row in daily if row[0].isoformat() < cutoff]
    short_lines = levels(prefix)
    for name, line in short_lines.items():
        if line != {d: value for d, value in lines[name].items() if d < cutoff}:
            raise ValueError(f'Line changed when appending later observations: {name}')
        if cycle_with_line(prefix, line) != {d: state for d, state in cycles[name].items() if d < cutoff}:
            raise ValueError(f'Cycle changed when appending later prices: {name}')
    alt_daily = {s: list(bollinger.daily_bars(s, rows)) for s, rows in four.items()}
    values = {s: bollinger.features(rows, jm1.PARAMETERS['bollinger_days']) for s, rows in alt_daily.items()}
    retreat = {s: drawdown.daily_features(rows) for s, rows in alt_daily.items()}
    plans = {name: floor.make_plan(state, base.keys(), values, retreat) for name, state in cycles.items()}
    if plans['original'] != base:
        raise ValueError('Original JM3 daily weights differ from frozen source')
    anchors = hourly.daily_anchors(four)
    floor_groups = floor.floor_episodes(original, base)
    floor_days = {d for dates in floor_groups.values() for d in dates}
    longest = max(floor_groups.values(), key=len)
    episode_left, episode_right = longest[0], (dt.date.fromisoformat(longest[-1]) + dt.timedelta(days=1)).isoformat()
    protocol = {k: source[k] for k in ('windows', 'seed_usdt', 'fee', 'slippage', 'maintenance', 'drift',
                                        'btc_spot_sha256', 'hourly_input_sha256', 'funding_input_sha256')}
    protocol.update(jm3_registration_sha256=prior.sha(jm3.REGISTRATION),
                    source_floor_protocol_sha256=prior.sha(SOURCE / 'protocol.json'),
                    code_sha256={**source['code_sha256'], Path(__file__).name: prior.sha(__file__)},
                    parameters=dict(common_warmup=WARMUP, weekly_mean=WEEK_COUNT, pivot_left=PIVOT_LEFT,
                                    pivot_confirmation=PIVOT_RIGHT, quantile_days=730, quantiles=[.25, .35],
                                    vwap_days=[730, WARMUP]), longest_original_floor=(episode_left, episode_right),
                    training_end=cutoff, candidates=NAMES)
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    atomic_write(folder / 'levels.json', canonical(lines))
    atomic_write(folder / 'btc_states.json', canonical(cycles))
    atomic_write(folder / 'targets.json', canonical(plans))
    results = {}
    training = {c: {} for c in protocol['slippage']}
    episodes = {c: {} for c in protocol['slippage']}
    for window, (left, right) in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, (left, right))
        rows = {s: [r for r in bars if start <= r[0] < end] for s, bars in market.items()}
        results[window] = {}
        for c, slip in protocol['slippage'].items():
            cases = results[window][c] = {}
            for name, plan in plans.items():
                account, _ = hourly.book.replay(
                    rows, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                    maintenance=protocol['maintenance'], drift=protocol['drift'],
                    drop=jm2.PARAMETERS['joint_minimum_hourly_drop'], **anchors)
                book = canonical(account)
                if name == 'original':
                    if book != (jm3.SOURCE / f'{window}_{c}_{jm3.CASE}.json').read_bytes():
                        raise ValueError(f'Original JM3 book differs in {window}/{c}')
                    baseline = account['ledger']
                stats = hourly.four_hour.risk_metrics(account, start, end)
                stats.update(floor.floor_changes(base, plan, floor_days, baseline, left[:10], right[:10]))
                active = {d for d in plan if left[:10] <= d < right[:10] and cycles[name][d]['reason'] == 'floor'}
                stats.update(floor_days=len(active), added_floor_days=len(active - floor_days))
                cases[name] = stats
                if window == 'full':
                    ledger = account['ledger']
                    first_close = prior.btc.date_at(start + prior.book.DAY)
                    training[c][name] = prior.measure(ledger, first_close, cutoff) if ledger[-1]['date'] >= cutoff else None
                    episodes[c][name] = (drawdown.fixed_interval(ledger, episode_left, episode_right)['return_in_interval']
                                         if ledger[-1]['date'] >= episode_right else None)
                atomic_write(folder / f'{window}_{c}_{name}.json', book)
    gains = {name: min(training[c][name]['calmar'] - training[c]['original']['calmar'] for c in training)
             for name in NAMES if all(training[c][name] is not None for c in training)}
    rank = sorted(gains, key=lambda name: (-gains[name], name))
    atomic_write(folder / 'results.json', canonical(dict(evaluation=results, training=training, training_rank=rank,
        min_training_deltas=gains, original_floor_episode=episodes)))
    atomic_write(folder / 'report.md', report(protocol, results, training, episodes).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
