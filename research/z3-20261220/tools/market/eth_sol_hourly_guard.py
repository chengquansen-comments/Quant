"""Replay JM1 with hourly protection and compare matching daily account windows."""
import datetime as dt
import json
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_hourly_inputs as inputs
from . import eth_sol_hourly_book as book
from . import eth_sol_leverage_guard as four_hour
from . import jm1


prior = four_hour.prior
ROOT = prior.ROOT.parent / 'eth_sol_hourly_guard'
SOURCE = four_hour.ROOT / '20261126T223703_432177Z'
NAMES = {'jm1': 'JM1 原版', 'shock_4h': '四小时双跌 5%', 'gross_4h': '四小时杠杆超标',
         'shock_1h_25': '一小时双跌 2.5%', 'shock_1h_5': '一小时双跌 5%',
         'gross_1h': '一小时杠杆超标'}
HOURLY = {'jm1': (None, False), 'shock_1h_25': (.025, False), 'shock_1h_5': (.05, False),
          'gross_1h': (None, True)}
CONTROL = {'shock_4h': 'shock', 'gross_4h': 'gross'}
EVENT_OPEN = four_hour.CRASH_OPEN
EVENT_END = four_hour.CRASH_OPEN + book.DAY
AUDIT_START = EVENT_OPEN - book.DAY
AUDIT_END = four_hour.CRASH_STOP


def daily_anchors(four):
    opens, closes = {}, {}
    for s, rows in four.items():
        for row in rows:
            stamp = row[0]
            if stamp % book.DAY == book.OFFSET:
                opens.setdefault(stamp, {})[s] = row[1]
            end = stamp + four_hour.book.STEP
            if end % book.DAY == book.OFFSET:
                closes.setdefault(end, {})[s] = row[5]
    return dict(daily_trade_opens=opens, daily_mark_closes=closes)


def event_metrics(diag, step):
    bars = {r['timestamp']: r for r in diag['audit']}
    opening = bars[EVENT_OPEN]['opening']['equity']
    close = bars[EVENT_END - step]['closing']['equity']
    following = bars[AUDIT_END - step]['closing']['equity']
    sales = [a for a in diag['alerts'] if a['fills'] and AUDIT_START <= a['execution_timestamp'] < EVENT_END]
    before = [a for a in sales if a['execution_timestamp'] < EVENT_OPEN]
    same_day = [a for a in sales if a['execution_timestamp'] >= EVENT_OPEN]
    first = same_day[0] if same_day else None
    result = dict(opening_leverage=bars[EVENT_OPEN]['after_fill']['gross_leverage'],
                  crash_return=close / opening - 1, next_return=following / close - 1,
                  last_prior_reduction=before[-1] if before else None, first_reduction=first)
    if first:
        equity = first['before']['equity']
        result.update(before_reduction=equity / opening - 1, after_reduction=close / equity - 1)
    return result


def same_daily_book(account, frozen):
    return {k: v for k, v in account.items() if k != 'lowest_margin_ratio'} == {
        k: v for k, v in frozen.items() if k != 'lowest_margin_ratio'}


def report(protocol, results, native, crash):
    lines = ['# JM1 一小时急跌保护与四小时对照', '',
             '在双腿日线均计划三倍时，用完成的 1 小时标记线判断。'
             '两币同一小时分别下跌至少 2.5% 或 5% 时，按下一小时合约开盘减仓。'
             '实际杠杆超标版以小时收盘实际总杠杆超过 3.5 倍为触发条件。'
             '盘内只减至最多 2.2 倍，新触发延长保护，到至少 24 小时后的日调仓点恢复。', '',
             '主对照保留原日调仓成交价和日终估值，盘内信号和盘内成交用原生小时线。'
             '两种周期的 3% 保证金压力线分别使用各自周期的标记低点。'
             '另用原生小时线的日成交价和估值重跑，检查数据差异影响。', '']
    for label, scenarios in results.items():
        start, end = protocol['windows'][label]
        lines.extend([f'## {start} 至 {end} UTC', '',
                      '| 方案 | 每边滑点 | 年化 | 最大回撤 | Calmar | 夏普率 | 最差单日 | 盘内／日调仓触发成交次数 |',
                      '|---|---:|---:|---:|---:|---:|---:|---:|'])
        for cost, cases in scenarios.items():
            for name, result in cases.items():
                risk = result.get('metrics')
                if risk is None:
                    hit = prior.utc_time(result['margin_event']['timestamp'])
                    values = [f'触线中止（{hit}）', '—', '—', '—', '—']
                else:
                    values = [f'{risk["cagr"]:.2%}', f'{risk["drawdown"]:.2%}', f'{risk["calmar"]:.3f}',
                              f'{risk["sharpe"]:.3f}', f'{risk["worst_daily_return"]:.2%}']
                lines.append('| ' + ' | '.join([NAMES[name], f'{protocol["slippage"][cost]:.2%}', *values,
                                                f'{result["intraday_reductions"]}／{result["daily_guard_fills"]}']) + ' |')
        lines.append('')
    lines.extend(['## 2021 年 1 月 11 日急跌 · 主成本', '',
                  '| 方案 | 盘初杠杆 | 当日首次减仓 UTC | 触发前收益 | 触发后收益 | 当日合计 | 下一日反弹 |',
                  '|---|---:|---|---:|---:|---:|---:|'])
    for name, step in crash['main'].items():
        first = step['first_reduction']
        when = prior.utc_time(first['execution_timestamp']) if first else '—'
        split = [f'{step[k]:.2%}' if k in step else '—' for k in ('before_reduction', 'after_reduction')]
        row = [NAMES[name], f'{step["opening_leverage"]:.2f} 倍', when, *split,
               f'{step["crash_return"]:.2%}', f'{step["next_return"]:.2%}']
        lines.append('| ' + ' | '.join(row) + ' |')
    lines.extend(['', '## 原生小时价复核', '',
                  '| 方案 | 全期 Calmar 主／压力 | 2024 年起 Calmar 主／压力 |',
                  '|---|---:|---:|'])
    for name in HOURLY:
        values = ['／'.join(f"{native[label][cost][name]['metrics']['calmar']:.3f}"
                  if 'metrics' in native[label][cost][name] else '触线' for cost in ('main', 'stress'))
                  for label in native]
        lines.append('| ' + ' | '.join([NAMES[name], *values]) + ' |')
    return '\n'.join(lines) + '\n'


def run(folder):
    frozen = jm1.verify_replay()
    old_protocol = json.loads((SOURCE / 'protocol.json').read_bytes())
    old = json.loads((SOURCE / 'results.json').read_bytes())['evaluation']
    targets = json.loads((jm1.SOURCE / 'targets.json').read_bytes())[jm1.CASE]
    code = old_protocol['code_sha256']
    for name, digest in code.items():
        if prior.sha(Path(__file__).with_name(name)) != digest:
            raise ValueError(f'Source implementation differs: {name}')
    four, frozen_evidence = prior.inputs.load_market()
    if frozen_evidence != old_protocol['evidence'] or prior.sha(prior.btc.SPOT) != old_protocol['btc_spot_sha256']:
        raise ValueError('Four-hour market differs from its frozen source')
    markets, hourly_evidence, differences = inputs.load_markets(four)
    if [prior.utc_time(inputs.FIRST), prior.utc_time(inputs.END)] != old_protocol['windows']['full']:
        raise ValueError('Hourly coverage differs from the frozen scoring window')
    anchors = daily_anchors(four)
    parent_evidence = {name: prior.sha(SOURCE / name) for name in ('protocol.json', 'results.json')}
    protocol = {k: old_protocol[k] for k in ('windows', 'seed_usdt', 'fee', 'slippage', 'maintenance', 'drift')}
    protocol.update(jm1_evidence=frozen['evidence'], four_hour_run=SOURCE.name, four_hour_source=parent_evidence,
                    hourly_input_sha256=hourly_evidence,
                    funding_input_sha256=frozen_evidence, hourly_parameters=HOURLY,
                    emergency_cap=book.EMERGENCY_CAP, gross_threshold=book.DRIFT_ALERT, hold_hours=24,
                    code_sha256={**code, **{Path(module.__file__).name: prior.sha(module.__file__)
                                          for module in (inputs, book)},
                                 Path(__file__).name: prior.sha(__file__)})
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / 'protocol.json', canonical(protocol))
    atomic_write(folder / 'cross_frequency_differences.json', canonical(differences))
    results, native, crash = {}, {}, {}
    for label, (left, right) in protocol['windows'].items():
        start, end = map(four_hour.bollinger.to_stamp, (left, right))
        hourly_window = {s: [r for r in rows if start <= r[0] < end] for s, rows in markets.items()}
        four_window = {s: [r for r in rows if start <= r[0] < end] for s, rows in four.items()}
        results[label], native[label] = {}, {}
        for cost, slip in protocol['slippage'].items():
            results[label][cost], native[label][cost] = {}, {}
            settings = dict(seed=protocol['seed_usdt'], fee=protocol['fee'],
                            maintenance=protocol['maintenance'], drift=protocol['drift'],
                            audit_start=AUDIT_START, audit_stop=AUDIT_END)
            if label == 'full':
                crash[cost] = {}
            for name, previous in CONTROL.items():
                shock, gross = four_hour.CASES[previous][2:]
                account, diag = four_hour.book.replay(four_window, targets, slip, shock_guard=shock,
                                                       drift_guard=gross, **settings)
                archive = SOURCE / f'{label}_{cost}_{previous}.json'
                if canonical(account) != archive.read_bytes():
                    raise ValueError(f'Four-hour case does not reproduce: {label}/{cost}/{previous}')
                if label == 'full':
                    crash[cost][name] = event_metrics(diag, four_hour.book.STEP)
                results[label][cost][name] = old[label][cost][previous]
            for name, (drop, gross) in HOURLY.items():
                for basis, prices in (('anchored', anchors), ('native', {})):
                    account, diag = book.replay(hourly_window, targets, slip, drop=drop, gross_guard=gross,
                                                 **settings, **prices)
                    if name == 'jm1' and basis == 'anchored':
                        archive = jm1.SOURCE / f'{label}_{cost}_{jm1.CASE}.json'
                        if not same_daily_book(account, json.loads(archive.read_bytes())):
                            raise ValueError(f'Hourly baseline differs on common day prices: {label}/{cost}')
                    stats = four_hour.risk_metrics(account, start, end)
                    stats['intraday_reductions'] = sum(a['fills'] > 0 and
                        a['execution_timestamp'] % book.DAY != book.OFFSET for a in diag['alerts'])
                    stats['daily_guard_fills'] = sum(a['fills'] > 0 and
                        a['execution_timestamp'] % book.DAY == book.OFFSET for a in diag['alerts'])
                    (results if basis == 'anchored' else native)[label][cost][name] = stats
                    if label == 'full' and basis == 'anchored':
                        crash[cost][name] = event_metrics(diag, inputs.HOUR)
                    atomic_write(folder / f'{label}_{cost}_{name}_{basis}.json', canonical(account))
                    atomic_write(folder / f'{label}_{cost}_{name}_{basis}_protection.json', canonical(diag))
    sorted_results = {w: {c: {name: cases[name] for name in NAMES} for c, cases in costs.items()}
                      for w, costs in results.items()}
    atomic_write(folder / 'results.json', canonical(dict(evaluation=sorted_results, native=native, crash_event=crash)))
    atomic_write(folder / 'report.md', report(protocol, sorted_results, native, crash).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
