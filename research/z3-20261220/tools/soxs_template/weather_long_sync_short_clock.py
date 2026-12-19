"""Replay SOXLB on the original short clock with proportional retreat sizing."""
import datetime as dt
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, xnys_calendar
from . import weather_short_sync_long_clock as prior
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

base, early, mix, three, grid, low, ratio = (prior.base, prior.early, prior.mix, prior.three,
                                           prior.grid, prior.low, prior.ratio)
SOURCE = three.ROOT / 'research/weather_short_sync_long_clock_20261107T025547_936026Z'
LABELS = dict(independent='原独立时机', synced_spot='同步比例，SOXLB 实价接续',
              synced_etf='同步比例，全程 SOXL 代理', synced_spot_gross='同步比例，SOXLB 实价＋毛分配敏感性')


def short_clock(account, start):
    before = {b['date']: a['short_shares'] for a, b in zip(account['ledger'], account['ledger'][1:])}
    events = {}
    for f in account['fills']:
        d, qty = f['execution_date'], f['quantity']
        if d < start:
            continue
        assert qty and d not in events and f['signal_date'] < d
        fraction = 0.
        if qty < 0:
            fraction = -qty / before[d]
            if not 0 < fraction <= 1 + 1e-9:
                raise ValueError(f'LONG_SYNC_INVALID_COVER_FRACTION:{d}')
            fraction = min(1., fraction)
        events[d] = dict(action='trim' if qty < 0 else 'add', fraction=fraction,
                         signal=f['signal_date'], source=f['reason'])
    return events


def replay_long(days, market, dividends, carry, fee, events, *, handoff=None, token_dividend=None, gross=False):
    cash, shares = 1., 0.
    marks, fills = {}, []
    units_at_record = units_at_handoff = 0.
    if token_dividend:
        record_close, payable, gross_rate = token_dividend
    for i, d in enumerate(days):
        bar = market[d]
        if not (all(math.isfinite(bar[k]) and bar[k] > 0 for k in ('open', 'high', 'low', 'close'))
                and bar['low'] <= min(bar['open'], bar['close']) <= max(bar['open'], bar['close']) <= bar['high']):
            raise ValueError(f'LONG_SYNC_INVALID_BAR:{d}')
        if i:
            gap = (dt.date.fromisoformat(d) - dt.date.fromisoformat(days[i - 1])).days
            cash *= 1 + carry[d] * gap / 365
        if d == handoff:
            units_at_handoff = shares
        cash += shares * dividends.get(d, 0.)
        if token_dividend and gross and d == payable:
            cash += units_at_record * gross_rate
        pre_notional = shares * bar['open']
        pre_nav = cash + pre_notional
        event = events.get(d)
        if event:
            if event['action'] == 'trim':
                amount = -pre_notional * event['fraction']
            else:
                amount = min(max(0., .99 * pre_nav - pre_notional), max(0., cash) / (1 + fee))
            if amount:
                cost = abs(amount) * fee
                cash -= amount + cost
                shares = 0. if event['action'] == 'trim' and event['fraction'] == 1. else shares + amount / bar['open']
                fills.append(dict(date=d, signal=event['signal'], source=event['source'], amount=amount, fee=cost,
                                  fraction=event['fraction'], asset='SOXLB' if handoff and d >= handoff else 'SOXL'))
        if token_dividend and d == record_close:
            units_at_record = shares
        nav, low_nav = cash + shares * bar['close'], cash + shares * bar['low']
        if not all(math.isfinite(v) and v > 0 for v in (pre_nav, nav, low_nav)) or cash < -1e-10 or shares < 0:
            raise ValueError(f'LONG_SYNC_NONPOSITIVE_ACCOUNT:{d}')
        marks[d] = dict(nav=nav, before_open=pre_nav, low_nav=low_nav, pre_notional=pre_notional,
                        asset='SOXL' if shares else None, quantity=shares)
    assert all(f['date'] in events and f['signal'] < f['date'] for f in fills)
    return marks, fills, dict(units_at_handoff=units_at_handoff, units_at_record=units_at_record)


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
    sahm = {d: v['SOXX']['sahm'] for d, v in signals.items()}
    soxx, qqq = ({d: market[s][d]['close'] for d in days} for s in ('SOXX', 'QQQ'))
    lows = {d: market['SOXX'][d]['low'] for d in days}
    observed, _ = low.low_release_path(trace, soxx, lows, early.qqq_volatility(days, qqq), sahm)
    signals = {d: {s: {**r, 'bubble': observed[d]['active']} for s, r in rows.items()} for d, rows in signals.items()}
    gate = {d: observed[d]['active'] if d in observed else trace[d]['bubble_active'] for d in days}
    signal_path = mix.sizes.SOURCE / 'signals.json'
    bridge = three.read(signal_path)['active']
    levels = {s: ratio.shared.bubble_levels(days, rows, strict[s], bridge, gate, False)[1]
              for s, rows in features.items()}
    relative = three.relative_features(days, prices, ends)
    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    etf_divs = distributions['SOXL']
    spot_divs = {**distributions, 'SOXL': {d: v for d, v in etf_divs.items() if d < first_spot}}
    action_path = mix.long.SOURCE.parent / 'raw/actions.json'
    actions = three.read(action_path)['corporate_actions']
    assert not any(first_spot <= x['ex_date'] <= end for kind in ('forward_splits', 'reverse_splits')
                   for x in actions.get(kind, ()))
    ex = '2026-09-22'
    assert set(etf_divs) & set(spot) == {ex}
    payment, = [r for r in actions['cash_dividends'] if r['ex_date'] == ex]
    record_close = xnys_calendar().previous_session(ex).date().isoformat()
    token_dividend = (record_close, payment['payable_date'], float(payment['rate']))
    assert record_close < token_dividend[1] and token_dividend[1] in spot and token_dividend[2] == etf_divs[ex]
    prior_spot_day = sample[sample.index(first_spot) - 1]
    old_path, account_path = SOURCE / 'results.json', SOURCE / 'accounts/baseline.json'
    old = three.read(old_path)['scenarios']
    archived = three.read(account_path)
    windows = dict(full=(start, end), test=('2024-01-01', end), year2018=('2018-01-01', '2018-12-31'),
                   year2022=('2022-01-01', '2022-12-31'), wave=('2026-06-23', end), spot=(first_spot, end))
    results, books, audits = {}, {}, {}
    for scenario, (neutral, slip, cash_yield) in base.SCENARIOS.items():
        dv = dividends['SOXS'] if neutral else {}
        carry = cash_rate if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = base.SHORT_FEE + slip, base.SPOT_FEE + slip
        accounts = {s: mix.targets.direct.replay(bars, ends, relative, dv, forecasts, level, 1., base.FUNDING, slip)
                    for s, level in levels.items()}
        shorts = [mix.short_marks(three.sleeve_account(a), bars, sample) for a in accounts.values()]
        events = {s: short_clock(a, start) for s, a in accounts.items()}
        independent = [mix.long.replay(s, signals, spot_market, spot_divs, carry, long_fee, {})[0]
                       for s in three.SYMBOLS]
        for marks in independent:
            assert marks[record_close]['asset'] != 'SOXL'
            assert marks[prior_spot_day]['asset'] != 'SOXL'
        synced_spot = {s: replay_long(sample, spot_market['SOXL'], spot_divs['SOXL'], carry, long_fee, events[s],
                                     handoff=first_spot, token_dividend=token_dividend) for s in three.SYMBOLS}
        synced_etf = {s: replay_long(sample, market['SOXL'], etf_divs, carry, long_fee, events[s]) for s in three.SYMBOLS}
        variants = {'independent': independent, 'synced_spot': [r[0] for r in synced_spot.values()],
                    'synced_etf': [r[0] for r in synced_etf.values()]}
        diagnostics = {s: audit for s, (_, _, audit) in synced_spot.items()}
        if any(a['units_at_record'] > 0 for a in diagnostics.values()):
            gross = {s: replay_long(sample, spot_market['SOXL'], spot_divs['SOXL'], carry, long_fee, events[s],
                                    handoff=first_spot, token_dividend=token_dividend, gross=True) for s in three.SYMBOLS}
            variants['synced_spot_gross'] = [r[0] for r in gross.values()]
        cases = {}
        for name, longs in variants.items():
            inputs = base.pack(sample, shorts + longs, [short_fee] * 3 + [long_fee] * 3)
            portfolio, moves = base.replay(sample, inputs, (.75, .25))
            standalone, _ = base.replay(sample, inputs, (0., 1.))
            cases[name] = dict(portfolio={w: mix.measure(portfolio, *dates) for w, dates in windows.items()},
                               long={w: mix.measure(standalone, *dates) for w, dates in windows.items()},
                               rebalances=moves)
            if name == 'independent':
                assert all(cases[name]['portfolio'][w] == old[scenario]['baseline']['portfolio'][w]
                           for w in ('full', 'test', 'year2018', 'year2022', 'wave'))
                if scenario == 'main':
                    assert portfolio == archived['portfolio']
            if scenario == 'main':
                books[name] = dict(portfolio=portfolio, long=standalone)
        results[scenario] = cases
        audits[scenario] = dict(sleeves=diagnostics, fills={s: fills for s, (_, fills, _) in synced_spot.items()})
        print(scenario + ' complete', flush=True)

    evidence = (Path(__file__), SOURCE / 'protocol.json', old_path, account_path, signal_path, action_path)
    hashes = {**protocol['inputs'], **spot_hashes, **checked, **long_checks, **{str(p): sha(p) for p in evidence}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_long_sync_short_clock_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, goal=[.75, .25],
        threshold_pp=5, funding=base.FUNDING, execution='same_open_as_actual_short_fill',
        trim='short_cover_fraction_times_existing_long_shares', add='raise_existing_long_to_99pct_open_NAV',
        spot_from=first_spot, handoff='one_ETF_proxy_share_to_one_SOXLB', token_dividend=token_dividend))
    save(folder, 'results.json', dict(scenarios=results, audits=audits))
    for name, book in books.items():
        save(folder, f'accounts/{name}.json', book)
    lines = ['# 长腿同步原空腿，按实际回补比例减仓', '',
        f'同窗 {start} 至 {end}。75/25、分层 5 点、SOXS 资金费 5.7%。',
        '空腿实际回补时，长腿按同一比例卖出自身持仓。空腿实际新增时，长腿同开盘按 99% 目标向上补差。',
        f'上市前用 SOXL 价格代理，{first_spot} 起用 SOXLB 现货。上市前代理库存按 1:1 单位接续，实价反映当时基差。',
        '若持仓跨代币分配记录，主结果按零代币分配，另列按底层毛分配、在底层付款日计现金等值的敏感性。', '',
        '|成本情景|方案|组合年化|最大回撤|Calmar|长腿年化|长腿回撤|留后 Calmar|2022 收益|近期回撤|SOXLB 覆盖段组合收益|',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for name, row in cases.items():
            p, l = row['portfolio'], row['long']['full']
            f = p['full']
            lines.append(f'|{scenario}|{LABELS[name]}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                         f'{l["cagr"]:.2%}|{l["drawdown"]:.2%}|{p["test"]["calmar"]:.3f}|'
                         f'{p["year2022"]["return_in_window"]:.2%}|{p["wave"]["drawdown"]:.2%}|{p["spot"]["return_in_window"]:.2%}|')
    lines += ['', '四情景复现原组合，主情景逐日净值一致。开盘同价成交及资金费均为研究近似。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
