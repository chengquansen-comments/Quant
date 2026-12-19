"""Test fixed cash and two independent capital transfer rules on frozen v2."""
import datetime as dt
import math
from pathlib import Path
from types import FunctionType, SimpleNamespace

from tools.data_center.storage import UTC, atomic_write
from . import weather_v2_add_stress_study as prior
from .current_independent_monitor import load_active, load_record, v3
from .outer_research_study import save, sha


model, execution, frozen = prior.model, prior.execution, prior.frozen
V3 = dict(id=v3.VERSION, record='soxs-soxl-independent-shared-soxx-low38-v3_20261107T110402_485034Z.json',
          sha256='f7efedebb7a139db6b32415499c2a17b93b2143609becd6c924f626a9ddac578')
PORTFOLIOS = {'v2': .75, 'v3': .60, 'edge': .75, 'weak_reserve': .75}
CASH = {'cash10': .10, 'cash20': .20, 'cash30': .30}
LABELS = dict(v2='v2 75/25', v3='v3 60/40', cash10='v2＋10% 现金', cash20='v2＋20% 现金',
              cash30='v2＋30% 现金', edge='v2 腿间回到边界', weak_reserve='v2 弱势划入储备')
AUDIT_DAYS = ('2021-04-30', '2021-05-11')

cash_control = FunctionType(prior.cash_control.__code__, {**prior.cash_control.__globals__, 'TRAIN_END': ''})


def outer_rule(case, actual, goal, weak):
    target = goal + math.copysign(.05, actual - goal) if case == 'edge' else goal
    return target, case == 'weak_reserve' and weak and actual < goal


def replay(bundle, shocks, scenario):
    weak = {day: not signals['SOXX']['above20']
                 and any(not signals[s]['above20'] for s in ('XSD', 'SMH'))
            for day, signals in bundle['signals'].items()}
    books = {}

    def portfolio(days, parts, blocked, deploy, fees, clock, _mode):
        for case, goal in PORTFOLIOS.items():
            weights = (goal, 1 - goal)
            prior_units = [w / 3 for w in weights for _ in model.v2.EQUAL]
            prior_reserves = [0.] * 6
            trace, transfers = [], []

            def allocate(units, reserves, opening, notional, desired, stops, fees):
                if len(units) == 3:
                    return model.v2.allocate(units, reserves, opening, notional, desired, stops, fees)
                day = days[len(trace)]
                values = [u * p + c for u, p, c in zip(units, opening, reserves, strict=True)]
                gross = math.fsum(values)
                actual = math.fsum(values[:3]) / gross
                sector_weak = weak.get(bundle['previous'][day], False)
                target, parked = outer_rule(case, actual, goal, sector_weak)
                if target != goal:
                    desired = [w * ((target / goal) if i < 3 else ((1 - target) / (1 - goal)))
                               for i, w in enumerate(desired)]
                if parked:
                    stops = [True] * 3 + stops[3:]
                updated, cash, cost = model.v2.allocate(units, reserves, opening, notional, desired, stops, fees)
                short_equity = math.fsum(u * p + c for u, p, c in zip(updated[:3], opening[:3], cash[:3], strict=True))
                assert math.isclose(short_equity / (gross - cost), target, abs_tol=1e-11)
                if parked:
                    assert all(u == old for u, old in zip(updated[:3], units[:3], strict=True))
                short_notional = sum((updated[i] - units[i]) * parts[i][day]['post_notional'] for i in range(3))
                transfers.append(dict(date=day, before=actual, target=target, weak=sector_weak, parked=parked,
                    short_flow=(short_equity - sum(values[:3])) / gross, short_notional_change=short_notional / gross,
                    short_reserve_change=(sum(cash[:3]) - sum(reserves[:3])) / gross, cost=cost / gross))
                return updated, cash, cost

            def at_open(units, reserves, rows, fees, _previous, _mode):
                nonlocal prior_units, prior_reserves
                day = days[len(trace)]
                before = math.fsum(prior.opening_values(prior_units, prior_reserves, rows, 'pre_trade'))
                after = math.fsum(prior.opening_values(units, reserves, rows, 'post_trade'))
                fee = sum(u * row['pre_notional'] * f for u, row, f in zip(prior_units, rows, fees, strict=True))
                history = shocks.get(bundle['previous'][day])
                stress = None
                if history is not None:
                    moves = history['overnight']
                    short = sum(units[i] * rows[i]['post_notional'] for i in range(3))
                    stress = max(0., prior.tail_loss(short, prior.market_loss(moves, units, rows), moves[:, 0]) / after)
                trace.append(dict(date=day, before_open=before, after_open=after, transfer_fee=fee, stress=stress))
                prior_units, prior_reserves = list(units), list(reserves)

            config = SimpleNamespace(GOAL=weights, EQUAL=model.v2.EQUAL, BAND=model.v2.BAND, allocate=allocate)
            run = FunctionType(model.portfolio.__code__,
                               {**model.portfolio.__globals__, 'v2': config, 'limit_short': at_open})
            books[case] = dict(run(days, parts, blocked, deploy, fees, clock, None), trace=trace, outer=transfers)
        return books['v2']

    engine = SimpleNamespace(short_replay=model.short_replay, long_replay=model.long_replay, portfolio=portfolio)
    run = FunctionType(execution.replay.__code__, {**execution.replay.__globals__, 'model': engine})
    run(bundle, scenario, 'open', None, {}, None)
    carry = bundle['carry'] if frozen.base.SCENARIOS[scenario][2] else {}
    books.update({key: cash_control(books['v2'], 1 - cash, carry) for key, cash in CASH.items()})
    return books


def report(folder, results, audit):
    lines = ['# 半导体晴雨 v2 固定现金与腿间再平衡研究', '',
             '同窗 2017-01-03 至 2026-11-05。现金档从首个开盘起保持固定比例并计名义调整摩擦。'
             '两个腿间变体单独回放，腿内沿用原逻辑。', '',
             '| 情景 | 方案 | 年化 | 最大收盘回撤 | Calmar | 最差隔夜 | 2019 回撤 | 2021 回撤 | 2022 回撤 |',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for key in LABELS:
            stats = cases[key]
            windows = stats['windows']
            full = windows['full']
            periods = ' | '.join(f"{windows[name]['drawdown']:.2%}" for name in ('d2019', 'd2021', 'd2022'))
            lines.append(f"| {scenario} | {LABELS[key]} | {full['cagr']:.2%} | {full['drawdown']:.2%} | "
                         f"{full['calmar']:.3f} | {stats['worst_gap'][0]:.2%} | {periods} |")
    lines += ['', '## 2021 年 v2 两次腿间调资', '',
              '| 日期 | 空腿调资前占比 | 流入空腿资本 | SOXS 空头名义变化 | 空腿储备变化 |',
              '|---|---:|---:|---:|---:|']
    for row in audit:
        lines.append(f"| {row['date']} | {row['before']:.2%} | {row['short_flow']:+.2%} | "
                     f"{row['short_notional_change']:+.2%} | {row['short_reserve_change']:+.2%} |")
    lines += ['', '变化以调资前组合权益归一。名义变动按同一开盘计划仓位计算，归因只含该次腿间动作。',
              '现金和调资沿用开盘估值与成交近似。回放没有真实保证金与强平价格。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode())


def main():
    assert math.isclose(outer_rule('edge', .68, .75, False)[0], .70)
    assert math.isclose(outer_rule('edge', .83, .75, True)[0], .80)
    assert outer_rule('weak_reserve', .68, .75, True) == (.75, True)
    assert outer_rule('weak_reserve', .83, .75, True) == (.75, False)
    old, _, old_path = load_active(v3.PREVIOUS)
    current, _, current_path = load_record(frozen.REGISTRY, V3)
    bundle = frozen.load_bundle()
    market, *_ = frozen.mix.long.long_inputs(bundle['days'], bundle['prices'], bundle['dividends'])
    market['SOXS'] = {row['date']: row for row in bundle['bars']}
    shocks = prior.shock_history(bundle, market)
    prefix = {**bundle, 'days': [d for d in bundle['days'] if d <= prior.PREFIX],
              'sample': [d for d in bundle['sample'] if d <= prior.PREFIX],
              'bars': [r for r in bundle['bars'] if r['date'] <= prior.PREFIX]}
    prefix_shocks = prior.shock_history(prefix, market)
    folder = frozen.three.ROOT / 'research' / ('weather_v2_cash_rebalance_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    code = (Path(__file__), Path(prior.__file__), Path(model.__file__), Path(execution.__file__),
            Path(__file__).with_name('weather_v2_stress_study.py'))
    save(folder, 'protocol.json', dict(start=bundle['start'], end=bundle['end'], portfolios=PORTFOLIOS, cash=CASH,
        weak='prior close SOXX and XSD or SMH at or below own MA20', prefix=prior.PREFIX,
        inputs={**bundle['hashes'], str(old_path): sha(old_path), str(current_path): sha(current_path)},
        code={str(p): sha(p) for p in code}))
    print('OUTPUT ' + str(folder), flush=True)
    results, checks = {}, {}
    for scenario in frozen.base.SCENARIOS:
        books = replay(bundle, shocks, scenario)
        if scenario == 'main':
            for key, record in (('v2', old), ('v3', current)):
                checks[key] = execution.verify_base(books[key]['ledger'], frozen.three.read(record['ledger'])['ledger'])
            short = replay(prefix, prefix_shocks, scenario)
            for key, book in books.items():
                expected = [r for r in book['ledger'] if r['date'] <= prior.PREFIX]
                if key in CASH:
                    assert short[key]['ledger'] == expected
                    checks['prefix_' + key] = 0.
                else:
                    checks['prefix_' + key] = execution.verify_base(short[key]['ledger'], expected)
                    assert short[key]['outer'] == [e for e in book['outer'] if e['date'] <= prior.PREFIX]
                save(folder, f'accounts/{key}.json', book)
            audit = [e for e in books['v2']['outer'] if e['date'] in AUDIT_DAYS]
            assert tuple(e['date'] for e in audit) == AUDIT_DAYS
        results[scenario] = {}
        for key, book in books.items():
            stats = prior.metrics(book)
            stats['outer_events'] = len(book.get('outer', []))
            stats['parked_events'] = sum(e['parked'] for e in book.get('outer', []))
            results[scenario][key] = stats
            print(scenario, key, stats['windows']['full'], flush=True)
    save(folder, 'results.json', results)
    save(folder, 'checks.json', checks)
    report(folder, results, audit)


if __name__ == '__main__':
    main()
