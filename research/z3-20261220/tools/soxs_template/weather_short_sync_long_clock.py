"""Replay SOXS sizing on the matching long sleeve's three-times execution opens."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_shared_bubble_low38 as low
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

base, early, mix, three, grid, ratio = low.base, low.early, low.mix, low.three, low.grid, low.ratio
SOURCE = three.ROOT / 'research/weather_shared_bubble_low38_20261107T023711_127807Z'
LABELS = dict(baseline='现有独立时机', sync='同开盘同步，从零仓起步', sync_inherited='同开盘同步，继承期初 SOXS 空头')


def long_clock(fills, marks):
    events = {}
    held = False
    for fill in fills:
        if fill['asset'] != 'SOXL':
            continue
        day = fill['date']
        after = marks[day]['asset'] == 'SOXL'
        if fill['amount'] > 0 and not held and after:
            action = 'attack'
        elif fill['amount'] < 0 and held and not after:
            action = 'retreat'
        else:
            assert held and after
            action = 'adjust'
        assert day not in events and fill['signal_date'] < day
        events[day] = dict(action=action, long_signal=fill['signal_date'])
        held = after
    return events


def synced_short(bars, events, levels, dividends, annual_funding, slip, prefix=()):
    ledger, fills = list(prefix), []
    assert all(r['date'] == bars[i]['date'] for i, r in enumerate(ledger))
    cash, shares = (ledger[-1]['cash'], ledger[-1]['short_shares']) if ledger else (20000., 0.)
    borrow = annual_funding * 365.25 / 365
    for i in range(len(ledger), len(bars)):
        bar = bars[i]
        day = bar['date']
        if not (all(math.isfinite(bar[k]) and bar[k] > 0 for k in ('open', 'high', 'low', 'close'))
                and bar['low'] <= min(bar['open'], bar['close']) <= max(bar['open'], bar['close']) <= bar['high']):
            raise ValueError(f'SOXS_SYNC_INVALID_BAR:{day}')
        prior = ledger[-1] if ledger else None
        funding, distribution, fee = 0., 0., 0.
        if prior is not None:
            gap = (dt.date.fromisoformat(day) - dt.date.fromisoformat(prior['date'])).days
            assert gap > 0
            funding = shares * prior['close'] * borrow * gap / 365.25
            distribution = shares * dividends.get(day, 0.)
            cash -= funding + distribution
        open_nav = cash - shares * bar['open']
        event = events.get(day)
        if open_nav <= 0:
            return dict(ledger=ledger, fills=fills, failed=dict(date=day, stage='before_open',
                equity=open_nav, shares=shares, mark=bar['open'], long_event=event))
        if event:
            assert prior is not None and event['long_signal'] <= prior['date']
            if event['action'] == 'retreat':
                fraction = max(.25, levels[prior['date']])
                qty = -shares * fraction
            else:
                fraction = None
                qty = max(0., prior['nav'] / prior['close'] - shares)
            if qty:
                execution = bar['open'] * (1 - slip if qty > 0 else 1 + slip)
                fee = abs(qty) * execution * base.SHORT_FEE
                cash += qty * execution - fee
                shares = max(0., shares + qty)
                fills.append(dict(execution_date=day, sizing_date=prior['date'], long_signal=event['long_signal'],
                    action=event['action'], quantity=qty, execution_price=execution, fee=fee, cover_fraction=fraction))
        nav = cash - shares * bar['close']
        low_nav = cash - shares * bar['high']
        after_open = cash - shares * bar['open']
        if min(nav, low_nav, after_open) <= 0:
            stage, equity, mark = ('after_open', after_open, bar['open']) if after_open <= 0 else (
                'intraday', low_nav, bar['high'])
            return dict(ledger=ledger, fills=fills, failed=dict(date=day, stage=stage, equity=equity,
                shares=shares, mark=mark, long_event=event))
        ledger.append(dict(date=day, cash=cash, short_shares=shares, close=bar['close'], nav=nav,
                           exposure=shares * bar['close'] / nav, fee=fee, borrow_charge=funding,
                           distribution_charge=distribution, cash_interest=0., intraday_low_nav=low_nav))
    assert all(f['execution_date'] in events and f['sizing_date'] < f['execution_date'] for f in fills)
    return dict(status='PASS_PRICE_PROXY', ledger=ledger, fills=fills, pending=None, failed=None)


def run():
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_hashes = base.read_spot(grid.SPOT)
    read_short = mix.sizes.previous.inputs
    source, captured = observe(read_short, {read_short: lambda v: (v['raw_risk'], v['tr'])})
    raw, returns = captured[read_short]
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = source
    features = ratio.grid.release_features(days, returns, raw)
    bundle, captured = observe(mix.long.long_inputs, {mix.long.long_inputs: lambda v: v['bubble']},
                               days, prices, dividends)
    market, distributions, signals, cash_rate, long_checks, _ = bundle
    trace = captured[mix.long.long_inputs]
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (protocol['start'], protocol['end'])
    first_spot = next(iter(spot))
    assert list(spot) == [d for d in sample if d >= first_spot]
    sahm = {d: r['SOXX']['sahm'] for d, r in signals.items()}
    soxx, qqq = ({d: market[s][d]['close'] for d in days} for s in ('SOXX', 'QQQ'))
    lows = {d: market['SOXX'][d]['low'] for d in days}
    observed, releases = low.low_release_path(trace, soxx, lows, early.qqq_volatility(days, qqq), sahm)
    signals = {d: {s: {**r, 'bubble': observed[d]['active']} for s, r in rows.items()} for d, rows in signals.items()}
    gate = {d: observed[d]['active'] if d in observed else trace[d]['bubble_active'] for d in days}
    signal_path = mix.sizes.SOURCE / 'signals.json'
    bridge = three.read(signal_path)['active']
    levels = {s: ratio.shared.bubble_levels(days, rows, strict[s], bridge, gate, False)[1]
              for s, rows in features.items()}
    relative = three.relative_features(days, prices, ends)
    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    spot_divs = {**distributions, 'SOXL': {d: n for d, n in distributions['SOXL'].items() if d < first_spot}}
    prev = dict(zip(sample[1:], sample))
    uncertain = (set(distributions['SOXL']) & set(spot)) | {first_spot}
    old_path, account_path = SOURCE / 'results.json', SOURCE / 'accounts/low.json'
    old = three.read(old_path)
    assert releases == old['gate']['low']['releases']
    archived = three.read(account_path)
    windows = dict(full=(start, end), year2018=('2018-01-01', '2018-12-31'),
        after_start=('2018-01-01', end), test=('2024-01-01', end),
        wave=('2026-06-23', end), year2022=('2022-01-01', '2022-12-31'), covid=('2020-02-19', '2020-04-30'))
    results, books, audits = {}, {}, {}
    for scenario, (neutral, slip, cash_yield) in base.SCENARIOS.items():
        dv = dividends['SOXS'] if neutral else {}
        cash = cash_rate if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = base.SHORT_FEE + slip, base.SPOT_FEE + slip
        long_data = {s: mix.long.replay(s, signals, spot_market, spot_divs, cash, long_fee, {}) for s in three.SYMBOLS}
        longs = [marks for marks, _ in long_data.values()]
        if any(marks[prev[d]]['asset'] == 'SOXL' for marks in longs for d in uncertain):
            raise ValueError('SOXLB_HELD_ACROSS_UNVERIFIED_TOKEN_EVENT')
        clocks = {s: long_clock(fills, marks) for s, (marks, fills) in long_data.items()}
        baseline = {s: mix.targets.direct.replay(bars, ends, relative, dv, forecasts, level, 1., base.FUNDING, slip)
                    for s, level in levels.items()}
        variants = {'baseline': baseline}
        for name, inherit in (('sync', False), ('sync_inherited', True)):
            variants[name] = {s: synced_short(bars, clocks[s], levels[s], dv, base.FUNDING, slip,
                [r for r in baseline[s]['ledger'] if r['date'] < start] if inherit else ())
                for s in three.SYMBOLS}
        cases = {}
        for name, sleeves in variants.items():
            failed = {s: a['failed'] for s, a in sleeves.items() if a.get('failed') is not None}
            if name != 'baseline':
                audits.setdefault(scenario, {})[name] = {s: a['fills'] for s, a in sleeves.items()}
            if failed:
                cases[name] = dict(status='NONPOSITIVE_EQUITY', failed=failed)
                continue
            shorts = [mix.short_marks(three.sleeve_account(a), bars, sample) for a in sleeves.values()]
            inputs = base.pack(sample, shorts + longs, [short_fee] * 3 + [long_fee] * 3)
            portfolio, moves = base.replay(sample, inputs, (.75, .25))
            standalone, _ = base.replay(sample, inputs, (1., 0.))
            cases[name] = dict(status='PASS',
                portfolio={w: mix.measure(portfolio, *dates) for w, dates in windows.items()},
                short={w: mix.measure(standalone, *dates) for w, dates in windows.items()},
                min_intraday=min(r['intraday_lower_bound'] for r in portfolio + standalone),
                max_sleeve_exposure=max(r['exposure'] for a in sleeves.values() for r in a['ledger'] if r['date'] >= start),
                fills=sum(f['execution_date'] >= start for a in sleeves.values() for f in a['fills']))
            if name == 'baseline':
                ref = old['scenarios'][scenario]['low']
                assert all(cases[name]['portfolio'][w] == ref['portfolio'][w] for w in ('full', 'test', 'wave', 'year2022', 'covid'))
                assert all(cases[name]['short'][w] == ref['short'][w] for w in ('full', 'test', 'wave', 'year2022', 'covid'))
                assert moves == ref['rebalances']
                if scenario == 'main':
                    assert dict(portfolio=portfolio, short=standalone) == archived
            if scenario == 'main':
                books[name] = dict(portfolio=portfolio, short=standalone)
        results[scenario] = cases
        print(scenario + ' complete', flush=True)

    evidence = (Path(__file__), SOURCE / 'protocol.json', old_path, account_path, signal_path)
    hashes = {**protocol['inputs'], **spot_hashes, **checked, **long_checks, **{str(p): sha(p) for p in evidence}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_short_sync_long_clock_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, funding=base.FUNDING, goal=[.75, .25],
        threshold_pp=5, execution='same_open_as_corresponding_long_triple_fill', sizing='previous_close',
        retreat_min_cover=.25, attack_target=1., min_nav='strictly_positive_each_sleeve'))
    save(folder, 'results.json', dict(scenarios=results))
    save(folder, 'synced_fills.json', audits)
    for name, book in books.items():
        save(folder, f'accounts/{name}.json', book)
    lines = ['# 短腿同步长腿三倍仓成交时机', '',
        f'同窗 {start} 至 {end}。75/25、SOXS 资金费 5.7%、38% 最低价泡沫口径。',
        '长腿三倍档实际买卖开盘决定短腿交易机会。短腿按上个收盘计算数量，退出回补至少 25%，若当时短腿达到 75% 或全平档则取高。',
        '长腿重入或三倍仓常规成交时，短腿仅在空头名义低于本份净值 100% 时补差。组合资金按原每日 5 点再平衡。',
        '同步主版本从零仓起步，另列继承原期初 SOXS 空头的敏感性。任何份额净值非正即判失败。', '',
        '|成本情景|方案|组合年化|最大回撤|Calmar|2022 收益|留后 Calmar|空腿年化|空腿最大回撤|',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for name, row in cases.items():
            if row['status'] != 'PASS':
                first = min(row['failed'].items(), key=lambda x: x[1]['date'])
                lines.append(f'|{scenario}|{LABELS[name]}|非正权益|{first[0]} {first[1]["date"]}|—|—|—|—|—|')
                continue
            p, s = row['portfolio'], row['short']['full']
            f = p['full']
            lines.append(f'|{scenario}|{LABELS[name]}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                         f'{p["year2022"]["return_in_window"]:.2%}|{p["test"]["calmar"]:.3f}|'
                         f'{s["cagr"]:.2%}|{s["drawdown"]:.2%}|')
    lines += ['', '四情景复现 38% 原版。历史同开盘成交和资金费采用研究近似。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
