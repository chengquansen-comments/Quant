"""Wait for BTC stabilization before using the frozen floor allocation."""
import datetime as dt
import json
from pathlib import Path
from statistics import fmean

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_bollinger as bollinger
from . import eth_sol_cycle_roll as prior
from . import eth_sol_hourly_guard as hourly
from . import jm2
from . import jm3
from . import jm3_floor_anchors as anchors
from . import jm3_floor_zscore as zscore


SOURCE = zscore.ROOT / '20261127T020636_015539Z'
ROOT = prior.ROOT.parent / 'jm3_floor_stabilization'
Z40 = 'relative_40_trend_0.3'
LINES = {'jm3': '原均线', Z40: '分位线＋Z-score'}
RULES = {'rise2': '连续两日收涨', 'rebound5': '三日无新低且反弹 5%', 'ma5': '连续两日站上上行五日线',
         'ma20': '收回上行二十日线'}
EARLY_RULES = {'rise1': '单日收涨且无新低', 'jump3': '单日上涨至少 3% 且无新低'}
ALL_RULES = {**RULES, **EARLY_RULES}
BASES = {'jm3': 'JM3 原版', 'q25': '分位线下一倍', Z40: '分位线下直接使用 Z-score'}
CASH = dict.fromkeys(prior.SYMBOLS, 0.)


def rising_average(history, days):
    if len(history) <= days:
        return False
    close = history[-1]
    return close > history[-days - 1] and close > fmean(history[-days:])


def stabilization(tape, floor_days, rule, reset_on_low):
    history, ready, episodes, entries, exits = [], set(), {}, {}, []
    lowest = lowest_close = first = None
    active = False
    calm = up = above5 = 0
    for date, _, close, low, *_ in tape:
        history.append(close)
        day = date.isoformat()
        if day not in floor_days:
            first = None
            continue
        if first is None:
            first = day
            episodes[day] = []
            lowest, lowest_close = low, close
            active = False
            calm = up = above5 = 0
            continue
        if active:
            if reset_on_low and low < lowest:
                exits.append(day)
                active = False
                lowest, lowest_close = low, close
                calm = up = above5 = 0
            else:
                ready.add(day)
            continue
        lowest_close = min(lowest_close, close)
        if low < lowest:
            lowest = low
            calm = up = above5 = 0
            continue
        calm += 1
        rising = close > history[-2]
        up = up + 1 if rising else 0
        above5 = above5 + 1 if rising_average(history, 5) else 0
        match rule:
            case 'rise1':
                confirmed = rising
            case 'jump3':
                confirmed = close / history[-2] >= 1.03
            case 'rise2':
                confirmed = up >= 2
            case 'rebound5':
                confirmed = calm >= 3 and rising and close / lowest_close >= 1.05
            case 'ma5':
                confirmed = above5 >= 2
            case 'ma20':
                confirmed = rising_average(history, 20)
            case _:
                raise ValueError(f'Unknown stabilization rule: {rule}')
        if confirmed:
            active = True
            ready.add(day)
            episodes[first].append(day)
            entries[day] = dict(floor_start=first, low=lowest, lowest_close=lowest_close, close=close)
    return ready, dict(episodes=episodes, entries=entries, exits=exits)


def wait_plan(base, floor_days, ready):
    return {day: CASH if day in floor_days and day not in ready else weights for day, weights in base.items()}


def label(base, rule, reset):
    exit_rule = '破低重等' if reset else '确认后持有'
    return f'{LINES[base]}，{ALL_RULES[rule]}，{exit_rule}'


def report(protocol, result, names):
    lines = ['# JM3 保底线下等待企稳的仓位回测', '',
             '连续保底的首日即进入现金观察。随后用已完成 BTC 日线确认，不创新低才允许入场。'
             '确认后按该线原仓位，另比较破等待低点后重新观察。', '',
             '首轮后只在分位线 Z-score 体系补测单日收涨或至少上涨 3%。保底首日仍为空仓。'
             '补测属于同一已见历史。', '',
             '表中年度收益、Calmar 和回撤使用从头独立起算的窗口。'
             '以 2024 年前对各自直接持仓基准的双成本最小 Calmar 增量排序。后段属于已看历史。', '',
             '| 方案 | 训练最小 Calmar 增量 | 全期 Calmar 主／压力 | 2024 年起 Calmar 主／压力 |',
             '|---|---:|---:|---:|']
    evaluation, ranks = result['evaluation'], result['training_gains']
    order = [*BASES, *(n for n in sorted(ranks, key=lambda k: -ranks[k])),
             *(n for n in names if n not in BASES and n not in ranks)]
    for name in order:
        scores = ['／'.join(f'{m["calmar"]:.3f}' if m else '触线' for m in
                            (evaluation[w][c][name].get('metrics') for c in ('main', 'stress'))) for w in evaluation]
        improvement = f'{ranks[name]:+.3f}' if name in ranks else '—'
        lines.append('| ' + ' | '.join([names[name], improvement, *scores]) + ' |')
    for w, costs in evaluation.items():
        start, end = protocol['windows'][w]
        lines.extend(['', f'## {start} 至 {end} UTC', '',
                      '| 方案 | 每边滑点 | 年化 | 最大回撤 | 夏普率 | 空仓等待日 | 确认次数 | 破低重置 |',
                      '|---|---:|---:|---:|---:|---:|---:|---:|'])
        for c, cases in costs.items():
            for name in order:
                row = cases[name]
                m = row.get('metrics')
                values = [f'{m["cagr"]:.2%}', f'{m["drawdown"]:.2%}', f'{m["sharpe"]:.3f}'] if m else [
                    f'触线中止（{prior.utc_time(row["margin_event"]["timestamp"])}）', '—', '—']
                lines.append('| ' + ' | '.join([names[name], f'{protocol["slippage"][c]:.2%}', *values,
                     *(str(row[k]) for k in ('wait_days', 'confirmations', 'resets'))]) + ' |')
    return '\n'.join(lines) + '\n'


def run(folder):
    frozen = jm3.verify_replay()
    if canonical(frozen) != jm3.REGISTRATION.read_bytes():
        raise ValueError('JM3 registration differs from its frozen replay')
    source = json.loads((SOURCE / 'protocol.json').read_bytes())
    saved = json.loads((SOURCE / 'target_weights.json').read_bytes())
    code = source['code_sha256']
    if any(prior.sha(Path(__file__).with_name(name)) != digest for name, digest in code.items()):
        raise ValueError('Frozen source code differs')
    spot_path = prior.btc.SPOT
    if prior.sha(spot_path) != source['btc_spot_sha256']:
        raise ValueError('Frozen BTC tape differs')
    tape = list(anchors.tape(json.loads(spot_path.read_bytes())))
    levels = anchors.levels(tape)
    states = {key: anchors.cycle_with_line(tape, levels[src])
              for key, src in (('jm3', 'original'), (Z40, 'quantile_25'))}
    floor_days = {key: {d for d in saved[key] if cycle[d]['reason'] == 'floor'} for key, cycle in states.items()}
    plans = {name: saved[name] for name in BASES}
    names, parents, decisions = dict(BASES), {}, {}
    for base in LINES:
        rules = (*RULES, *EARLY_RULES) if base == Z40 else tuple(RULES)
        for rule in rules:
            for reset in (False, True):
                name = f'{base}_{rule}_{"reset" if reset else "hold"}'
                ready, stages = stabilization(tape, floor_days[base], rule, reset)
                names[name], parents[name], decisions[name] = label(base, rule, reset), base, stages
                plans[name] = wait_plan(saved[base], floor_days[base], ready)
    four, funding = prior.inputs.load_market()
    market, hashes, _ = hourly.inputs.load_markets(four)
    if hashes != source['hourly_input_sha256'] or funding != source['funding_input_sha256']:
        raise ValueError('Hour and funding source differs from the frozen run')
    cutoff = source['windows']['since2024'][0][:10]
    protocol = {k: source[k] for k in ('windows', 'seed_usdt', 'fee', 'slippage', 'maintenance', 'drift',
                                       'btc_spot_sha256', 'funding_input_sha256', 'hourly_input_sha256')}
    protocol.update(source_zscore_run=SOURCE.name, jm3_registration_sha256=prior.sha(jm3.REGISTRATION),
                    source_evidence={name: prior.sha(SOURCE / name) for name in (
                        'protocol.json', 'target_weights.json', 'results.json')},
                    code_sha256={**code, Path(__file__).name: prior.sha(__file__)},
                    rules=ALL_RULES, cases=names, parents=parents, training_end=cutoff,
                    floor_day_counts={k: len(v) for k, v in floor_days.items()})
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    atomic_write(folder / 'targets.json', canonical(plans))
    atomic_write(folder / 'stabilization_events.json', canonical(decisions))
    daily_anchors = hourly.daily_anchors(four)
    results, training = {}, {c: {} for c in protocol['slippage']}
    for w, (left, right) in protocol['windows'].items():
        start, end = map(bollinger.to_stamp, (left, right))
        rows = {s: [r for r in bars if start <= r[0] < end] for s, bars in market.items()}
        results[w] = {}
        for c, slip in protocol['slippage'].items():
            cases = results[w][c] = {}
            for name, plan in plans.items():
                account, _ = hourly.book.replay(
                    rows, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                    maintenance=protocol['maintenance'], drift=protocol['drift'],
                    drop=jm2.PARAMETERS['joint_minimum_hourly_drop'], **daily_anchors)
                data = canonical(account)
                filename = f'{w}_{c}_{name}.json'
                if name in BASES and data != (SOURCE / filename).read_bytes():
                    raise ValueError(f'Source account did not reproduce: {filename}')
                summary = hourly.four_hour.risk_metrics(account, start, end)
                summary.update(wait_days=0, confirmations=0, resets=0)
                if name in parents:
                    period = {d for d in floor_days[parents[name]] if left[:10] <= d < right[:10]}
                    summary.update(wait_days=sum(not any(plan[d].values()) for d in period),
                                   confirmations=sum(d in period for d in decisions[name]['entries']),
                                   resets=sum(d in period for d in decisions[name]['exits']))
                cases[name] = summary
                ledger = account['ledger']
                if w == 'full':
                    first = prior.btc.date_at(start + prior.book.DAY)
                    training[c][name] = prior.measure(ledger, first, cutoff) if ledger[-1]['date'] >= cutoff else None
                atomic_write(folder / filename, data)
    gains = {n: min(training[c][n]['calmar'] - training[c][b]['calmar'] for c in training)
             for n, b in parents.items() if all(training[c][n] is not None for c in training)}
    result = dict(evaluation=results, training=training, training_gains=gains)
    atomic_write(folder / 'results.json', canonical(result))
    atomic_write(folder / 'report.md', report(protocol, result, names).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
