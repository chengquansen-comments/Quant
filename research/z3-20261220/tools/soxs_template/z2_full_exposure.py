"""Replay a 100% JM8 exposure variant of the frozen Z2 research strategy."""

from math import isclose
from pathlib import Path
from types import FunctionType

import numpy as np

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_v11, z2_z1_fallback as fallback
from .backtest_catalog import catalog_lock, read_json
from .outer_research_study import save

ID = 'z2-full-exposure'
VERSION = '0.1.0'
FULL = f'{ID}@{VERSION}'
RUN = fallback.RUN.parent / f'{ID}_20261205'
Z1, HALF = fallback.Z1_LABEL, fallback.HYBRID
SCALES = {HALF: 1.0, FULL: 2.0}
METRICS = ('cagr', 'total', 'drawdown', 'calmar', 'max_gross', 'trades')


def replay_crypto(closes):
    source = jm8_v11.source_tool()
    selected = jm8_v11.verify_selection()
    bottom = fallback.bottom
    hype, bars, _, _, groups = source.model.prior.fetch_all()
    env = groups[0][0]
    market, options, start, targets = bottom.marks_for_outer(env, source, selected, hype, bars, groups)
    end = closes[fallback.LAST]
    if min(d for d, stamp in closes.items() if stamp > start) != fallback.SWITCH:
        raise ValueError('加密数据预热后的首个共同收盘不符')
    market = {symbol: [row for row in frames if row[0] < end] for symbol, frames in market.items()}
    flags = bottom.signals(env, bars)
    guard = FunctionType(bottom.overlay.__code__, {**bottom.overlay.__globals__, 'START': fallback.SWITCH})
    replay = source.old.four_leg_engine()
    for cfg, cost, slip, _ in groups:
        protected, events = guard(targets[cost], cfg['states'], flags, bottom.RULES[z2_v11.CASE])
        marks = {}
        for label, multiplier in SCALES.items():
            goals = {day: {symbol: weight * multiplier for symbol, weight in row.items()}
                     for day, row in protected.items()}
            book, audit = replay(market, goals, slip, parent_targets=cfg['parent'],
                                 audit_start=start, audit_stop=end, **options)
            if book['status'] != 'complete' or audit['alerts']:
                raise ValueError(f'{cost} {label} 加密回放失败 {book["status"]} {audit["alerts"][:3]}')
            hour_end = {row['timestamp'] + bottom.HOUR: row['closing'] for row in audit['audit']}
            marks[label] = {day: (hour_end[stamp]['nav'], hour_end[stamp]['gross_leverage'])
                            for day, stamp in closes.items() if day >= fallback.SWITCH}
        yield cost, marks, [event['start'] for event in events if fallback.SWITCH <= event['start'] <= fallback.LAST]


def run():
    fallback.z2_v11.frozen_evidence()
    z1 = fallback.z1
    baseline_result = fallback.RUN / 'results.json'
    baseline = read_json(baseline_result)
    z1.verify_hashes({fallback.RUN / 'protocol.json': baseline['protocol_sha256'],
                      **{fallback.RUN / name: sha for name, sha in baseline['artifacts_sha256'].items()},
                      z1.MARKS: fallback.z2.MARK_SHA, z1.REGISTRATION: fallback.z2.PARENT_SHA})
    RUN.mkdir(parents=True, exist_ok=True)
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=HALF, controls=[Z1, HALF, FULL],
                    windows=fallback.WINDOWS, capital=z1.SEED, costs=z1.FEES,
                    parameters=dict(crypto_execution_scale={HALF: .5, FULL: 1.0}, switch=fallback.SWITCH,
                                    outer=read_json(z1.REGISTRATION)['parameters']['allocation']),
                    execution='同一 HYPE 真行情、日线目标、急跌保护、小时成交、费用及资金费。切换时同一 Z1 前缀，迁仓额外成本取零。外层独立重算权重及调拨。',
                    data_visibility=dict(native_v7_from=fallback.NATIVE, latest=fallback.LAST,
                                         paired_sha256=fallback.z2.MARK_SHA, baseline_sha256=z1.digest(baseline_result),
                                         z2_sha256=z1.digest(z2_v11.REGISTRATION), source_sha256=z1.digest(Path(__file__))),
                    scoring='逐项复核 Z1 和半仓版的冻结结果以及切换前净值。双成本报告年化、累计收益、最大回撤、Calmar、最大收盘杠杆和外层调拨。')
    with catalog_lock(RUN):
        if (RUN / 'protocol.json').exists():
            jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
        else:
            save(RUN, 'protocol.json', protocol)
        sealed = read_json(z1.MARKS)
        days = sorted(sealed['closes'])
        metrics, ledgers, guard_dates = {}, {}, {}
        for cost, replayed, guard_dates_for_cost in replay_crypto(sealed['closes']):
            crypto_z1 = sealed['jm8'][cost]
            series = {Z1: crypto_z1}
            for label, marks in replayed.items():
                series[label], _ = fallback.stitch(days, crypto_z1, marks, 0.0)
            fee = z1.FEES[cost]
            metrics[cost], ledgers[cost] = {}, {}
            guard_dates[cost] = guard_dates_for_cost
            for window, (start, end) in fallback.WINDOWS.items():
                dates = [day for day in days if start <= day <= end]
                prefix = sum(day <= fallback.SWITCH for day in dates)
                metrics[cost][window], ledgers[cost][window] = {}, {}
                for label, crypto in series.items():
                    sim, stats = fallback.evaluate(days, start, end, crypto, sealed['v7'][cost], fee)
                    if label == Z1:
                        prefix_equity = sim['nav'][:prefix]
                    else:
                        assert np.allclose(sim['nav'][:prefix], prefix_equity, rtol=1e-12)
                    if label in (Z1, HALF):
                        frozen = baseline['metrics'][cost][window][label]
                        assert all(isclose(stats[key], frozen[key], rel_tol=1e-12, abs_tol=1e-12)
                                   for key in METRICS), (cost, window, label)
                    metrics[cost][window][label] = dict(stats, crypto_total=crypto[end][0] / crypto[start][0] - 1.0,
                                                       crypto_max_gross=max(crypto[d][1] for d in dates))
                    ledgers[cost][window][label] = [dict(date=day, equity=float(nav), crypto_equity=float(leg[0]),
                                                       semi_equity=float(leg[1]), gross=float(gross))
                                                   for day, nav, leg, gross in zip(dates, sim['nav'], sim['leg'], sim['gross'], strict=True)]
            print(f'{cost} Z1、Z2 50% 与 Z2 100% 已完成同窗重放', flush=True)
        save(RUN, 'ledger.json', ledgers)
        report = ['# Z2 v1.1.0 全额敞口研究版', '',
                  f'对照 {Z1}、{HALF} 和 {FULL}。100% 候选将半仓版 BTC、ETH、SOL、HYPE 的名义目标同步翻倍，保留三币配权和清仓日。组合层每条路径按 252 日倒波动重算。',
                  f'截至 {fallback.LAST}。{fallback.SWITCH} 共同收盘及此前沿用 Z1。V7 在 {fallback.NATIVE} 之前使用冻结代理。迁仓额外成本取零。组合杠杆和回撤按共同收盘计算。', '',
                  '| 窗口 | 成本 | 策略 | 年化 | 累计 | 最大回撤 | Calmar | 组合最大杠杆 | 加密最大杠杆 | 调拨次数 |',
                  '|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
        for cost, windows in metrics.items():
            for window, variants in windows.items():
                for label, row in variants.items():
                    report.append(f"| {window} | {cost} | {label} | {row['cagr']:.2%} | {row['total']:.2%} | "
                                  f"{row['drawdown']:.2%} | {row['calmar']:.3f} | {row['max_gross']:.3f} | "
                                  f"{row['crypto_max_gross']:.3f} | {row['trades']} |")
        atomic_write(RUN / 'report.md', ('\n'.join(report) + '\n').encode())
        save(RUN, 'results.json', dict(strategy_id=ID, strategy_version=VERSION, metrics=metrics, guard_dates=guard_dates,
                                      protocol_sha256=z1.digest(RUN / 'protocol.json'),
                                      artifacts_sha256={name: z1.digest(RUN / name) for name in ('report.md', 'ledger.json')}))


if __name__ == '__main__':
    try:
        run()
    except Exception as error:
        save(RUN, 'failed_run.json', dict(error=repr(error)))
        raise
