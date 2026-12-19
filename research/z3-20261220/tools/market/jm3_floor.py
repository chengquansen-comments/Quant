"""Lower the BTC floor inside JM3's frozen cycle state machine."""
import datetime as dt
import json
import math
from pathlib import Path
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


ROOT = prior.ROOT.parent / 'jm3_floor'
MULTIPLIERS = (1., .975, .95, .925, .90, .875, .85, .80, 0.)
SCALED = {f'floor_{x:g}': x for x in MULTIPLIERS}
STAGED = {'stage_0.9': .9, 'stage_0.875': .875}
NAMES = {**{name: ('JM3 原线' if x == 1 else f'原线的 {x:.1%}' if x else '关闭保底')
            for name, x in SCALED.items()},
         **{name: f'浅保底半倍，低于 {x:.1%} 恢复一倍' for name, x in STAGED.items()}}
FLOOR_FORMULA = 'fmean(floor_prices[-1400:]) if len(floor_prices) >= 1400 else None'


def compile_cycle(multiplier):
    if not 0 <= multiplier <= 1:
        raise ValueError('Floor multiplier must be between zero and one')
    builder = handoff.decision_variant

    def scale_floor(function, before, revised):
        if revised.count(FLOOR_FORMULA) != 1:
            raise ValueError('Archived floor calculation has changed')
        formula = ('floor_multiplier * fmean(floor_prices[-1400:]) '
                   'if floor_multiplier and len(floor_prices) >= 1400 else None')
        return handoff.local_variant(function, before, revised.replace(FLOOR_FORMULA, formula),
                                     extra={'floor_multiplier': multiplier})

    # Apply the single change where the frozen research builder emits its floor.
    build = FunctionType(builder.__code__, {**builder.__globals__, 'local_variant': scale_floor})
    return build(*handoff.CASES['floor_reentry_weight_10pp'])


def cycle_for(daily, multiplier):
    quotes = {day.isoformat(): (opening, max(opening, close), min(opening, close), close)
              for day, opening, close in daily}
    return compile_cycle(multiplier)(quotes, {})


def make_plan(cycle, dates, boll, ret):
    states = {d: {'cycle': cycle[d]['target']} for d in dates}
    reference = {d: dict.fromkeys(prior.SYMBOLS, prior.WEIGHT * prior.CYCLE_REFERENCE[cycle[d]['target']])
                 for d in dates}
    params = jm1.PARAMETERS
    signals = bollinger.make_targets(states, reference, boll, params['entry_stddevs'],
                                     params['confirmation'], params['sizing'])
    return drawdown.target_plan(signals, ret, (drawdown.SOL,), False,
                                jm3.PARAMETERS['retreat_above_atr_multiple'])


def staged_plan(plan, states, closes, deeper):
    return {d: dict.fromkeys(prior.SYMBOLS, prior.WEIGHT / 2)
            if states[d]['reason'] == 'floor' and closes[d] >= deeper * states[d]['floor'] else weights
            for d, weights in plan.items()}


def floor_episodes(states, dates):
    episodes, current, previous = {}, None, None
    for day in dates:
        if states[day]['reason'] != 'floor':
            current, previous = None, None
            continue
        date = dt.date.fromisoformat(day)
        if current is None or (date - previous).days != 1:
            current = []
            episodes[day] = current
        current.append(day)
        previous = date
    return episodes


def floor_changes(old_plan, plan, floor_days, old_ledger, first, last):
    skipped = {d for d in floor_days if first <= d < last and not any(plan[d].values())
               and any(old_plan[d].values())}
    logged = [math.log(b['nav'] / a['nav']) for a, b in zip(old_ledger, old_ledger[1:]) if a['date'] in skipped]
    return dict(floor_days_skipped=len(skipped), losing_days=sum(x < 0 for x in logged),
                positive_days=sum(x > 0 for x in logged),
                compounded_gain_days=math.expm1(math.fsum(x for x in logged if x > 0)),
                compounded_loss_days=math.expm1(math.fsum(x for x in logged if x < 0)),
                compounded_missed_days=math.expm1(math.fsum(logged)))


def report(protocol, results, training, impacts):
    lines = ['# JM3 熊市保底线敏感性', '',
             '用同一条 BTC 1,400 日收盘均线乘各档系数。熊市跌破相应档进入一倍保底。'
             '保底与深坑交接仍使用原状态规则。关闭保底时深坑反弹仍可进场。', '',
             '补测分档仓位沿用原保底状态。跌破原线后先持总名义半倍，跌破原线的 90% 或 87.5% 才持一倍。'
             '补测使用同一已看历史。', '',
             '训练排名取两种成本中相对 JM3 的最小 Calmar 增量，训练截至 2024 年初。'
             '全期和 2024 年起窗口独立起算。后段属于已看历史。', '',
             '| 保底线 | 训练 Calmar 增量 主／压力 |',
             '|---|---:|']
    for name in NAMES:
        gains = ['—' if training[c][name] is None else
                 f'{training[c][name]["calmar"] - training[c]["floor_1"]["calmar"]:+.3f}'
                 for c in ('main', 'stress')]
        lines.append(f'| {NAMES[name]} | ' + '／'.join(gains) + ' |')
    for label, costs in results.items():
        left, right = protocol['windows'][label]
        lines.extend(['', f'## {left} 至 {right} UTC', '',
                      '| 保底线 | 每边滑点 | 年化 | 最大回撤 | Calmar | 夏普率 | 保底天数 | 改为空仓的日数 | 改半倍 |',
                      '|---|---:|---:|---:|---:|---:|---:|---:|---:|'])
        for cost, cases in costs.items():
            for name, case in cases.items():
                m = case.get('metrics')
                if m is None:
                    hit = prior.utc_time(case['margin_event']['timestamp'])
                    values = [f'触线中止（{hit}）', '—', '—', '—']
                else:
                    values = [f'{m["cagr"]:.2%}', f'{m["drawdown"]:.2%}', f'{m["calmar"]:.3f}', f'{m["sharpe"]:.3f}']
                row = [NAMES[name], f'{protocol["slippage"][cost]:.2%}', *values,
                       str(case['floor_days']), str(case['floor_days_skipped']), str(case['shallow_half_days'])]
                lines.append('| ' + ' | '.join(row) + ' |')
    longest = protocol['longest_floor_episode']
    lines.extend(['', f'## 最长原保底阶段 {longest[0]} 至 {longest[-1]}',
                  '', '| 保底线 | 区间累计收益 主／压力 | 被过滤的上涨日连乘 主成本 | 被过滤的下跌日连乘 主成本 |',
                  '|---|---:|---:|---:|'])
    for name in NAMES:
        records = {c: impacts[name][c][longest[0]] for c in ('main', 'stress')}
        growth = '／'.join('—' if records[c]['interval_return'] is None else
                          f'{records[c]["interval_return"]:.2%}' for c in ('main', 'stress'))
        up = records['main']['compounded_gain_days']
        down = records['main']['compounded_loss_days']
        lines.append(f'| {NAMES[name]} | {growth} | {up:.2%} | {down:.2%} |')
    lines.append('')
    return '\n'.join(lines) + '\n'


def run(folder):
    frozen = jm3.verify_replay()
    if canonical(frozen) != jm3.REGISTRATION.read_bytes():
        raise ValueError('JM3 registration differs from its source')
    source = json.loads((jm3.SOURCE / 'protocol.json').read_bytes())
    saved = json.loads((jm3.SOURCE / 'targets.json').read_bytes())[jm3.CASE]
    four, funding = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != source['hourly_input_sha256'] or funding != source['funding_input_sha256']:
        raise ValueError('Market input differs from JM3')
    snapshot = json.loads(prior.btc.SPOT.read_bytes())
    cycle_source = json.loads((jm1.SOURCE / 'protocol.json').read_bytes())
    if prior.sha(prior.btc.SPOT) != cycle_source['btc_spot_sha256']:
        raise ValueError('BTC input differs from the frozen cycle source')
    daily = list(prior.btc.spot.bars(snapshot))
    raw = prior.signals.cycle(daily)
    cycles = {name: cycle_for(daily, multiplier) for name, multiplier in SCALED.items()}
    if cycles['floor_1'] != raw:
        raise ValueError('Floor multiplier 1 fails to reproduce JM3 cycle')
    cut = source['windows']['since2024'][0][:10]
    prefix = [row for row in daily if row[0].isoformat() < cut]
    for name, multiplier in SCALED.items():
        expected = {d: row for d, row in cycles[name].items() if d < cut}
        if cycle_for(prefix, multiplier) != expected:
            raise ValueError(f'BTC state changed with appended data: {name}')
    bars = {s: list(bollinger.daily_bars(s, rows)) for s, rows in four.items()}
    features = {s: bollinger.features(rows, jm1.PARAMETERS['bollinger_days']) for s, rows in bars.items()}
    ret = {s: drawdown.daily_features(rows) for s, rows in bars.items()}
    plans = {name: make_plan(cycle, saved.keys(), features, ret) for name, cycle in cycles.items()}
    if plans['floor_1'] != saved:
        raise ValueError('JM3 target plan fails to reproduce')
    closes = {day.isoformat(): close for day, _, close in daily}
    for name, depth in STAGED.items():
        plans[name] = staged_plan(saved, raw, closes, depth)
        cycles[name] = raw
    episodes = floor_episodes(raw, saved.keys())
    floor_days = {d for group in episodes.values() for d in group}
    anchors = hourly.daily_anchors(four)
    protocol = {k: source[k] for k in ('windows', 'seed_usdt', 'fee', 'slippage', 'drift', 'maintenance')}
    protocol.update(jm3_registration_sha256=prior.sha(jm3.REGISTRATION), jm3_evidence=frozen['evidence'],
                    btc_spot_sha256=prior.sha(prior.btc.SPOT), funding_input_sha256=funding,
                    hourly_input_sha256=hashes, multipliers=SCALED, half_exposure_stages=STAGED,
                    episodes=episodes, longest_floor_episode=max(episodes.values(), key=len), training_end=cut,
                    code_sha256={**frozen['code_sha256'], Path(__file__).name: prior.sha(__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    atomic_write(folder / 'targets.json', canonical(plans))
    atomic_write(folder / 'btc_states.json', canonical(cycles))

    results, training = {}, {cost: {} for cost in protocol['slippage']}
    impacts = {name: {cost: {} for cost in protocol['slippage']} for name in NAMES}
    for label, (left, right) in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, (left, right))
        window = {s: [r for r in rows if start <= r[0] < end] for s, rows in market.items()}
        results[label] = {}
        for cost, slip in protocol['slippage'].items():
            cases = results[label][cost] = {}
            for name, plan in plans.items():
                account, alerts = hourly.book.replay(
                    window, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                    maintenance=protocol['maintenance'], drift=protocol['drift'],
                    drop=jm2.PARAMETERS['joint_minimum_hourly_drop'], **anchors)
                evidence = canonical(account)
                if name == 'floor_1':
                    if evidence != (jm3.SOURCE / f'{label}_{cost}_{jm3.CASE}.json').read_bytes():
                        raise ValueError(f'JM3 reference ledger differs in {label}/{cost}')
                    baseline_ledger = account['ledger']
                stats = hourly.four_hour.risk_metrics(account, start, end)
                stats.update(floor_changes(saved, plan, floor_days, baseline_ledger, left[:10], right[:10]))
                stats['floor_days'] = sum(left[:10] <= d < right[:10] and cycles[name][d]['reason'] == 'floor'
                                          for d in plan)
                stats['shallow_half_days'] = sum(left[:10] <= d < right[:10] and sum(plan[d].values()) == .5
                                                 for d in floor_days)
                stats['hourly_alert_count'] = len(alerts['alerts'])
                cases[name] = stats
                atomic_write(folder / f'{label}_{cost}_{name}.json', evidence)
                if label == 'full':
                    first_close = prior.btc.date_at(start + prior.book.DAY)
                    complete_through = account['ledger'][-1]['date']
                    training[cost][name] = (prior.measure(account['ledger'], first_close, cut)
                                            if complete_through >= cut else None)
                    for first, dates in episodes.items():
                        last = (dt.date.fromisoformat(dates[-1]) + dt.timedelta(days=1)).isoformat()
                        change = floor_changes(saved, plan, dates, baseline_ledger, first, last)
                        change['interval_return'] = (drawdown.fixed_interval(
                            account['ledger'], first, last)['return_in_interval'] if complete_through >= last else None)
                        impacts[name][cost][first] = change
    gains = {name: min(training[c][name]['calmar'] - training[c]['floor_1']['calmar'] for c in training)
             for name in NAMES if all(training[c][name] is not None for c in training)}
    rank = sorted(gains, key=lambda s: (-gains[s], s))
    atomic_write(folder / 'results.json', canonical(dict(evaluation=results, training=training,
        min_training_deltas=gains, training_order=rank, by_floor_episode=impacts)))
    atomic_write(folder / 'report.md', report(protocol, results, training, impacts).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
