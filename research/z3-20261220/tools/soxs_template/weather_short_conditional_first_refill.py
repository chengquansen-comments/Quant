"""Attribute post-defense SOXS refills and test weaker-market first-fill caps."""
import datetime as dt
import math
from pathlib import Path
import statistics

from tools.data_center.storage import UTC, atomic_write
from . import weather_short_calendar_free_release as daily
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

base, early, mix, three, grid = daily.base, daily.early, daily.mix, daily.three, daily.grid
policy = daily.rearm.policy
SOURCE = three.ROOT / 'research/weather_short_calendar_free_20261107T004301_096202Z'
HOLDOUT = '2024-01-01'
RULES = {'monthly': ('monthly', 1.), 'clean9': ('clean9', 1.), 'equity7_20': ('equity7_20', 1.),
         'weak50': ('equity7_20', .50), 'weak75': ('equity7_20', .75)}


def first_refill_fraction(row, weak_fraction):
    return 1. if row['qqq_above'] and row['year_ratio'] >= 1. else weak_fraction


def replay(bars, ends, price, dividends, forecasts, levels, ordinary, features, fund, slip, weak_fraction):
    days = [b['date'] for b in bars]
    entries = {d: levels[d] for p, d in zip([None] + days[:-1], days, strict=True)
               if levels[d] > levels.get(p, 0.)}
    gated = {d: {**r, 'base_restore_allowed': r['base_restore_allowed'] and not levels[d]}
             for d, r in price.items() if d in levels}
    foundation = policy.foundation_controller(dict(foundation='relative70'), price, {}, ends)
    core = policy.ml_controller('cut25', forecasts, gated, ends, days)
    was_active, due, pending_first = False, False, False
    last_shares, last_quantity = None, 0.

    def apply(day, close, shares, nav, pending, state):
        nonlocal was_active, due, pending_first, last_shares, last_quantity
        if last_shares is not None:
            delta = shares - last_shares
            if not math.isclose(delta, last_quantity, rel_tol=1e-9, abs_tol=1e-8):
                raise ValueError('SOXS_FIRST_REFILL_NOT_RECONCILED')
            if pending_first and delta > 1e-12:
                due = False
        active = ordinary[day]
        if active:
            due = False
        elif was_active:
            due = True
        order = foundation(day, close, shares, nav, pending, state)
        wanted = shares * entries.get(day, 0.)
        if wanted > max(0., -order['quantity'] if order else 0.):
            order = dict(quantity=-wanted, reason='WEATHER_COVER', signal_date=day, signal_close=close)
        if levels[day] and order and order['quantity'] > 0:
            order = None
        if due and order and order['reason'] == 'REFILL' and order['quantity'] > 0:
            fraction = first_refill_fraction(features[day], weak_fraction)
            if fraction < 1:
                order = {**order, 'quantity': order['quantity'] * fraction, 'first_refill_fraction': fraction}
        accepted = core(day, close, shares, nav, order, state)
        if levels[day] and accepted and accepted['quantity'] > 0:
            raise ValueError('SOXS_FIRST_REFILL_RISK_BYPASS')
        pending_first = bool(due and accepted and accepted['reason'] == 'REFILL' and accepted['quantity'] > 0)
        was_active, last_shares = active, shares
        last_quantity = accepted['quantity'] if accepted else 0.
        return accepted

    return policy.simulate(bars, ends, parameters={'base_target': 1.}, shock_trigger=.15, shock_cut=.1,
        trade_start=three.START, borrow=fund * 365.25 / 365, extra_slippage=slip,
        dividends=dividends, risk_control=apply)


def daily_carry(bars, dividends, funding):
    costs = [0.]
    for prev, bar in zip(bars, bars[1:]):
        gap = (dt.date.fromisoformat(bar['date']) - dt.date.fromisoformat(prev['date'])).days
        costs.append(costs[-1] + prev['close'] * funding * gap / 365 + dividends.get(bar['date'], 0.))
    return costs


def lot_labels(bars, carry, index, quantity, execution, fee, nav, horizon):
    if index + horizon > len(bars):
        return None
    path = bars[index:index + horizon]
    charges = [quantity * (carry[i] - carry[index]) + fee for i in range(index, index + horizon)]
    pnl = (quantity * (execution - path[-1]['close']) - charges[-1]) / nav
    adverse = max(0., max((quantity * (r['high'] - execution) + cost) / nav
                          for r, cost in zip(path, charges, strict=True)))
    return dict(pnl=pnl, adverse=adverse)


def recovery_events(days, bars, carry, account, states, raw, features, start):
    ledger = account['ledger']
    index = {d: i for i, d in enumerate(days)}
    assert [r['date'] for r in ledger] == days
    refills = {f['signal_date']: f for f in account['fills'] if f['reason'] == 'REFILL'}
    assert len(refills) == sum(f['reason'] == 'REFILL' for f in account['fills'])
    events = []
    active, last_raw, event = False, None, None
    for i, d in enumerate(days):
        soft = states[d]
        if raw[d]:
            last_raw = d
        if soft:
            if event and 'fill' not in event:
                event['relocked'] = d
            event = None
        elif active and d >= start:
            event = dict(release=d, last_raw=last_raw, release_index=i)
            events.append(event)
        active = soft
        if event is None or 'fill' in event or d not in refills:
            continue
        fill = refills[d]
        j = index[fill['execution_date']]
        assert j == i + 1
        old, current = ledger[i], ledger[j]
        opening_nav = (old['cash'] + current['cash_interest'] - current['borrow_charge']
                       - current['distribution_charge'] - old['short_shares'] * bars[j]['open'])
        if opening_nav <= 0:
            raise ValueError('SOXS_FIRST_REFILL_OPEN_EQUITY')
        q, px, fee = (fill[k] for k in ('quantity', 'execution_price', 'fee'))
        event['fill'] = dict(signal=d, date=days[j], index=j, shares=q, execution=px, fee=fee,
            opening_nav=opening_nav, notional_to_nav=q * px / opening_nav, sessions_after_release=j - event['release_index'],
            weak=first_refill_fraction(features[d], .5) < 1.,
            fraction=fill.get('first_refill_fraction', 1.),
            day5=lot_labels(bars, carry, j, q, px, fee, opening_nav, 5),
            day10=lot_labels(bars, carry, j, q, px, fee, opening_nav, 10))
    return events


def summarize_events(sleeves):
    events = [r for rows in sleeves.values() for r in rows if r['release'] >= HOLDOUT]
    fills = [r['fill'] for r in events if 'fill' in r]
    result = dict(releases=len(events), fills=len(fills), weak_fills=sum(f['weak'] for f in fills),
                  median_wait=statistics.median(f['sessions_after_release'] for f in fills) if fills else None)
    for horizon in ('day5', 'day10'):
        complete = [f[horizon] for f in fills if f[horizon] is not None]
        result[horizon] = dict(n=len(complete), positive=sum(r['pnl'] > 0 for r in complete),
            median_pnl=statistics.median(r['pnl'] for r in complete) if complete else None,
            median_adverse=statistics.median(r['adverse'] for r in complete) if complete else None)
    return result


def matched_timing(monthly_policy, adaptive_policy, bars, carry):
    pairs = []
    for s, baseline in monthly_policy.items():
        other = {x['last_raw']: x for x in adaptive_policy[s] if x['release'] >= HOLDOUT}
        for a in baseline:
            b = other.get(a['last_raw'])
            if a['release'] < HOLDOUT or not b or 'fill' not in a or 'fill' not in b:
                continue
            first, second = a['fill'], b['fill']
            j, k = first['index'], second['index']
            timing = dict(sleeve=s, anchor=a['last_raw'], monthly=first['date'], adaptive=second['date'],
                          delay_sessions=k - j, monthly_earlier_pnl=None, adaptive_earlier_pnl=None)
            if j != k:
                initial, end = (first, k) if j < k else (second, j)
                start = initial['index']
                pnl = (initial['shares'] * (initial['execution'] - bars[end]['open'] - carry[end] + carry[start])
                       - initial['fee']) / initial['opening_nav']
                timing['monthly_earlier_pnl' if j < k else 'adaptive_earlier_pnl'] = pnl
            pairs.append(timing)
    return pairs


def run():
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_hashes = base.read_spot(grid.prior.SPOT)
    read_short = mix.sizes.previous.inputs
    source, captured = observe(read_short, {read_short: lambda v: (v['raw_risk'], v['tr'])})
    raw, returns = captured[read_short]
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = source
    features = grid.release_features(days, returns, raw)
    ordinary = {name: {s: grid.release_schedule(days, features[s], ends, daily.rearm.reason.CONTROLS[name])
                        for s in three.SYMBOLS} for name in ('monthly', 'clean9')}
    ordinary['equity7_20'] = {s: daily.adaptive_schedule(days, raw[s], {
        d: r['qqq_above'] and r['year_ratio'] >= 1. for d, r in rows.items()}, 7, 20) for s, rows in features.items()}
    signal_path = mix.sizes.SOURCE / 'signals.json'
    bridge = three.read(signal_path)['active']
    levels = {name: {s: {d: max(1. if strict[s][d]['extra_active'] else 0., .75 if bridge[d] else 0.,
                              .25 if state[d] else 0.) for d in days} for s, state in sleeves.items()}
              for name, sleeves in ordinary.items()}
    bundle, captured = observe(mix.long.long_inputs, {mix.long.long_inputs: lambda v: v['bubble']},
                               days, prices, dividends)
    market, distributions, signals, cash_rate, long_checks, _ = bundle
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (protocol['start'], protocol['end'])
    first_spot = next(iter(spot))
    assert list(spot) == [d for d in sample if d >= first_spot]
    sahm = {d: r['SOXX']['sahm'] for d, r in signals.items()}
    soxx, qqq = ({d: market[s][d]['close'] for d in days} for s in ('SOXX', 'QQQ'))
    bubble, _ = early.bubble_path(captured[mix.long.long_inputs], soxx, early.qqq_volatility(days, qqq), sahm, early=True)
    signals = {d: {s: {**r, 'bubble': bubble[d]['active']} for s, r in v.items()} for d, v in signals.items()}
    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    spot_divs = {**distributions, 'SOXL': {d: n for d, n in distributions['SOXL'].items() if d < first_spot}}
    prev = dict(zip(sample[1:], sample))
    uncertain = (set(distributions['SOXL']) & set(spot)) | {first_spot}
    relative = three.relative_features(days, prices, ends)
    old_path = SOURCE / 'results.json'
    old = three.read(old_path)['scenarios']
    windows = dict(full=(start, end), fit=(start, '2023-12-31'), test=(HOLDOUT, end),
        wave=('2026-06-23', end), year2018=('2018-01-01', '2018-12-31'), year2022=('2022-01-01', '2022-12-31'))
    yearly = {str(y): (f'{y}-01-01', min(end, f'{y}-12-31')) for y in range(2024, 2027)}
    results, books, episodes = {}, {}, {}
    for scenario, (neutral, slip, cash_yield) in base.SCENARIOS.items():
        dv = dividends['SOXS'] if neutral else {}
        cash = cash_rate if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = base.SHORT_FEE + slip, base.SPOT_FEE + slip
        longs = [mix.long.replay(s, signals, spot_market, spot_divs, cash, long_fee, {})[0] for s in three.SYMBOLS]
        if any(marks[prev[d]]['asset'] == 'SOXL' for marks in longs for d in uncertain):
            raise ValueError('SOXLB_HELD_ACROSS_UNVERIFIED_TOKEN_EVENT')
        cases = {}
        for name, (clock, cap) in RULES.items():
            shorts, capped = [], 0
            if scenario == 'main':
                episodes[name] = {}
                carry = daily_carry(bars, dv, base.FUNDING)
            for s, level in levels[clock].items():
                a = replay(bars, ends, relative, dv, forecasts, level, ordinary[clock][s],
                           features[s], base.FUNDING, slip, cap)
                if cap == 1:
                    assert a == mix.targets.direct.replay(bars, ends, relative, dv, forecasts,
                                                          level, 1., base.FUNDING, slip)
                shorts.append(mix.short_marks(three.sleeve_account(a), bars, sample))
                capped += sum(f['execution_date'] >= start and 'first_refill_fraction' in f for f in a['fills'])
                if scenario == 'main':
                    episodes[name][s] = recovery_events(days, bars, carry, a, ordinary[clock][s], raw[s], features[s], start)
            inputs = base.pack(sample, shorts + longs, [short_fee] * 3 + [long_fee] * 3)
            rows, _ = base.replay(sample, inputs, (.75, .25))
            cases[name] = {w: mix.measure(rows, *dates) for w, dates in {**windows, **yearly}.items()}
            cases[name].update(capped=capped, min_equity=min(row['intraday_lower_bound'] for row in rows))
            if cap == 1:
                assert all(cases[name][w] == old[scenario][name][w] for w in windows)
                if scenario == 'main':
                    assert rows == three.read(SOURCE / 'accounts' / f'{name}.json')
            if scenario == 'main':
                books[name] = rows
        results[scenario] = cases
        print(scenario + ' complete', flush=True)

    timing = matched_timing(episodes['monthly'], episodes['equity7_20'], bars,
                            daily_carry(bars, dividends['SOXS'], base.FUNDING))
    attribution = {name: summarize_events(rows) for name, rows in episodes.items()}
    evidence = (Path(__file__), SOURCE / 'protocol.json', old_path, signal_path,
                *(SOURCE / 'accounts' / f'{name}.json' for name in ('monthly', 'clean9', 'equity7_20')))
    hashes = {**protocol['inputs'], **spot_hashes, **checked, **long_checks, **{str(p): sha(p) for p in evidence}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_short_conditional_refill_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, funding=base.FUNDING,
        goal=[.75, .25], threshold_pp=5, variants=RULES, holdout=HOLDOUT,
        weak='QQQ_not_above_MA200_or_sleeve_below_MA200', timing_match='same_sleeve_and_last_raw_risk_day'))
    save(folder, 'results.json', dict(scenarios=results, holdout_attribution=attribution, matched_timing=timing))
    save(folder, 'episodes.json', episodes)
    for name, rows in books.items():
        save(folder, f'accounts/{name}.json', rows)
    labels = dict(monthly='月首', clean9='连续 9 日', equity7_20='双年线 7／20 日',
                  weak50='7／20＋弱修复首笔 50%', weak75='7／20＋弱修复首笔 75%')
    lines = ['# SOXS 解除后首笔补空逐笔归因与弱修复限额', '',
        f'同窗 {start} 至 {end}，2024 年起留后。75/25，SOXS 年化资金费 5.7%。',
        '只在普通防守解除后第一笔实际周度补空时检查双年线。较弱时按缺口的 50% 或 75% 执行。',
        '逐笔以解除至重新入险之间首笔普通补空为样本，匹配键为同尺和解除前最后一个原始入险日。',
        '五日和十日损益按首笔新增空仓假定持有至窗口末日，按开盘前净值归一，含费用、资金费和分配款。属于归因标签。', '',
        '|成本情景|方案|全期年化|最大回撤|Calmar|留后年化|留后回撤|留后 Calmar|2018 回撤|限额成交|',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for name, row in cases.items():
            f, t = row['full'], row['test']
            lines.append(f'|{scenario}|{labels[name]}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                         f'{t["cagr"]:.2%}|{t["drawdown"]:.2%}|{t["calmar"]:.3f}|{row["year2018"]["drawdown"]:.2%}|'
                         f'{row["capped"]}|')
    lines += ['', '三组旧对照在四情景复现，主情景逐日一致。逐笔匹配与期限损益见结果和事件账本。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
