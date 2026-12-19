"""Replay ETH/SOL with short-term gearing only in the cycle's normal state."""
import datetime as dt
import json
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from . import eth_sol_cycle_roll as prior


PARENT = prior.ROOT / '20261126T162238_138779Z'
ROOT = prior.ROOT.parent / 'eth_sol_replace_1p4x'
GEARS = {'cycle_2x_3x': {'high': 2., 'mid': 3., 'low': 3.}, 'cycle_1p5x_3p5x': prior.GEARS}
NAMES = {'cycle_reference': '园园原倍数', 'cycle_2x_3x': '牛市常态 2／3 倍',
         'cycle_1p5x_3p5x': '牛市常态 1.5／3／3.5 倍'}


def target_weights(reference, decision, gears):
    if decision['cycle'] != 'normal':
        return reference
    return {s: prior.WEIGHT * gears[asset['zone']] for s, asset in decision['assets'].items()}


def report(protocol, results):
    lines = ['# ETH 与 SOL 园园周期换档回放', '',
             '园园现金档为零倍，防守档为一倍。两种变体均只在原来持 1.4 倍的牛市常态换档。'
             '每条腿按各自近 20 日标记收盘价的位置分档，再以组合净值的一半计算目标。', '',
             '两档版在区间上方 20% 取 2 倍，其余取 3 倍。'
             '三档版在上方 20% 取 1.5 倍，中间取 3 倍，下方 20% 取 3.5 倍。', '',
             '每个窗口以 10 万 USDT 独立起算。每边手续费 0.05%，另计情景滑点和历史资金费。'
             '在四小时标记低点的组合压力估值中，权益低至总名义的 3% 即中止。', '']
    for window, costs in results.items():
        start, end = protocol['windows'][window]
        lines.extend([f'## {start} 至 {end} UTC', '',
                      '| 方案 | 每边滑点 | 累计收益 | 年化 | 最大收盘回撤 |',
                      '|---|---:|---:|---:|---:|'])
        for name, label in NAMES.items():
            for cost, slip in protocol['slippage'].items():
                case = costs[cost][name]
                if case['status'] == 'complete':
                    metrics = case['metrics']
                    values = [f'{metrics[key]:.2%}' for key in ('return_in_window', 'cagr', 'drawdown')]
                else:
                    stress_start = prior.utc_time(case['margin_event']['timestamp'])
                    values = [f'触线中止（{stress_start}）', '—', '—']
                lines.append('| ' + ' | '.join([label, f'{slip:.2%}', *values]) + ' |')
        lines.append('')
    return '\n'.join(lines)


def run(folder):
    parent_protocol = PARENT / 'protocol.json'
    parent_results = PARENT / 'results.json'
    frozen = json.loads(parent_protocol.read_bytes())
    baseline = json.loads(parent_results.read_bytes())
    for name, digest in frozen['code_sha256'].items():
        if prior.sha(Path(__file__).with_name(name)) != digest:
            raise ValueError(f'Changed parent implementation: {name}')
    markets, evidence = prior.inputs.load_market()
    if evidence != frozen['evidence'] or prior.sha(prior.btc.SPOT) != frozen['btc_spot_sha256']:
        raise ValueError('Market inputs differ from the frozen parent run')
    daily = list(prior.btc.spot.bars(json.loads(prior.btc.SPOT.read_bytes())))
    window, old_targets, decisions, first, end = prior.prepare(markets, prior.signals.cycle(daily))
    if [prior.utc_time(first), prior.utc_time(end)] != frozen['windows']['full']:
        raise ValueError('Full evaluation window differs from the frozen parent run')

    reference = old_targets['cycle_reference']
    targets = {'cycle_reference': reference}
    for name, gears in GEARS.items():
        targets[name] = {day: target_weights(reference[day], decision, gears) for day, decision in decisions.items()}
    folder.mkdir(parents=True, exist_ok=False)
    protocol = {key: frozen[key] for key in (
        'symbols', 'weight_per_leg', 'cycle_source', 'cycle_reference_gears', 'close_window', 'high', 'low',
        'seed_usdt', 'fee', 'slippage', 'drift', 'decision', 'funding', 'risk', 'maintenance', 'windows',
        'evidence', 'btc_spot_sha256', 'code_sha256')}
    protocol['code_sha256'][Path(__file__).name] = prior.sha(Path(__file__))
    protocol.update(strategies=NAMES, normal_gears=GEARS, parent_run=PARENT.name,
                    parent_protocol_sha256=prior.sha(parent_protocol), parent_results_sha256=prior.sha(parent_results))
    atomic_write(folder / 'protocol.json', canonical(protocol))
    atomic_write(folder / 'targets.json', canonical(targets))

    results = {}
    for label, (start_utc, stop_utc) in protocol['windows'].items():
        if stop_utc != prior.utc_time(end):
            raise ValueError('End of evaluation window differs from market coverage')
        start = int(dt.datetime.fromisoformat(start_utc).replace(tzinfo=UTC).timestamp() * 1000)
        market = {s: [row for row in rows if row[0] >= start] for s, rows in window.items()}
        results[label] = {}
        for cost, slip in protocol['slippage'].items():
            cases = results[label][cost] = {}
            for name, plan in targets.items():
                account = prior.book.replay(market, plan, slip, seed=protocol['seed_usdt'], fee=protocol['fee'],
                                            maintenance=protocol['maintenance'], drift=protocol['drift'])
                cases[name] = prior.summary(account, start, end)
                if name == 'cycle_reference' and cases[name] != baseline[label][cost][name]:
                    raise ValueError(f'Baseline failed to reproduce in {label}/{cost}')
                atomic_write(folder / f'{label}_{cost}_{name}.json', canonical(account))
    atomic_write(folder / 'results.json', canonical(results))
    atomic_write(folder / 'report.md', report(protocol, results).encode('utf-8'))
    print(folder)


if __name__ == '__main__':
    run(ROOT / dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
