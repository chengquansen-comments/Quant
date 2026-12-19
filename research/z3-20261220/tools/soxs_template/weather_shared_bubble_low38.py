"""Test a 38% intraday low from the prior closing peak on the shared bubble gate."""
import datetime as dt
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_shared_bubble_depth38 as close_ref
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe

base, early, mix, three, grid, ratio = (close_ref.base, close_ref.early, close_ref.mix, close_ref.three,
                                       close_ref.grid, close_ref.ratio)
SOURCE = three.ROOT / 'research/weather_shared_bubble_depth38_20261107T022822_468542Z'
VERSION = 'soxs-soxl-weather-shared-soxx-early38-low-75-25-v1'
DEPTH = .38


def low_release_path(bubble, closes, lows, volatility, sahm):
    armed, expiry, episode, peak = True, None, None, None
    observed, releases = {}, []
    for i, (day, row) in enumerate(bubble.items()):
        raw = row['bubble_raw']
        active = expiry is not None and i < expiry
        if not active and row['bubble_ready']:
            if not raw:
                armed = True
            elif armed:
                episode, expiry, active, armed, peak = day, i + 504, True, False, None
        low, close = lows.get(day), closes.get(day)
        if low is not None and close is not None and not 0 < low <= close:
            raise ValueError(f'SOXX_LOW_BAR_INVALID:{day}')
        dd = 1 - low / peak if active and low is not None and peak is not None else None
        if day in sahm:
            v, s = volatility.get(day), sahm[day]
            release = (active and dd is not None and dd + 1e-12 >= DEPTH and not raw
                       and s is not None and s < .50 and v is not None and v < .30)
            if release:
                expiry, active, armed = None, False, True
                releases.append(dict(date=day, episode=episode, drawdown=dd, qqq_vol=v, sahm=s))
            observed[day] = dict(episode=episode, active=active, released=release,
                drawdown=dd, peak=peak, soxx_low=low, bubble_raw=raw, sahm=s, qqq_vol=v)
        if active and close is not None:
            if day == episode:
                peak = close
            elif peak is not None:
                peak = max(peak, close)
    return observed, releases


def run():
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_hashes = base.read_spot(grid.SPOT)
    read_short = mix.sizes.previous.inputs
    source, captured = observe(read_short, {read_short: lambda v: (v['raw_risk'], v['tr'])})
    raw, returns = captured[read_short]
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = source
    features = ratio.grid.release_features(days, returns, raw)
    bundle, captured = observe(mix.long.long_inputs, {
        mix.long.long_inputs: lambda v: (v['bubble'], {'SOXX': v['tr'], 'SPY': v['index']['SPY']})
    }, days, prices, dividends)
    market, distributions, signals, cash_rate, long_checks, _ = bundle
    trace, histories = captured[mix.long.long_inputs]
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (protocol['start'], protocol['end'])
    first_spot = next(iter(spot))
    assert list(spot) == [d for d in sample if d >= first_spot]
    closes = {s: {d: market[s][d]['close'] for d in days} for s in ('SOXX', 'QQQ', 'SPY')}
    lows = {d: market['SOXX'][d]['low'] for d in days}
    sahm = {d: v['SOXX']['sahm'] for d, v in signals.items()}
    (latest_day, _, latest_hashes), captured = observe(early.latest_gate, {
        early.latest_gate: lambda v: (v['next_trace'], v['soxx'], v['qqq'], v['new'])
    }, grid.LATEST, trace, histories, closes, sahm)
    latest_trace, latest_soxx, latest_qqq, latest_input = captured[early.latest_gate]
    latest_sip = three.read(latest_input['evidence']['sip']['path'])
    recent_bar, = [b for b in latest_sip['bars']['SOXX'] if b['t'].startswith(latest_day)]
    assert recent_bar['c'] == latest_input['price']['SOXX']
    latest_low = recent_bar['l'] * latest_soxx[latest_day] / recent_bar['c']
    extended_sahm = {**sahm, latest_day: latest_input['sahm']}
    extended_vol = early.qqq_volatility(list(latest_qqq), latest_qqq)
    rule = close_ref.RULES['38']
    close_path, close_releases = grid.release_path(latest_trace, latest_soxx, extended_vol, extended_sahm, rule)
    low_path, low_releases = low_release_path(latest_trace, latest_soxx, {**lows, latest_day: latest_low},
                                             extended_vol, extended_sahm)
    signal_path = mix.sizes.SOURCE / 'signals.json'
    bridge = three.read(signal_path)['active']
    variants, audits = {}, {}
    for name, state, releases in (('close', close_path, close_releases), ('low', low_path, low_releases)):
        gates = {d: state[d]['active'] if d in state else trace[d]['bubble_active'] for d in days}
        levels = {s: ratio.shared.bubble_levels(days, rows, strict[s], bridge, gates, False)[1]
                  for s, rows in features.items()}
        config = {d: {s: {**r, 'bubble': gates[d]} for s, r in rows.items()} for d, rows in signals.items()}
        variants[name] = levels, config
        audits[name] = dict(releases=releases, latest=dict(date=latest_day, **state[latest_day]))
    audits['low']['latest']['exchange_low'] = recent_bar['l']

    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    spot_divs = {**distributions, 'SOXL': {d: v for d, v in distributions['SOXL'].items() if d < first_spot}}
    prev = dict(zip(sample[1:], sample))
    uncertain = (set(distributions['SOXL']) & set(spot)) | {first_spot}
    relative = three.relative_features(days, prices, ends)
    old_path, account_path = SOURCE / 'results.json', SOURCE / 'accounts/38.json'
    old = three.read(old_path)
    assert audits['close'] == old['gate']['38']
    archived = three.read(account_path)
    windows = dict(full=(start, end), fit=(start, '2023-12-31'), test=('2024-01-01', end),
        wave=('2026-06-23', end), year2022=('2022-01-01', '2022-12-31'), covid=('2020-02-19', '2020-04-30'))
    results, books = {}, {}
    for scenario, (neutral, slip, cash_yield) in base.SCENARIOS.items():
        dv = dividends['SOXS'] if neutral else {}
        cash = cash_rate if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = base.SHORT_FEE + slip, base.SPOT_FEE + slip
        cases = {}
        for name, (levels, config) in variants.items():
            shorts = [three.sleeve_account(mix.targets.direct.replay(
                bars, ends, relative, dv, forecasts, level, 1., base.FUNDING, slip)) for level in levels.values()]
            longs = [mix.long.replay(s, config, spot_market, spot_divs, cash, long_fee, {})[0] for s in three.SYMBOLS]
            if any(marks[prev[d]]['asset'] == 'SOXL' for marks in longs for d in uncertain):
                raise ValueError('SOXLB_HELD_ACROSS_UNVERIFIED_TOKEN_EVENT')
            inputs = base.pack(sample, [mix.short_marks(a, bars, sample) for a in shorts] + longs,
                               [short_fee] * 3 + [long_fee] * 3)
            portfolio, moves = base.replay(sample, inputs, (.75, .25))
            standalone, _ = base.replay(sample, inputs, (1., 0.))
            cases[name] = dict(portfolio={w: mix.measure(portfolio, *dates) for w, dates in windows.items()},
                               short={w: mix.measure(standalone, *dates) for w, dates in windows.items()},
                               rebalances=moves)
            if name == 'close':
                assert cases[name] == old['scenarios'][scenario]['38']
                if scenario == 'main':
                    assert dict(portfolio=portfolio, short=standalone) == archived
            if scenario == 'main':
                books[name] = dict(portfolio=portfolio, short=standalone)
        results[scenario] = cases
        print(scenario + ' complete', flush=True)

    evidence = (Path(__file__), SOURCE / 'protocol.json', old_path, account_path, signal_path)
    hashes = {**protocol['inputs'], **spot_hashes, **latest_hashes, **checked, **long_checks, **{str(p): sha(p) for p in evidence}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_shared_bubble_low38_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, start=start, end=end, version=VERSION,
        funding=base.FUNDING, goal=[.75, .25], threshold_pp=5, early_drawdown=DEPTH,
        drawdown_basis='current_session_low_over_prior_peak_close', decision_clock='completed_close',
        observed_on=latest_day))
    save(folder, 'results.json', dict(scenarios=results, gate=audits))
    for name, rows in books.items():
        save(folder, f'accounts/{name}.json', rows)
    lines = ['# 双腿共用 SOXX 盘中最低价 38% 提前解除', '',
        f'同窗 {start} 至 {end}。研究版本 {VERSION}。',
        '回撤以本轮此前最高收盘为分母、当天最低价为分子。当日收盘后四项同时确认，日内触线不跨日累计。',
        '组合 75/25、分层 5 点、SOXS 资金费 5.7%。空腿普通 25% 在月首复核。', '',
        '|成本情景|回撤口径|年化|最大回撤|Calmar|2022 收益|留后 Calmar|近期回撤|',
        '|---|---|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for name, row in cases.items():
            p, f = row['portfolio'], row['portfolio']['full']
            label = '最低价' if name == 'low' else '收盘价'
            lines.append(f'|{scenario}|{label}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                         f'{p["year2022"]["return_in_window"]:.2%}|{p["test"]["calmar"]:.3f}|{p["wave"]["drawdown"]:.2%}|')
    for name, value in audits.items():
        last = value['latest']
        lines.append(f'\n{name} 提前解除日 {", ".join(r["date"] for r in value["releases"]) or "无"}。'
                     f'{latest_day} 收盘观察期{"生效中" if last["active"] else "已解除"}。')
    lines += ['', '四情景复现收盘价 38% 版，主情景逐日一致。组合最大回撤使用收盘净值。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    run()
