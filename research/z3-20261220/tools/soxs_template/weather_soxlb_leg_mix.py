"""Reprice the daily layered allocation with 5.7% SOXS funding and SOXLB spot."""
import argparse
import datetime as dt
import math
from pathlib import Path
import statistics

from tools.data_center.storage import UTC, atomic_write
from . import weather_portfolio_weight_band as layered
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha

mix, three, EQUAL = layered.mix, layered.three, layered.EQUAL
FUNDING = .057
SPOT_FEE = .001
SHORT_FEE = .00036
THRESHOLD = .05 + 1e-12
SOURCE = three.ROOT / 'research/weather_portfolio_weight_band_20261106T220623_569003Z'
REGISTRY = three.ROOT / 'research_champions'
SCENARIOS = {'main': (True, .001, True), 'zero_cash': (True, .001, False),
             'stress': (True, .003, False), 'raw_main': (False, .001, True)}


def rebalance(values, cost_exposure, goal):
    short, long = math.fsum(values[:3]), math.fsum(values[3:])
    values = list(values)
    counts = [0, 0, 0]
    if abs(short / math.fsum(values) - goal[0]) > THRESHOLD:
        desired = [v / short * goal[0] for v in values[:3]] + [v / long * goal[1] for v in values[3:]]
        net, _ = mix.net_transfer(values, desired, cost_exposure, 1.)
        values = [net * w for w in desired]
        counts[0] = 1
    total = math.fsum(values)
    for i, span in enumerate((slice(0, 3), slice(3, 6))):
        part = values[span]
        if max(abs(v / total - goal[i] / 3) for v in part) > THRESHOLD:
            net, _ = mix.net_transfer(part, EQUAL, cost_exposure[span], 1.)
            values[span] = [net / 3] * 3
            counts[i + 1] = 1
    return values, counts


def replay(days, marks, goal):
    units = [weight / 3 for weight in goal for _ in EQUAL]
    counts = [0, 0, 0]
    rows = []
    for day, (opening, close, low, cost_exposure) in zip(days, marks, strict=True):
        values = [u * p for u, p in zip(units, opening, strict=True)]
        after, events = rebalance(values, cost_exposure, goal)
        if any(events):
            units = [v / p for v, p in zip(after, opening, strict=True)]
            counts = [a + b for a, b in zip(counts, events, strict=True)]
        nav = math.fsum(u * p for u, p in zip(units, close, strict=True))
        bound = min(math.fsum(values), math.fsum(after),
                    math.fsum(u * p for u, p in zip(units, low, strict=True)))
        if min(nav, bound) <= 0:
            raise ValueError(f'SOXL_BSTOCKS_MIX_NONPOSITIVE:{day}')
        rows.append(dict(date=day, nav=nav, intraday_lower_bound=bound))
    return rows, counts


def pack(days, sleeves, fees):
    marks = []
    for day in days:
        rows = [s[day] for s in sleeves]
        opening, close, low = ([r[key] for r in rows] for key in ('before_open', 'nav', 'low_nav'))
        exposure = [fee * r['pre_notional'] / value for fee, r, value in zip(fees, rows, opening, strict=True)]
        marks.append((opening, close, low, exposure))
    return marks


def read_spot(path):
    manifest = three.read(path)
    session_path = path.parent / 'sessions.json'
    hashes = {r['path']: r['sha256'] for r in manifest['requests']}
    hashes.update({str(path): sha(path), str(session_path): manifest['sessions_sha256']})
    verify_hashes(hashes)
    rows = three.read(session_path)
    assert manifest['symbol'] == 'SOXLBUSDT' and len(rows) == manifest['sessions']
    assert (next(iter(rows)), next(reversed(rows))) == (manifest['first'], manifest['end'])
    return rows, hashes


def run(spot_manifest):
    pointer = three.read(REGISTRY / 'current.json')
    champion_path = REGISTRY / pointer['record']
    assert pointer['sha256'] == sha(champion_path)
    champion = three.read(champion_path)
    assert champion['id'] == pointer['id'] == 'soxs-soxl-weather-layered-daily-75-25-band5-v1'
    verify_hashes(champion['frozen_evidence'])
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_checks = read_spot(spot_manifest)
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = mix.sizes.previous.inputs()
    market, distributions, signals, carry, long_checks, _ = mix.long.long_inputs(days, prices, dividends)
    sample = list(signals)
    start, end = sample[0], sample[-1]
    first_spot = next(iter(spot))
    assert (start, end) == (champion['from_date'], champion['through_date'])
    assert list(spot) == [day for day in sample if day >= first_spot]
    gaps = {key: [spot[d][key] / market['SOXL'][d][key] - 1 for d in spot] for key in ('open', 'close')}
    price_audit = {key: dict(median_abs=statistics.median(map(abs, gap)), max_abs=max(map(abs, gap)))
                   for key, gap in gaps.items()}
    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    spot_dividends = {**distributions, 'SOXL': {d: n for d, n in distributions['SOXL'].items() if d < first_spot}}
    signal_path = mix.sizes.SOURCE / 'signals.json'
    active = three.read(signal_path)['active']
    levels = {s: {d: max(1. if v['extra_active'] else .25 if v['original_active'] else 0.,
                         .75 if active[d] else 0.) for d, v in rows.items()} for s, rows in strict.items()}
    relative = three.relative_features(days, prices, ends)

    def short_marks(funding, slip, neutral):
        dv = dividends['SOXS'] if neutral else {}
        sleeves = [three.sleeve_account(mix.targets.direct.replay(
            bars, ends, relative, dv, forecasts, levels[s], 1., funding, slip)) for s in three.SYMBOLS]
        seed = [next(r for r in reversed(a['ledger']) if r['date'] < start)['nav'] for a in sleeves]
        assert max(seed) == min(seed)
        return [mix.short_marks(a, bars, sample) for a in sleeves]

    old_funding = float(three.read(three.FUNDING)['symbols']['SOXSUSDT']['annual_short_cost_rate'])
    old_fee = SHORT_FEE + .001
    old_long = [mix.long.replay(s, signals, market, distributions, carry, old_fee, {})[0] for s in three.SYMBOLS]
    old_marks = pack(sample, short_marks(old_funding, .001, True) + old_long, [old_fee] * 6)
    reproduced, counts = replay(sample, old_marks, (.75, .25))
    archived = three.read(SOURCE / 'accounts/5.json')['ledger']
    assert [r['date'] for r in reproduced] == [r['date'] for r in archived]
    assert all(math.isclose(a['nav'], b['nav'], rel_tol=1e-10) for a, b in zip(reproduced, archived, strict=True))
    assert counts == [20, 12, 3]

    scenarios, ledgers = {}, {}
    for scenario, (neutral, slip, cash_yield) in SCENARIOS.items():
        cash = carry if cash_yield else dict.fromkeys(sample, 0.)
        short_fee, long_fee = SHORT_FEE + slip, SPOT_FEE + slip
        long_sleeves = []
        for s in three.SYMBOLS:
            spot_marks, spot_fills = mix.long.replay(s, signals, spot_market, spot_dividends, cash, long_fee, {})
            etf_marks, etf_fills = mix.long.replay(s, signals, market, distributions, cash, long_fee, {})
            if any(spot_marks[d]['asset'] == 'SOXL' for d in spot) or any(
                    f['asset'] == 'SOXL' and f['date'] >= first_spot for f in spot_fills):
                raise ValueError('SOXLB_ACTIVE_HOLDINGS_REQUIRE_TOKEN_DISTRIBUTION_VALIDATION')
            assert spot_marks == etf_marks and spot_fills == etf_fills
            long_sleeves.append(spot_marks)
        marks = pack(sample, short_marks(FUNDING, slip, neutral) + long_sleeves, [short_fee] * 3 + [long_fee] * 3)
        outcomes = {}
        for short_pct in range(101):
            rows, moves = replay(sample, marks, (short_pct / 100, (100 - short_pct) / 100))
            outcomes[str(short_pct)] = dict(
                full=mix.measure(rows, start, end), fit=mix.measure(rows, start, '2023-12-31'),
                test=mix.measure(rows, '2024-01-01', end), spot_window=mix.measure(rows, first_spot, end),
                wave=mix.measure(rows, '2026-06-23', end), rebalances=moves,
                minimum_intraday_equity=min(r['intraday_lower_bound'] for r in rows))
            if scenario == 'main':
                ledgers[short_pct] = rows
        scenarios[scenario] = outcomes
        print(scenario + ' complete', flush=True)

    def robust_fit(short_pct):
        differences = [cases[str(short_pct)]['fit']['calmar'] - cases['75']['fit']['calmar']
                       for cases in scenarios.values()]
        return min(differences), math.fsum(differences)

    selected = max(range(101), key=robust_fit)
    full_best = max(range(101), key=lambda p: scenarios['main'][str(p)]['full']['calmar'])
    evidence = (Path(__file__), champion_path, signal_path)
    hashes = {**protocol['inputs'], **champion['frozen_evidence'], **checked, **long_checks, **spot_checks,
              **{str(p): sha(p) for p in evidence}}
    verify_hashes(hashes)
    folder = three.ROOT / 'research' / ('weather_soxlb_leg_mix_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=hashes, parent=champion['id'], start=start, end=end,
        short_funding_annual_nominal=FUNDING, spot_fee=SPOT_FEE, short_fee=SHORT_FEE, threshold_pp=5,
        scenarios=SCENARIOS, spot_proxy_before=first_spot, inside_weights=EQUAL,
        fit_end='2023-12-31', holdout_start='2024-01-01', cash_carry_main='lagged_3m_treasury'))
    save(folder, 'results.json', dict(scenarios=scenarios, selected=selected, full_best=full_best,
        spot=dict(first=first_spot, sessions=len(spot), held_days=0, fills=0, gaps=price_audit)))
    for p in sorted({75, selected, full_best}):
        save(folder, f'accounts/{p}.json', ledgers[p])
    lines = ['# SOXS 5.7% 资金费和 SOXLB 现货腿间配比', '',
        f'回测 {start} 至 {end}。SOXLB 真实现货覆盖 {first_spot} 至 {end} 共 {len(spot)} 个美股常规交易日。',
        '长腿三倍档在上市前用 SOXL ETF 日线代理，上市后用 SOXLB/USDT 常规交易时段价格。实际覆盖期三份均无三倍仓持仓或成交，故该段没有实现 SOXLB 策略收益。',
        '空腿每个情景都按年化 5.7% 的空仓名义资金费。长腿统一按现货单边 10bp 手续费估算，加主情景 10bp 滑点。资金再分配按两腿各自费率计。',
        '主情景延用三月期美债代理长腿现金，另测零现金利息、较高滑点和不做 SOXS 分配中性化。长腿现货不计合约资金费。',
        '分层每日全仓 5 点门槛和腿内三等分沿用，腿间比例从 0/100 至 100/0 按 1 点扫。训练截至 2023-12-31，2024 年起留后。',
        '', '|空腿 / 长腿|全期年化|最大回撤|Calmar|留后年化|留后回撤|留后 Calmar|近期回撤|',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for p in sorted(set(range(0, 101, 5)) | {selected, full_best}):
        r = scenarios['main'][str(p)]
        f, t = r['full'], r['test']
        lines.append(f'|{p}/{100-p}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                     f'{t["cagr"]:.2%}|{t["drawdown"]:.2%}|{t["calmar"]:.3f}|{r["wave"]["drawdown"]:.2%}|')
    lines += ['', f'训练四情景稳健 Calmar 档为 {selected}/{100-selected}。主情景全期最高 Calmar 为 {full_best}/{100-full_best}。',
              '原冠军账本逐日复现。开盘标记成交、资金费年化近似和 USD/USDT 近似用于研究。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    print('COMPLETE ' + str(folder), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('spot_manifest', type=Path)
    run(parser.parse_args().spot_manifest.resolve())
