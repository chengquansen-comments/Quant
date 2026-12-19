"""Compare v2 incremental short-risk limits and matched fixed cash offline."""
import datetime as dt
import math
from pathlib import Path
import statistics
from types import FunctionType, SimpleNamespace

import numpy as np

from tools.data_center.storage import UTC, atomic_write
from . import weather_v2_execution as model, weather_v2_execution_study as execution
from .outer_research_study import save, sha
from .weather_v2_stress_study import ASSETS, LOOKBACK, TAIL, shock_history


CASES = {
    'base': ('v2 原版', None, None),
    'fixed3': ('固定 3 倍限制新增', None, None),
    'margin30': ('保证金代理 30%', .30, None),
    'margin50': ('保证金代理 50%', .50, None),
    'gap6': ('保证金 30%＋隔夜 6%', .30, .06),
    'gap4': ('保证金 30%＋隔夜 4%', .30, .04),
}
GAP, EXIT_FRICTION = .25, .003
TRAIN_END, PREFIX = '2018-12-31', '2023-12-29'
frozen = execution.frozen
FIXED_REFERENCE = frozen.three.ROOT / 'research/weather_v2_execution_20261107T064327_091328Z/accounts'


def opening_values(units, reserves, rows, field):
    return [u * row[field] + c for u, row, c in zip(units, rows, reserves, strict=True)]


def tail_loss(short, long_loss, short_moves):
    return float(np.partition(short_moves * short + long_loss, -TAIL)[-TAIL:].mean()) + EXIT_FRICTION * short


def market_loss(moves, units, rows):
    weights = np.zeros(len(ASSETS))
    for u, row in zip(units[3:], rows[3:], strict=True):
        if row['asset']:
            weights[ASSETS.index(row['asset'])] -= u * row['post_notional']
    return moves @ weights


def cuts(notionals, previous, equity, nav, fees, margin, budget, moves, long_loss):
    available = [max(0., n - old) for n, old in zip(notionals, previous, strict=True)]
    limit = GAP + (1 + GAP) * (margin + EXIT_FRICTION)
    covered = [min(room, max(0., (limit * n - v) / (limit - fee)))
               for room, n, v, fee in zip(available, notionals, equity, fees, strict=True)]
    remaining = [a - c for a, c in zip(available, covered, strict=True)]
    if budget is not None and moves is not None and sum(remaining) > 1e-12:
        def over(fraction):
            removed = [c + fraction * room for c, room in zip(covered, remaining, strict=True)]
            loss = tail_loss(sum(notionals) - sum(removed), long_loss, moves)
            after_nav = nav - sum(x * f for x, f in zip(removed, fees, strict=True))
            return loss > budget * after_nav

        if over(0.):
            low, high = 0., 1.
            if not over(1.):
                for _ in range(34):
                    mid = (low + high) / 2
                    if over(mid):
                        low = mid
                    else:
                        high = mid
            covered = [c + high * room for c, room in zip(covered, remaining, strict=True)]
    return covered, limit


def clamp(units, reserves, rows, fees, previous, margin, budget, moves):
    previous = previous[:3]
    notionals = [units[i] * rows[i]['post_notional'] for i in range(3)]
    if not any(n > old + 1e-12 for n, old in zip(notionals, previous, strict=True)):
        return None
    equity = opening_values(units, reserves, rows, 'post_trade')
    nav = math.fsum(equity)
    long_loss = market_loss(moves, units, rows) if moves is not None else None
    covered, limit = cuts(notionals, previous, equity[:3], nav, fees[:3], margin, budget,
                          moves[:, 0] if moves is not None else None, long_loss)
    if sum(covered) <= 1e-12:
        return None
    for i, amount in enumerate(covered):
        if amount:
            removed = units[i] * amount / notionals[i]
            reserves[i] += removed * rows[i]['post_trade'] - amount * fees[i]
            units[i] -= removed
        actual = units[i] * rows[i]['post_notional']
        assert actual + 1e-10 * nav >= min(notionals[i], previous[i])
        if actual > previous[i] + 1e-10 * nav:
            assert units[i] * rows[i]['post_trade'] + reserves[i] + 1e-10 * nav >= limit * actual
    paid = sum(a * f for a, f in zip(covered, fees[:3], strict=True))
    after = math.fsum(opening_values(units, reserves, rows, 'post_trade'))
    assert math.isclose(after + paid, nav, rel_tol=1e-12)
    if budget is not None and moves is not None:
        actual = [units[i] * rows[i]['post_notional'] for i in range(3)]
        if any(n > old + 1e-10 * nav for n, old in zip(actual, previous, strict=True)):
            assert tail_loss(sum(actual), long_loss, moves[:, 0]) <= budget * after + 1e-10 * nav
    return dict(covered=sum(covered), covered_weight=sum(covered) / nav, fee=paid)


def replay_all(bundle, shocks, scenario):
    books = {}

    def portfolio(days, parts, blocked, deploy, fees, clock, _mode):
        for key, (_, margin, budget) in CASES.items():
            day_iter = iter(days)
            prior_units = [weight / 3 for weight in model.v2.GOAL for _ in model.v2.EQUAL]
            prior_reserves = [0.] * 6
            trace = []

            def at_open(units, reserves, rows, fees, previous, _mode):
                nonlocal prior_units, prior_reserves
                day = next(day_iter)
                before = math.fsum(opening_values(prior_units, prior_reserves, rows, 'pre_trade'))
                friction = sum(u * row['pre_notional'] * fee
                               for u, row, fee in zip(prior_units, rows, fees, strict=True))
                history = shocks.get(bundle['previous'][day])
                moves = history['overnight'] if history is not None else None
                event = None
                if key == 'fixed3':
                    event = model.limit_short(units, reserves, rows, fees, previous, 'block')
                elif margin is not None:
                    event = clamp(units, reserves, rows, fees, previous, margin, budget, moves)
                nav = math.fsum(opening_values(units, reserves, rows, 'post_trade'))
                stress = None
                if moves is not None:
                    short = sum(units[i] * rows[i]['post_notional'] for i in range(3))
                    stress = max(0., tail_loss(short, market_loss(moves, units, rows), moves[:, 0]) / nav)
                trace.append(dict(date=day, before_open=before, after_open=nav, transfer_fee=friction, stress=stress))
                prior_units, prior_reserves = list(units), list(reserves)
                return event

            run = FunctionType(model.portfolio.__code__, {**model.portfolio.__globals__, 'limit_short': at_open})
            books[key] = dict(run(days, parts, blocked, deploy, fees, clock, None), trace=trace)
        return books['base']

    engine = SimpleNamespace(short_replay=model.short_replay, long_replay=model.long_replay, portfolio=portfolio)
    run = FunctionType(execution.replay.__code__, {**execution.replay.__globals__, 'model': engine})
    run(bundle, scenario, 'open', None, {}, None)
    return books


def average_stress(book, *, training):
    return statistics.mean(r['stress'] for r in book['trace']
                           if (r['date'] <= TRAIN_END) == training and r['stress'] is not None)


def match_active_weight(base, target, *, training):
    observations = [(r['stress'], r['after_open'] / r['before_open']) for r in base['trace']
                    if (r['date'] <= TRAIN_END) == training and r['stress'] is not None]
    low, high = 0., 1.
    for _ in range(45):
        weight = (low + high) / 2
        pressure = statistics.mean(loss * weight * ratio / (1 - weight + weight * ratio)
                                   for loss, ratio in observations)
        if pressure < target:
            low = weight
        else:
            high = weight
    return high


def cash_control(base, active_weight, carry):
    units, cash, previous = 1., 0., None
    ledger, trace = [], []
    for row, mark in zip(base['ledger'], base['trace'], strict=True):
        day = row['date']
        if previous is not None:
            days = (dt.date.fromisoformat(day) - dt.date.fromisoformat(previous)).days
            cash *= 1 + carry.get(day, 0.) * days / 365
        opening, fee = mark['before_open'], mark['transfer_fee']
        gross = units * opening + cash
        if day > TRAIN_END:
            gap = active_weight * gross - units * opening
            change = gap / (opening + math.copysign(active_weight * fee, gap))
            units += change
            cash -= change * opening + abs(change) * fee
            assert math.isclose(units * opening, active_weight * (gross - abs(change) * fee), rel_tol=1e-12)
        nav = units * row['nav'] + cash
        adverse = min(gross, units * row['intraday_lower_bound'] + cash, nav)
        stress = mark['stress']
        if stress is not None and day > TRAIN_END:
            invested = units * mark['after_open']
            stress *= invested / (invested + cash)
        trace.append(dict(date=day, before_open=gross, stress=stress))
        ledger.append(dict(date=day, nav=nav, intraday_lower_bound=adverse))
        assert cash >= -1e-10 * nav and units >= 0 and adverse > 0
        previous = day
    return dict(ledger=ledger, trace=trace, caps=[])


def metrics(book):
    rows, trace = book['ledger'], book['trace']
    windows = {**execution.WINDOWS, 'after_training': ('2019-01-01', rows[-1]['date'])}
    out = {key: frozen.mix.measure(rows, *dates) for key, dates in windows.items()}
    daily = {r['date']: r['nav'] for r in rows}
    peak, trough = out['full']['peak_trough']
    recovered = next((r['date'] for r in rows if r['date'] > trough and r['nav'] >= daily[peak]), None)
    worst_gap = max((1 - mark['before_open'] / previous['nav'], mark['date'])
                    for previous, mark in zip(rows, trace[1:]))
    return dict(windows=out, recovered=recovered, worst_gap=worst_gap,
                cut_days=sum(r['covered'] > 1e-12 for r in book['caps']),
                forward_average_stress=average_stress(book, training=False))


def render(folder, results):
    lines = ['# 半导体晴雨 v2 新增空仓压力研究', '',
             '75/25 冻结原版与固定 3 倍新增上限同窗复现。新增限制纳入原订单、储备部署和再平衡。'
             '裁剪按原成交与同价撤回双边摩擦计，原库存跌破预算时允许撤回全部新增。', '',
             '| 情景 | 方案 | 年化 | 最大收盘回撤 | Calmar | 最差隔夜 | 峰谷修复日 | 裁剪日 |',
             '|---|---|---:|---:|---:|---:|---|---:|']
    for scenario, cases in results.items():
        for key, stats in cases.items():
            m = stats['windows']['full']
            lines.append(f"| {scenario} | {CASES[key][0]} | {m['cagr']:.2%} | {m['drawdown']:.2%} | "
                         f"{m['calmar']:.3f} | {stats['worst_gap'][0]:.2%} | {stats['recovered'] or '截至期末未修复'} | {stats['cut_days']} |")
    lines += ['', '## 2019 年起与匹配现金对照', '',
              '| 情景 | 方案 | 现金比例 | 方案年化 | 现金对照年化 | 方案回撤 | 现金对照回撤 | 方案／现金开盘平均隔夜压力 |',
              '|---|---|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for key, stats in cases.items():
            if 'cash_control' not in stats:
                continue
            cash = stats['cash_control']
            a, b = stats['windows']['after_training'], cash['windows']['after_training']
            lines.append(f"| {scenario} | {CASES[key][0]} | {cash['weight']:.2%} | {a['cagr']:.2%} | {b['cagr']:.2%} | "
                         f"{a['drawdown']:.2%} | {b['drawdown']:.2%} | "
                         f"{stats['forward_average_stress']:.2%}／{cash['forward_average_stress']:.2%} |")
    lines += ['', '## 同期同压力现金诊断', '',
              '用 2019 年以后的完整区间配平平均开盘隔夜压力，作为事后风险归因对照。', '',
              '| 情景 | 方案 | 现金比例 | 方案年化／回撤 | 同压力现金年化／回撤 | 平均隔夜压力 |',
              '|---|---|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for key, stats in cases.items():
            if 'matched_cash_diagnostic' not in stats:
                continue
            cash = stats['matched_cash_diagnostic']
            a, b = stats['windows']['after_training'], cash['windows']['after_training']
            lines.append(f"| {scenario} | {CASES[key][0]} | {cash['weight']:.2%} | "
                         f"{a['cagr']:.2%}／{a['drawdown']:.2%} | {b['cagr']:.2%}／{b['drawdown']:.2%} | "
                         f"{stats['forward_average_stress']:.2%} |")
    lines += ['', '前瞻现金对照只用 2017–2018 年开盘平均压力确定比例，后段实现压力可以不同。'
              '保证金使用压力代理，开盘已经发生的跳空计入原库存损益。', '',
              '## 期权历史报价', '',
              '冻结输入未找到可用历史期权链。Cboe 提供 2012 年起的分钟 NBBO，OptionMetrics 提供日末买卖价。'
              '次开盘结算需要分钟报价并核验合约交割规格。'
              'SOXS 2026 年并股后的 SOXS1 调整合约交割 5 股，报价美元乘数为 100。',
              '', '[Cboe 历史分钟报价](https://datashop.cboe.com/option-quote-intervals) · '
              '[OptionMetrics](https://optionmetrics.com/data-products/) · '
              '[OCC SOXS1 调整备忘录](https://infomemo.theocc.com/infomemos?number=58364)']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode())


def self_check():
    moves = np.full(LOOKBACK, .20)
    long_loss = np.full(LOOKBACK, .01)
    covered, _ = cuts([.8, .4, .2], [.6, .4, .1], [1.] * 3, 3., [.001] * 3, .30, .06, moves, long_loss)
    assert all(math.isclose(a, b, abs_tol=1e-10) for a, b in zip(covered, [.2, 0., .1], strict=True))
    covered, _ = cuts([.9, .2, .2], [.6, .2, .2], [.5, 1., 1.], 2.5, [.001] * 3, .30, None, None, None)
    assert 0 < covered[0] < .3 and covered[1:] == [0., 0.]
    covered, _ = cuts([.8, .2, .2], [.3, .2, .2], [1.] * 3, 3., [.001] * 3, .30, .06, moves, long_loss)
    assert 0 < covered[0] < .5 and covered[1:] == [0., 0.]
    units, reserves = [1.] * 6, [0.] * 6
    rows = [dict(post_trade=1., post_notional=2.) for _ in units]
    assert clamp(units, reserves, rows, [.001] * 6, [1.] * 6, .30, None, None)
    assert units[3:] == [1.] * 3 and reserves[3:] == [0.] * 3


def main():
    self_check()
    record, _, reference_path = execution.load_active(frozen.ACTIVE)
    expected = frozen.three.read(record['ledger'])['ledger']
    bundle = frozen.load_bundle()
    market, *_ = frozen.mix.long.long_inputs(bundle['days'], bundle['prices'], bundle['dividends'])
    market['SOXS'] = {row['date']: row for row in bundle['bars']}
    shocks = shock_history(bundle, market)
    prefix = {**bundle, 'days': [d for d in bundle['days'] if d <= PREFIX],
              'sample': [d for d in bundle['sample'] if d <= PREFIX],
              'bars': [r for r in bundle['bars'] if r['date'] <= PREFIX]}
    prefix_shocks = shock_history(prefix, market)
    folder = frozen.three.ROOT / 'research' / ('weather_v2_add_stress_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(cases=CASES, gap=GAP, exit_friction=EXIT_FRICTION, lookback=LOOKBACK,
        tail=TAIL, train_end=TRAIN_END, prefix=PREFIX, record=str(reference_path), record_sha256=sha(reference_path),
        cash_diagnostic='2019+ same mean opening overnight stress; retrospective only',
        inputs={**bundle['hashes'], **{str(p): sha(p) for p in FIXED_REFERENCE.glob('*_cap_block.json')}},
        code={str(p): sha(p) for p in (Path(__file__), Path(model.__file__), Path(execution.__file__),
            Path(__file__).with_name('weather_v2_stress_study.py'))}))
    print('OUTPUT ' + str(folder), flush=True)
    results, checks = {}, {}
    for scenario, (_, _, cash_yield) in frozen.base.SCENARIOS.items():
        books = replay_all(bundle, shocks, scenario)
        base = books['base']
        prefix_books = replay_all(prefix, prefix_shocks, scenario) if scenario == 'main' else {}
        if scenario == 'main':
            checks['v2'] = execution.verify_base(base['ledger'], expected)
        if scenario in ('main', 'stress'):
            fixed = frozen.three.read(FIXED_REFERENCE / f'{scenario}_cap_block.json')
            checks[f'fixed3_{scenario}'] = execution.verify_base(books['fixed3']['ledger'], fixed['ledger'])
        cases = {}
        for key, book in books.items():
            stats = metrics(book)
            if key != 'base':
                weight = match_active_weight(base, average_stress(book, training=True), training=True)
                cash = cash_control(base, weight, bundle['carry'] if cash_yield else {})
                stats['cash_control'] = {**metrics(cash), 'weight': 1 - weight}
                if 0 < stats['forward_average_stress'] <= average_stress(base, training=False):
                    matched = match_active_weight(base, stats['forward_average_stress'], training=False)
                    cash = cash_control(base, matched, bundle['carry'] if cash_yield else {})
                    diagnostic = metrics(cash)
                    assert math.isclose(diagnostic['forward_average_stress'], stats['forward_average_stress'], rel_tol=1e-12)
                    stats['matched_cash_diagnostic'] = {**diagnostic, 'weight': 1 - matched}
            if scenario == 'main':
                p = prefix_books[key]
                checks[key] = execution.verify_base(p['ledger'], [r for r in book['ledger'] if r['date'] <= PREFIX])
                assert p['caps'] == [r for r in book['caps'] if r['date'] <= PREFIX]
                save(folder, f'accounts/{key}.json', book)
            cases[key] = stats
            print(scenario, key, stats['windows']['full'], flush=True)
        results[scenario] = cases
    save(folder, 'results.json', results)
    save(folder, 'checks.json', checks)
    render(folder, results)


if __name__ == '__main__':
    main()
