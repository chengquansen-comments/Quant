"""Replay the v2 drawdown attribution and two-leg pressure budgets offline."""
import datetime as dt
import math
from pathlib import Path
import statistics
from types import FunctionType, SimpleNamespace

import numpy as np

from tools.data_center.storage import UTC, atomic_write
from . import weather_v2_execution as model, weather_v2_execution_study as execution
from .outer_research_study import save, sha


frozen = execution.frozen
ASSETS = ('SOXS', 'SOXL', 'SOXX', 'XSD', 'SMH', 'SPY')
LOOKBACK, TAIL = 252, 13
CASES = {
    'base60': ('60/40 对照', .60, {}),
    'base50': ('50/50 对照', .50, {}),
    'gap4': ('隔夜 4%', .60, {'overnight': .04}),
    'joint4_8': ('隔夜 4%／全日 8%', .60, {'overnight': .04, 'daily': .08}),
    'joint3_6': ('隔夜 3%／全日 6%', .60, {'overnight': .03, 'daily': .06}),
}
LEFT, RIGHT = execution.WINDOWS['d2022']
PREFIX = '2023-12-29'


def shock_history(bundle, market):
    daily, overnight, snapshots = [], [], {}
    for previous, day in zip(bundle['days'], bundle['days'][1:]):
        if any(previous not in market[a] or day not in market[a] for a in ASSETS):
            if day >= bundle['start']:
                raise ValueError(f'STRESS_INCOMPLETE_MARKET:{day}')
            daily.clear()
            overnight.clear()
            continue
        previous_prices = [market[a][previous]['close'] for a in ASSETS]
        for field, history in (('open', overnight), ('close', daily)):
            history.append([market[a][day][field] / p - 1
                            for a, p in zip(ASSETS, previous_prices, strict=True)])
        if len(daily) >= LOOKBACK and day >= bundle['previous'][bundle['start']]:
            snapshots[day] = dict(overnight=np.asarray(overnight[-LOOKBACK:]),
                                  daily=np.asarray(daily[-LOOKBACK:]))
    return snapshots


def risk_cut(losses, nav, fees):
    def pressure(scales):
        return max(float(np.partition(scales[0] * short + scales[1] * long, -TAIL)[-TAIL:].mean()) / budget
                   for budget, short, long in losses)

    initial = pressure((1., 1.))
    if initial <= nav:
        return None
    _, short, long = max(losses, key=lambda x: float(np.partition(x[1] + x[2], -TAIL)[-TAIL:].mean()) / x[0])
    tail = np.argpartition(short + long, -TAIL)[-TAIL:]
    dominant = int(short[tail].mean() < long[tail].mean())
    maximum = [float(i == dominant) for i in range(2)]
    if pressure([1 - cut for cut in maximum]) > nav - fees[dominant]:
        maximum = [1., 1.]

    low, high = 0., 1.
    for _ in range(34):
        mid = (low + high) / 2
        cut = [mid * share for share in maximum]
        if pressure([1 - share for share in cut]) > nav - sum(a * b for a, b in zip(cut, fees, strict=True)):
            low = mid
        else:
            high = mid
    cut = [high * share for share in maximum]
    remaining_nav = nav - sum(a * b for a, b in zip(cut, fees, strict=True))
    after = pressure([1 - share for share in cut]) / remaining_nav
    assert remaining_nav > 0 and after <= 1 + 1e-10
    return dict(cut=cut, dominant=dominant, before=initial / nav, after=after)


def trim(units, reserves, rows, fees, shocks, budgets):
    notionals = [u * row['post_notional'] for u, row in zip(units, rows, strict=True)]
    nav = math.fsum(u * row['post_trade'] + c for u, row, c in zip(units, rows, reserves, strict=True))
    weights = np.zeros(len(ASSETS))
    for amount, row in zip(notionals[3:], rows[3:], strict=True):
        if row['asset']:
            weights[ASSETS.index(row['asset'])] -= amount
    losses = [(budget, shocks[name][:, 0] * sum(notionals[:3]), shocks[name] @ weights)
              for name, budget in budgets.items()]
    leg_fees = [sum(notionals[i] * fees[i] for i in span) for span in (range(3), range(3, 6))]
    event = risk_cut(losses, nav, leg_fees)
    if event:
        event['fee'] = sum(c * f for c, f in zip(event['cut'], leg_fees, strict=True))
        event['covered_by_leg'] = [0., 0.]
        for i, row in enumerate(rows):
            share = event['cut'][i // 3]
            if not notionals[i] or not share:
                continue
            removed = units[i] * share
            fee = notionals[i] * share * fees[i]
            reserves[i] += removed * row['post_trade'] - fee
            units[i] -= removed
            event['covered_by_leg'][i // 3] += notionals[i] * share / nav
        event['covered'] = sum(event['covered_by_leg']) * nav
        # A cash-only sleeve carries no stress exposure or trading fee.
        after_nav = math.fsum(u * row['post_trade'] + c for u, row, c in zip(units, rows, reserves, strict=True))
        assert math.isclose(after_nav + event['fee'], nav, rel_tol=1e-12)
    return event


def replay(bundle, shocks, scenario, short_weight, budgets):
    config = SimpleNamespace(GOAL=(short_weight, 1 - short_weight), EQUAL=model.v2.EQUAL,
                             BAND=model.v2.BAND, allocate=model.v2.allocate)
    trace = []

    def portfolio(days, parts, blocked, deploy, fees, clock, mode):
        day_iter = iter(days)
        previous_units = [w / 3 for w in config.GOAL for _ in config.EQUAL]

        def at_open(units, reserves, rows, fees, _before, _mode):
            nonlocal previous_units
            day = next(day_iter)
            prior = bundle['previous'][day]
            if budgets:
                for i in range(3, 6):
                    row = rows[i]
                    if reserves[i] and row['post_notional'] > row['pre_notional']:
                        units[i] += reserves[i] / (row['post_trade'] + fees[i] * row['post_notional'])
                        reserves[i] = 0.
            event = trim(units, reserves, rows, fees, shocks[prior], budgets) if budgets and prior in shocks else None
            overnight = [previous_units[i] * (row['pre_trade'] - (parts[i][prior]['nav'] if trace else 1.))
                         for i, row in enumerate(rows)]
            intraday = [u * (row['nav'] - row['post_trade']) for u, row in zip(units, rows, strict=True)]
            before_open = math.fsum(u * row['pre_trade'] for u, row in zip(previous_units, rows, strict=True))
            before_open += trace[-1]['reserve'] if trace else 0.
            after_open = math.fsum(u * row['post_trade'] + c for u, row, c in zip(units, rows, reserves, strict=True))
            trace.append(dict(date=day, overnight=[sum(overnight[:3]), sum(overnight[3:])],
                              intraday=[sum(intraday[:3]), sum(intraday[3:])],
                              open_friction=after_open - before_open, reserve=math.fsum(reserves),
                              long_assets=[row['asset'] for row in rows[3:]]))
            previous_units = list(units)
            return event

        # Inject the isolated opening overlay without changing the frozen controllers or ledger.
        run = FunctionType(model.portfolio.__code__, {**model.portfolio.__globals__, 'v2': config, 'limit_short': at_open})
        return run(days, parts, blocked, deploy, fees, clock, mode)

    engine = SimpleNamespace(short_replay=model.short_replay, long_replay=model.long_replay, portfolio=portfolio)
    run = FunctionType(execution.replay.__code__, {**execution.replay.__globals__, 'model': engine})
    book = run(bundle, scenario, 'open', None, {}, None)
    previous_nav = 1.
    for row, part in zip(book['ledger'], trace, strict=True):
        change = math.fsum(part['overnight'] + part['intraday'] + [part['open_friction']])
        assert row['date'] == part['date'] and math.isclose(previous_nav + change, row['nav'], rel_tol=1e-12)
        previous_nav = row['nav']
    return book, trace


def attribution(book, trace):
    nav = {r['date']: r['nav'] for r in book['ledger']}
    peak = nav[LEFT]
    rows = [r for r in trace if LEFT < r['date'] <= RIGHT]
    parts = {k: [sum(r[k][i] for r in rows) / peak for i in range(2)] for k in ('overnight', 'intraday')}
    parts['open_friction'] = sum(r['open_friction'] for r in rows) / peak
    parts['total'] = nav[RIGHT] / peak - 1
    assert math.isclose(sum(parts['overnight'] + parts['intraday']) + parts['open_friction'],
                        parts['total'], abs_tol=1e-12)
    return parts, rows


def report(folder, results, attribution2022, first_signal):
    lines = ['# 半导体晴雨 v2 双腿压力预算研究', '',
             '同窗 2017-01-03 至 2026-11-05。四种成本沿用原 v2。压力估值使用次开盘前已完成的 252 日配对 ETF 收益，'
             '取最差 13 个场景均值。资金只在原策略获准增加同腿仓位时重新部署，开盘同价计成交与回补摩擦。',
             f'第一个具备完整压力历史的执行日为 {first_signal}。', '',
             '## 60/40 的 2022 年末峰谷归因', '',
             f'{LEFT} 收盘至 {RIGHT} 收盘。各项按起始峰值净值归一，隔夜盯市含资金费、分配与利息。', '',
             '| 归因 | SOXS 空腿 | 晴雨长腿 | 组合 |', '|---|---:|---:|---:|']
    for key, label in (('overnight', '隔夜'), ('intraday', '盘中')):
        short, long = attribution2022[key]
        lines.append(f'| {label} | {short:+.2%} | {long:+.2%} | {short + long:+.2%} |')
    lines += [f"| 开盘交易与调资摩擦 | — | — | {attribution2022['open_friction']:+.2%} |",
              f"| 总变化 | — | — | {attribution2022['total']:+.2%} |", '',
              '## 回放结果', '',
              '| 情景 | 方案 | 年化 | 最大收盘回撤 | Calmar | 最深 5% 日均回撤 | 日内不利价压力 | 2022 固定段回撤 | 近期回撤 | 压力减仓日 |',
              '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for key, stat in cases.items():
            m = stat['metrics']
            full = m['full']
            lines.append(f"| {scenario} | {CASES[key][0]} | {full['cagr']:.2%} | {full['drawdown']:.2%} | "
                         f"{full['calmar']:.3f} | {stat['tail_drawdown']:.2%} | {stat['adverse_vs_prior_close_peak']:.2%} | "
                         f"{m['d2022']['drawdown']:.2%} | {m['recent']['drawdown']:.2%} | {stat['cap_fills']} |")
    lines += ['', '压力预算是基于历史场景的开盘估计。真实隔夜跳空发生在下次开盘前，ETF 历史代理也不含真实保证金或强平。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode())


def check_solver():
    high = np.full(LOOKBACK, .09)
    low = np.full(LOOKBACK, .01)
    for dominant, (short, long) in enumerate(((high, low), (low, high))):
        event = risk_cut([(.08, short, long)], 1., [.001, .001])
        assert event['dominant'] == dominant and event['cut'][1 - dominant] == 0.
    event = risk_cut([(.08, high, high)], 1., [.001, .001])
    assert event['cut'][0] == event['cut'][1] > 0
    assert risk_cut([(.08, low, low)], 1., [.001, .001]) is None


def main():
    check_solver()
    record, _, pointer = execution.load_active(frozen.ACTIVE)
    source = frozen.three.read(Path(record['ledger']))['ledger']
    bundle = frozen.load_bundle()
    market, *_ = frozen.mix.long.long_inputs(bundle['days'], bundle['prices'], bundle['dividends'])
    market = {**market, 'SOXS': {row['date']: row for row in bundle['bars']}}
    shocks = shock_history(bundle, market)
    first_signal = next(d for d in bundle['sample'] if bundle['previous'][d] in shocks)
    prefix = {**bundle, 'sample': [d for d in bundle['sample'] if d <= PREFIX],
              'days': [d for d in bundle['days'] if d <= PREFIX],
              'bars': [r for r in bundle['bars'] if r['date'] <= PREFIX]}
    prefix_shocks = shock_history(prefix, market)
    folder = frozen.three.ROOT / 'research' / ('weather_v2_stress_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    print(f'OUTPUT {folder}', flush=True)
    save(folder, 'protocol.json', dict(version=record['id'], active_sha256=sha(pointer), start=bundle['start'],
                                       end=bundle['end'], cases=CASES, lookback=LOOKBACK, tail=TAIL,
                                       first_execution=first_signal, prefix=PREFIX, inputs=bundle['hashes'],
                                       code={str(p): sha(p) for p in (Path(__file__), Path(model.__file__),
                                                                    Path(execution.__file__))}))
    official, _ = replay(bundle, shocks, 'main', .75, {})
    checks = {'official': execution.verify_base(official['ledger'], source)}
    results = {}
    for scenario in ('main', 'stress', 'zero_cash', 'raw_main'):
        results[scenario] = {}
        for name, (_, weight, budgets) in CASES.items():
            book, trace = replay(bundle, shocks, scenario, weight, budgets)
            stat = execution.score(book)
            peak, dd = 1., []
            for row in book['ledger']:
                peak = max(peak, row['nav'])
                dd.append(1 - row['nav'] / peak)
            stat['tail_drawdown'] = statistics.mean(sorted(dd)[-math.ceil(len(dd) * .05):])
            stat['cut_by_leg'] = [sum(e['covered_by_leg'][i] > 0 for e in book['caps']) for i in range(2)]
            if scenario == 'main':
                if name == 'base60':
                    assert math.isclose(stat['metrics']['full']['drawdown'], .38611897707914045, abs_tol=1e-11)
                    attribution2022, daily = attribution(book, trace)
                    save(folder, 'attribution_2022.json', dict(summary=attribution2022, days=daily))
                short, _ = replay(prefix, prefix_shocks, scenario, weight, budgets)
                checks[name] = execution.verify_base(short['ledger'], [r for r in book['ledger'] if r['date'] <= PREFIX])
                assert short['caps'] == [r for r in book['caps'] if r['date'] <= PREFIX]
                save(folder, f'accounts/{name}.json', dict(ledger=book['ledger'], caps=book['caps']))
            results[scenario][name] = stat
            print(scenario, name, stat['metrics']['full'], flush=True)
    save(folder, 'results.json', results)
    save(folder, 'checks.json', checks)
    report(folder, results, attribution2022, first_signal)
    return folder


if __name__ == '__main__':
    main()
