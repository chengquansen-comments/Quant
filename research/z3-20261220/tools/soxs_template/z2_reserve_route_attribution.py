"""Separate added defense execution P&L from the existing outer allocation's path dependence."""

from dataclasses import replace
from math import isclose
from pathlib import Path

import numpy as np

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_release_reserve_hour_delay as hour, z2_reserve_asymmetric_clock as asym
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-reserve-route-attribution', '0.1.0'
RUN = asym.RUN.parent / f'{ID}_20261205'
Z1, CLOCK, PH, GOAL, BASE = asym.Z1, asym.CLOCK, asym.PH, asym.GOAL, asym.BASE
F = CLOCK.prior.CASH.F
LABELS = ('z2-release-reserve-15@0.1.0', 'z2-asymmetric-clock-03@0.1.0',
          'z2-asymmetric-clock-06@0.1.0', 'z2-asymmetric-clock-09@0.1.0')


def sleeve_paths(clocks, anchor, cost, times, exact):
    closes = {v[1]: d for d, v in clocks.items()}
    opened = {v[0]: d for d, v in clocks.items()}
    crypto_mark = {t: anchor['crypto'][d] for t, d in closes.items()}
    v7_mark = {t: anchor['v7'][d] for t, d in closes.items()}
    for stamp in times[0].keys() - crypto_mark.keys():
        i, remainder = divmod(stamp - PH.CRYPTO_START, PH.HOUR)
        assert not remainder and 0 <= i < len(anchor['crypto_hour'])
        crypto_mark[stamp] = tuple(anchor['crypto_hour'][i])
    for stamp in times[1].keys() - v7_mark.keys():
        v7_mark[stamp] = exact[stamp] if stamp in exact else anchor['v7_open'][opened[stamp]]
    return tuple(CLOCK.overlay(marks, target, closes, Z1.FEES[cost])[0]
                 for marks, target in zip((crypto_mark, v7_mark), times, strict=True))


def fixed_route(days, paths, cost, original_signals):
    """Counterfactual only: keep the unchanged run's signal dates and target shares."""
    first, stop = days.index(PH.OUTER_START), days.index(PH.OUTER_END) + 1
    marks = np.array([[path[d] for path in paths] for d in days])
    prices, gross = marks[:, :, 0], marks[:, :, 1]
    weights = F.z2.bounded_weights(prices, Z1.RULE.lookback)
    reviews = [set() for _ in days]
    for d, target in original_signals:
        i = days.index(d)
        reviews[i] = {Z1.RULE.clock}
        weights[i] = target
    result = F.engine.outer(days, prices, gross, replace(Z1.RULE, band=-1.), start=first,
                            stop=stop, vol=weights, seed=Z1.SEED, fee_rate=Z1.FEES[cost],
                            reviews=reviews, detail=True)
    assert result['signals'] == original_signals
    return result


def source_files(folders):
    hashes = {}
    for folder in folders:
        result = read_json(folder / 'results.json')
        hashes.update({folder / 'protocol.json': result['protocol_sha256'],
                       folder / 'results.json': Z1.digest(folder / 'results.json'),
                       **{folder / n: h for n, h in result['artifacts_sha256'].items()}})
    Z1.verify_hashes(hashes)
    return hashes


def report(checks):
    lines = ['# Z2 成交时钟与再平衡路径归因', '',
             '逐次撤掉现金保护区间，重放原再平衡规则；另锁定原候选的调拨日期和目标份额做归因。'
             '固定路径仅用于归因。所有验收均使用原再平衡规则。', '',
             '| 版本 | 成本 | 场景 | 期末对基准 | 固定路径期末对基准 | 深回撤次数／收盘 | 原规则验收 | 调拨日期新增／消失 |',
             '|---|---|---|---:|---:|---:|---:|---|']
    for n, scenarios in checks.items():
        for c, scenarios_by_cost in scenarios.items():
            for name, r in scenarios_by_cost.items():
                m = r['metrics']
                added = ', '.join(r['route_added']) or '无'
                removed = ', '.join(r['route_removed']) or '无'
                lines.append(f"| {n} | {c} | {name} | {r['relative']:+.3%} | {r['fixed_relative']:+.3%} | "
                             f"{m['episodes']}／{m['deep_closes']} | {sum(r['gates'].values())}/4 | {added}／{removed} |")
    lines += ['', '已见历史。V7 无法对齐原始盘中时点的开盘动作采用同日收盘代理。', '']
    atomic_write(RUN / 'report.md', '\n'.join(lines).encode())


def run():
    hashes = source_files((asym.RUN, hour.RUN, hour.robust.RUN))
    frozen = read_json(asym.RUN / 'results.json')
    witness = read_json(asym.RUN / 'ledger.json')
    record, days, clocks, anchors, source = asym.opening.parent.P.anchors_from_sources()
    hashes.update(source)
    required = hour.needed_days(clocks, witness['orders'], LABELS)
    hours, unavailable, input_hashes = hour.hour_prices(clocks, required)
    hashes.update(input_hashes)
    hashes.update({Path(m.__file__): Z1.digest(Path(m.__file__)) for m in (hour, asym, CLOCK, F, F.engine)})
    hashes[Path(__file__)] = Z1.digest(Path(__file__))
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=BASE, variants=LABELS,
                    capital=record['seed'], windows=(PH.OUTER_START, PH.OUTER_END),
                    costs=dict(outer=Z1.FEES, fee=record['fee'], slip=record['slippage']),
                    parameters=dict(limits=GOAL.LIMITS, cutover=CLOCK.SEAM),
                    execution='原时钟、双袖套延迟一小时及逐段撤销，主验收采用原连续组合规则。'
                              '平行归因冻结原时钟调拨日期和目标份额，隔离行情和调拨路径。',
                    scoring='双成本四个目标；最大贡献段按原规则下期末净值减少最多确定。',
                    data_visibility=dict(evidence_class='已见历史',
                                         sources={p.relative_to(Z1.REPO).as_posix(): h for p, h in hashes.items()}))
    RUN.mkdir(parents=True, exist_ok=True)
    print('实际开盘后一小时估值已核对，冻结比较', flush=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN / 'protocol.json', protocol)
        checks, ledgers = {}, {}
        for n in LABELS:
            checks[n], ledgers[n] = {}, {}
            for c, anchor in anchors.items():
                base = frozen['metrics'][c][BASE]
                orders = witness['orders'][c][n]
                ordinary = hour.robust.times_for(days, clocks, orders)
                paths = sleeve_paths(clocks, anchor, c, ordinary, {})
                regular, metrics = F.evaluate(days, PH.OUTER_START, PH.OUTER_END, *paths, Z1.FEES[c])
                published = frozen['metrics'][c][n]['whole']
                assert isclose(metrics['ending'], published['ending'], rel_tol=1e-12)
                signals = regular['signals']
                assert isclose(fixed_route(days, paths, c, signals)['nav'][-1], published['ending'], rel_tol=1e-12)
                dates = {r[0] for r in regular['trades']}

                def scenario(times, exact):
                    paths = sleeve_paths(clocks, anchor, c, times, exact)
                    m, rows, trades = CLOCK.prior.CASH.evaluate(days, *paths, Z1.FEES[c])
                    fixed = fixed_route(days, paths, c, signals)
                    end = base['whole']['ending']
                    new_dates = {r[0] for r in trades}
                    return dict(metrics=m, gates=GOAL.risk_gates(m, base, c), relative=m['whole']['ending']/end-1.,
                                fixed_relative=float(fixed['nav'][-1]/end-1.), route_added=sorted(new_dates-dates),
                                route_removed=sorted(dates-new_dates), trades=trades), rows

                delayed, marks = hour.delayed(clocks, orders, hours[c])
                candidates = []
                for start, stop in hour.robust.intervals(ordinary):
                    cut = hour.robust.without(ordinary, start, stop)
                    m, _ = hour.robust.evaluate(days, clocks, anchor, c, cut)
                    candidates.append((m['whole']['ending'], start, stop))
                _, start, stop = min(candidates)
                omitted = hour.robust.without(ordinary, start, stop)
                regular_result, regular_rows = scenario(ordinary, {})
                late_result, late_rows = scenario(delayed, marks)
                cut_result, cut_rows = scenario(omitted, {})
                cut_result.update(start=start, through=stop, interval_count=len(candidates))
                checks[n][c] = {'常规': regular_result, '延迟一小时': late_result, '最强保护段撤销': cut_result}
                ledgers[n][c] = dict(regular=regular_rows, delayed=late_rows, omitted=cut_rows)
                print(n, c, '延迟', round(late_result['relative']*100, 3),
                      '剔除', round(cut_result['relative']*100, 3), flush=True)
        jm8_v11.write_frozen(RUN / 'hour_marks.json', dict(prices=hours, unavailable=unavailable))
        jm8_v11.write_frozen(RUN / 'ledger.json', ledgers)
        report(checks)
        result = dict(strategy_id=ID, strategy_version=VERSION, checks=checks, unavailable=unavailable,
                      protocol_sha256=Z1.digest(RUN / 'protocol.json'),
                      artifacts_sha256={n: Z1.digest(RUN/n) for n in ('ledger.json', 'hour_marks.json', 'report.md')})
        jm8_v11.write_frozen(RUN / 'results.json', result)
    print(RUN / 'report.md', flush=True)


if __name__ == '__main__':
    run()
