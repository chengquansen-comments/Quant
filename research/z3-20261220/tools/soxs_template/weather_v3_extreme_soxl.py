"""Test funded SOXL shorts during extreme semiconductor declines in V3."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_leg_reset3_champion as champion
from .current_independent_monitor import load_active
from .outer_research_study import save, sha


GAUGES = ('SOXX', 'XSD', 'SMH')
VARIANTS = {'strong_defense': 1., 'defensive_breakdown': .25}
DRAWDOWN = .10
BUDGET = .20
ETF_BORROW = .05


def extreme_days(days, market):
    closes = {s: [market[s][d]['close'] for d in days] for s in GAUGES}
    result = set()
    for i, day in enumerate(days[199:], 199):
        weak = {s for s, p in closes.items()
                if p[i] < math.fsum(p[i-199:i+1]) / 200
                and p[i] / max(p[i-19:i+1]) <= 1 - DRAWDOWN}
        if 'SOXX' in weak and len(weak) >= 2:
            result.add(day)
    return result


def add_short(days, original, planned, positions, marks, trades, funding, dividends, slip, fee, borrow):
    units, cash, quantity = 1., 0., 0.
    previous_day = None
    active = False
    series, events = {}, []
    for day in days:
        bar, row = marks[day], original[day]
        if quantity:
            if day in funding:
                cash += quantity * funding[day][0]
            else:
                gap = (dt.date.fromisoformat(day) - dt.date.fromisoformat(previous_day)).days
                cash -= quantity * (marks[previous_day]['close'] * borrow * gap / 365.25
                                    + dividends.get(day, 0.))
        opening = units * row['before_open'] + cash - quantity * bar['open']
        exposure = units * row['pre_notional'] + quantity * bar['open']
        assert math.isfinite(opening) and opening > 0, ('SOXL_OPEN_NAV', day)
        signal = planned.get(day)
        if quantity and signal is None:
            price = trades.get(day, bar['open']) * (1 + slip)
            cost = quantity * price * fee
            cash -= quantity * price + cost
            events.append(dict(date=day, signal_date=previous_day, side='cover',
                               quantity=quantity, price=price, fee=cost))
            units += cash / row['before_open']
            cash, quantity = 0., 0.
        elif signal is not None and not active:
            idle = max(0., opening - units * positions[day])
            price = trades.get(day, bar['open']) * (1 - slip)
            quantity = BUDGET * idle / max(price, bar['open'])
            if quantity:
                cost = quantity * price * fee
                cash += quantity * price - cost
                events.append(dict(date=day, signal_date=signal, side='short', quantity=quantity,
                                   price=price, fee=cost, notional=quantity * price, available=idle))
        active = signal is not None
        before_funding = cash
        cash += quantity * funding.get(day, (0., 0.))[1]
        nav = units * row['nav'] + cash - quantity * bar['close']
        low = units * row['low_nav'] + min(cash, before_funding) - quantity * bar['high']
        assert math.isfinite(nav) and min(nav, low, units) > 0, ('SOXL_CLOSING_NAV', day)
        series[day] = dict(nav=nav, before_open=opening, low_nav=low, pre_notional=exposure)
        previous_day = day
    assert all(r['signal_date'] < r['date'] for r in events)
    return series, events


def check_account():
    days = ['2026-01-02', '2026-01-05', '2026-01-06']
    base = dict.fromkeys(days, dict(nav=1., before_open=1., pre_notional=0., low_nav=1.))
    marks = dict(zip(days, (dict(open=10., high=10., close=10.),
                           dict(open=10., high=10., close=8.),
                           dict(open=8., high=8., close=8.)), strict=True))
    arguments = (dict.fromkeys(days, 0.), marks, {}, {}, {}, 0., 0., 0.)
    assert add_short(days, base, {}, *arguments) == (base, [])
    rows, events = add_short(days, base, {days[1]: days[0]}, *arguments)
    assert rows[days[0]] == base[days[0]]
    assert math.isclose(rows[days[1]]['nav'], 1.04)
    assert math.isclose(rows[days[2]]['nav'], 1.04)
    assert [r['side'] for r in events] == ['short', 'cover']


def metrics(ledger, windows):
    result = champion.full.score(ledger, windows)
    for key, (start, end) in windows.items():
        peak, drawdown = 1., 0.
        for row in ledger:
            if row['date'] < start:
                peak = row['nav']
            elif row['date'] <= end:
                drawdown = max(drawdown, 1 - row['intraday_lower_bound'] / peak)
                peak = max(peak, row['nav'])
        result[key]['intraday_bound_drawdown'] = drawdown
    return result


def run():
    v2, full, parent = champion.v2, champion.full, champion.parent
    record, _, record_path = load_active(champion.ACTIVE, version=champion.VERSION)
    bundle = champion.load_bundle()
    days = bundle['sample']
    assert (days[0], days[-1]) == (record['from_date'], record['through_date'])
    stamp = dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    folder = v2.three.ROOT / 'research' / f'weather_v3_extreme_soxl_{stamp}'
    windows = dict(full=(days[0], days[-1]), through2023=(days[0], '2023-12-29'),
                   since2024=('2024-01-01', days[-1]),
                   native=(full.FIRST, days[-1]), covid=('2020-02-19', '2020-04-30'),
                   bear2022=('2022-01-01', '2022-12-31'), recent=('2026-10-05', days[-1]))
    costs = {s: dict(v3=cost, soxl_fee=v2.base.SHORT_FEE, slippage=cost[1],
                     etf_borrow=ETF_BORROW, etf_pay_distributions=cost[0])
             for s, cost in v2.base.SCENARIOS.items()}
    save(folder, 'protocol.json', dict(
        baseline=record['id'], baseline_sha256=sha(record_path),
        strategy_id={k: f"{record['id']}-soxl-{k.replace('_', '-')}" for k in VARIANTS},
        parameters=dict(baseline=record['parameters'], minimum_weather=VARIANTS,
                        proxy_entry_budget=BUDGET, drawdown=DRAWDOWN, lookback=20, trend_ma=200,
                        gauges=GAUGES, soxx_required=True, min_confirmations=2),
        windows=windows, costs=costs, initial_equity=1., data_visibility=dict(
            signal='已完成的 SIP 收盘，使用已冻结的复权历史', contract_from=full.FIRST,
            as_of=days[-1], source_hashes={**bundle['hashes'], **bundle['native_hashes'],
                                          **record['evidence'], str(Path(__file__)): sha(__file__)}),
        execution='次交易日开盘成交。空腿暂停新增时，以扣除原 SOXS 开盘成交后名义的闲置权益为基数，'
                  '首次拨 20% 做空 SOXL。持续期间按股数持有，退出收益回到同份净值。沿用 V3 开盘调资和储备。'
                  '合约段使用实际开盘成交、标记价和资金费，之前使用 ETF 开盘、分配款和固定借券费代理。',
        scoring='沿用 V3 的同窗复利、年化、收盘与日内下界回撤、Calmar。'))
    print('RUN', folder, flush=True)
    try:
        check_account()
        archived = v2.three.read(record['ledger'])
        extreme = extreme_days(bundle['days'], bundle['market'])
        marks = {**bundle['etf_soxl'], **bundle['native_marks']['SOXL']}
        trades = bundle['native_trades']['SOXL']
        funding = bundle['native_funding']['SOXL']
        results = {}
        for scenario, (neutral, slip, _) in v2.base.SCENARIOS.items():
            inputs = champion.scenario_inputs(bundle, scenario)
            baseline = champion.fixed_replay(bundle, inputs)
            standard = full.score(baseline['ledger'], {k: windows[k] for k in record['scenarios'][scenario]})
            assert standard == record['scenarios'][scenario]
            if scenario == 'main':
                assert baseline == archived
            cases = {'v3': dict(metrics=metrics(baseline['ledger'], windows))}
            parts, blocked, deploy, fees = parent.portfolio_inputs(days, inputs)
            for name, minimum in VARIANTS.items():
                sleeves, fills = list(parts), {}
                for i, symbol in enumerate(parent.two.GAUGES):
                    statuses = inputs['native_status'][symbol]
                    planned = {}
                    for day in days:
                        signal = bundle['previous'][day]
                        risk = statuses[signal]
                        if signal in extreme and not risk['new_allowed'] and risk['weather'] >= minimum:
                            planned[day] = signal
                    history = inputs['accounts'][symbol]['ledger']
                    seed = next(r['nav'] for r in reversed(history) if r['date'] < days[0])
                    positions = {r['date']: r['post_notional'] / seed for r in history if r['date'] >= days[0]}
                    sleeves[i], fills[symbol] = add_short(days, parts[i], planned, positions, marks, trades,
                        funding, bundle['etf_dividends']['SOXL'] if neutral else {}, slip,
                        v2.base.SHORT_FEE, ETF_BORROW)
                book = champion.portfolio()(days, sleeves, blocked, deploy, fees)
                entries = [r for rows in fills.values() for r in rows if r['side'] == 'short']
                first = min((r['date'] for r in entries), default='9999-12-31')
                # Matching before entry also detects accidental changes to baseline costs or cash.
                assert all(a == b for a, b in zip(book['ledger'], baseline['ledger'], strict=True) if a['date'] < first)
                assert all(r['signal_date'] in extreme and r['notional'] <= BUDGET * r['available'] + 1e-12
                           for r in entries)
                cases[name] = dict(metrics=metrics(book['ledger'], windows), entries=len(entries),
                    contract_entries=sum(r['date'] >= full.FIRST for r in entries),
                    contract_covers=sum(r['date'] >= full.FIRST and r['side'] == 'cover'
                                        for rows in fills.values() for r in rows),
                    entry_dates=sorted({r['date'] for r in entries}))
                if scenario in ('main', 'stress'):
                    save(folder, f'{scenario}_{name}_ledger.json', dict(book=book, soxl_fills=fills))
            results[scenario] = cases
            print(scenario, 'verified', flush=True)
        result = dict(protocol_sha256=sha(folder/'protocol.json'), extreme_days=sorted(extreme & set(days)),
                      results=results)
        labels = dict(v3='原 V3', strong_defense='三尺强防守加深跌', defensive_breakdown='空腿防守加深跌')
        lines = ['# 半导体晴雨 V3 极端行情做空 SOXL', '',
                 f'回放 {days[0]} 至 {days[-1]}。{full.FIRST} 起使用实际合约行情及资金费。',
                 '空腿用原仓位之外的闲置权益，单次投入该部分的 20%。',
                 '窗口含既有重叠持仓，次开盘执行，全期策略资金持续复利。', '',
                 '| 成本 | 方案 | 全期年化 | 全期收盘回撤 | Calmar | 2022 收益 | 合约段收益 | 开空笔数 |',
                 '|---|---|---:|---:|---:|---:|---:|---:|']
        for scenario, cases in results.items():
            for name, row in cases.items():
                m = row['metrics']
                lines.append(f"| {scenario} | {labels[name]} | {m['full']['cagr']:.2%} | "
                             f"{m['full']['drawdown']:.2%} | {m['full']['calmar']:.3f} | "
                             f"{m['bear2022']['return_in_window']:.2%} | {m['native']['return_in_window']:.2%} | "
                             f"{row.get('entries', 0)} |")
        atomic_write(folder/'report.md', ('\n'.join(lines) + '\n').encode())
        save(folder, 'results.json', result)
        print('COMPLETE', folder, flush=True)
    except Exception as error:
        save(folder, 'failed_run.json', dict(error=type(error).__name__, detail=str(error),
                                             protocol_sha256=sha(folder/'protocol.json')))
        raise


if __name__ == '__main__':
    run()
