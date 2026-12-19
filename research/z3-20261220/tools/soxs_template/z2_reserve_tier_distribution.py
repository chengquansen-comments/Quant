"""Spread V7 defense between shallow and deep stages without changing the outer rule."""

from itertools import product
from math import isclose
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_reserve_route_attribution as route
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-reserve-tier-distribution', '0.1.0'
RUN = route.RUN.parent / f'{ID}_20261205'
BASE, Z1, PH, GOAL, CLOCK = route.BASE, route.Z1, route.PH, route.GOAL, route.CLOCK
HOUR = route.hour
PARENTS = ('z2-asymmetric-clock-06@0.1.0', 'z2-asymmetric-clock-09@0.1.0')
SHALLOW, DEEP = (.75, 1., 1.25, 1.5), (.9, 1., 1.1)
PIVOT, MAX_RESERVE = .10, .28
CASES = {f'z2-tier-distribution-{i:02d}@{VERSION}': dict(parent=parent, shallow=small, deep=big)
         for i, (parent, small, big) in enumerate(product(PARENTS, SHALLOW, DEEP), 1)}


def resized(orders, spec):
    small, big = spec['shallow'], spec['deep']
    slope = (MAX_RESERVE*big - PIVOT*small)/(MAX_RESERVE - PIVOT)
    assert slope > 0.
    v7 = []
    for order in orders['v7']:
        cash = 1. - order['target']
        assert 0. <= cash <= MAX_RESERVE + 1e-12
        amount = min(cash, PIVOT)*small + max(0., cash-PIVOT)*slope
        v7.append({**order, 'target': 1.-amount})
    return {'crypto': orders['crypto'], 'v7': v7}


def passes(checks):
    return all(all(gates.values()) for gates in checks.values())


def point(m, base, c):
    return dict(metrics=m, relative=m['whole']['ending']/base['whole']['ending']-1., gates=GOAL.risk_gates(m, base, c))


def mark_label(x):
    m = x['metrics']
    return f"{x['relative']:+.3%}，{m['episodes']}／{m['deep_closes']}，{sum(x['gates'].values())}/4"


def report(cases, admitted):
    lines = ['# Z2 V7 两档保护幅度的分散复核', '',
             '只调整已确认的 V7 保护目标大小，保持信号、执行日期、原再平衡口径及加密子仓完整。'
             '每格依次为期末相对基准、深回撤次数／收盘数和四项通过数。', '',
             '| 版本 | 成本 | 常规 | 晚一小时 | 最大保护段撤销 |',
             '|---|---|---|---|---|']
    for n, costs in cases.items():
        for c, checks in costs.items():
            omitted = checks.get('worst')
            lines.append(f"| {n} | {c} | {mark_label(checks['regular'])} | {mark_label(checks['late'])} | "
                         f"{mark_label(omitted) if omitted else '常规或延迟未达标'} |")
    lines += ['', f'常规、延迟和最强阶段撤销均通过 {len(admitted)} 个。已见历史。',
              'V7 开盘延迟沿用已核对的小时行情；原盘中委托时点缺失时沿用同日收盘代理。', '']
    atomic_write(RUN / 'report.md', '\n'.join(lines).encode())


def run():
    hashes = route.source_files((route.RUN, route.asym.RUN))
    frozen = read_json(route.asym.RUN/'results.json')
    route_checks = read_json(route.RUN/'results.json')['checks']
    witness = read_json(route.asym.RUN/'ledger.json')['orders']
    hour_marks = read_json(route.RUN/'hour_marks.json')
    seed, days, clocks, anchors, evidence = route.asym.opening.parent.P.anchors_from_sources()
    hashes.update(evidence)
    hashes[Path(__file__)] = Z1.digest(Path(__file__))
    protocol = dict(strategy_id=ID, strategy_version=VERSION, baseline=BASE, variants=CASES,
                    capital=seed['seed'], windows=(PH.OUTER_START, PH.OUTER_END),
                    costs=dict(outer=Z1.FEES, fee=seed['fee'], slip=seed['slippage']),
                    parameters=dict(limits=GOAL.LIMITS, cutover=CLOCK.SEAM, pivot=PIVOT, maximum_reference=MAX_RESERVE),
                    execution='正常以原成交日期调节 V7 现金幅度。保持原归位及迁仓。'
                              '延迟取冻结时钟；现金保护段按加密与 V7 任一生效的连通区间定义。',
                    scoring='常规与双侧延迟使用双成本四项门槛。两场景通过者逐个撤掉所有保护段。'
                            '按期末净值最差判定最大贡献段，同步核对四项门槛与相邻参数。',
                    data_visibility=dict(evidence_class='已见历史',
                                         sources={p.relative_to(Z1.REPO).as_posix(): h for p, h in hashes.items()}))
    RUN.mkdir(parents=True, exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json', protocol)
        print(len(CASES), '个浅档与深档组合已冻结', flush=True)
        summaries, ledgers, admitted = {}, {}, []
        for n, spec in CASES.items():
            summaries[n], ledgers[n] = {}, {}
            replay = {}
            for c, anchor in anchors.items():
                base = frozen['metrics'][c][BASE]
                orders = resized(witness[c][spec['parent']], spec)
                normal = HOUR.robust.times_for(days, clocks, orders)
                delayed, marks = HOUR.delayed(clocks, orders, hour_marks['prices'][c])
                regular_paths = route.sleeve_paths(clocks, anchor, c, normal, {})
                late_paths = route.sleeve_paths(clocks, anchor, c, delayed, marks)
                m, l, t = CLOCK.prior.CASH.evaluate(days, *regular_paths, Z1.FEES[c])
                q, k, e = CLOCK.prior.CASH.evaluate(days, *late_paths, Z1.FEES[c])
                if (spec['shallow'], spec['deep']) == (1., 1.):
                    regular_ref = frozen['metrics'][c][spec['parent']]
                    late_ref = route_checks[spec['parent']][c]['延迟一小时']['metrics']
                    for actual, expected in ((m, regular_ref), (q, late_ref)):
                        assert isclose(actual['whole']['ending'], expected['whole']['ending'], rel_tol=1e-12)
                        assert (actual['episodes'], actual['deep_closes']) == (expected['episodes'], expected['deep_closes'])
                summaries[n][c] = dict(regular=point(m, base, c), late=point(q, base, c), hour_events=len(marks))
                ledgers[n][c] = dict(regular=l, late=k, normal_transfers=t, delayed_transfers=e, targets=normal)
                replay[c] = normal
            if not all(passes({c: checks[s]['gates'] for c, checks in summaries[n].items()}) for s in ('regular', 'late')):
                continue
            for c, anchor in anchors.items():
                base = frozen['metrics'][c][BASE]
                orders = replay[c]
                results, omitted_rows = [], None
                minimum = float('inf')
                for start, stop in HOUR.robust.intervals(orders):
                    without = HOUR.robust.without(orders, start, stop)
                    paths = route.sleeve_paths(clocks, anchor, c, without, {})
                    m, rows, transfers = CLOCK.prior.CASH.evaluate(days, *paths, Z1.FEES[c])
                    results.append({**point(m, base, c), 'start': start, 'through': stop, 'transfers': transfers})
                    if m['whole']['ending'] < minimum:
                        minimum, omitted_rows = m['whole']['ending'], rows
                worst = min(results, key=lambda row: row['relative'])
                summaries[n][c].update(worst=worst, omissions=results)
                ledgers[n][c]['omitted'] = omitted_rows
                print(n, c, '剔除', mark_label(worst), flush=True)
            if passes({c: checks['worst']['gates'] for c, checks in summaries[n].items()}):
                admitted.append(n)
        same_tier = {'shallow': SHALLOW, 'deep': DEEP}
        neighbors = {n: [k for k, alt in CASES.items() if alt['parent'] == s['parent'] and
                         sum(abs(grid.index(s[field])-grid.index(alt[field])) for field, grid in same_tier.items()) == 1]
                     for n, s in CASES.items()}
        jm8_v11.write_frozen(RUN/'ledger.json', ledgers)
        report(summaries, admitted)
        result = dict(strategy_id=ID, strategy_version=VERSION, candidates=summaries, admitted=admitted,
                      neighbors=neighbors, unavailable=hour_marks['unavailable'], protocol_sha256=Z1.digest(RUN/'protocol.json'),
                      artifacts_sha256={n: Z1.digest(RUN/n) for n in ('report.md', 'ledger.json')})
        jm8_v11.write_frozen(RUN/'results.json', result)
    print(RUN/'report.md', flush=True)


if __name__ == '__main__':
    run()
