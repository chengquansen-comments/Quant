"""Frozen parameter sensitivity study for the D1 SOXL intraday short."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from itertools import product
import math
from pathlib import Path
from types import FunctionType

from tools.data_center.storage import UTC, atomic_write, expected_sessions
from . import d1_entry_hours as hours, d1_intraday as d1, d1_inputs as sip
from . import dual_tactical_indicators as basis, dual_tactical_shorts as direct
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


STUDY = 'd1_parameter_study'
SOURCE = hours.SOURCE
EARLY = 'd1_prior_dates_20261124T034413_171164Z'
CASE = 'daily_sector_SOXL'
BASE = dict(window=(0, 180), lookback=20, edge=0., rsi=(35, 50), z=(-2., -.5), hist_runs=2,
            stop=.12, take_profit=(.08, .12))


def grid():
    cases = {'original': BASE}
    for field, options in dict(window=((0, 45), (0, 60), (0, 90), (0, 120), (0, 240), (15, 180), (30, 180)),
            lookback=(5, 10, 15), edge=(.01, .02, .04), rsi=((30, 50), (35, 45), (35, 55), (40, 50)),
            z=((-2.5, -.5), (-1.5, -.5), (-2., -.25), (-2., -.75)), hist_runs=(1, 3),
            stop=(.06, .08, .10, .16), take_profit=((.06, .08), (.06, .10), (.08, .08), (.08, .10), (.10, .14), (.12, .16))).items():
        for i, value in enumerate(options, 1):
            cases[f'{field}_{i}'] = {**BASE, field: value}
    for end, stop, tp in product((60, 90), (.08, .10), ((.06, .08), (.08, .10), BASE['take_profit'])):
        name = f'combo_{end}_SL{stop:.0%}_TP{tp[0]:.0%}-{tp[1]:.0%}'
        cases[name] = dict(BASE, window=(0, end), stop=stop, take_profit=tp)
    return cases


def entry(market, features, relative, params):
    if relative >= -params['edge']:
        return None
    bars = market['minutes']
    opening, close = bars[0]['time'], bars[-1]['time'] + direct.MIN
    start, end = params['window']
    cutoff = min(opening + end*direct.MIN, close - 30*direct.MIN)
    for t in range(opening + start*direct.MIN + basis.FIVE, cutoff+1, basis.FIVE):
        now, prior = features[t], features[t-basis.FIVE]
        if (params['z'][0] <= now['z'] <= params['z'][1]
                and params['rsi'][0] <= now['rsi'] <= params['rsi'][1] and now['rsi'] < prior['rsi']
                and now['macd'] < 0 and now['hist'] < 0
                and all(features[t-i*basis.FIVE]['hist'] < features[t-(i+1)*basis.FIVE]['hist']
                        for i in range(params['hist_runs']))):
            return (t-opening)//direct.MIN
    return None


def close_returns(daily, days, lookbacks):
    calendar = expected_sessions('us_equity', sip.DAILY_START, direct.CASE)
    returns = {}
    for day in days:
        index = calendar.index(day)-1
        for n in lookbacks:
            before, recent = calendar[index-n], calendar[index]
            returns[day, n] = (math.log(daily['SOXX'][recent]/daily['SOXX'][before])
                               - math.log(daily['QQQ'][recent]/daily['QQQ'][before]))
    return returns


def scanner(params):
    scan = local_variant(direct.scan_day, 'target = .08 if gap>=GAP else .12',
                         'target = profit[0] if gap>=GAP else profit[1]',
                         {'STOP': params['stop'], 'profit': params['take_profit'],
                          'entry_order': lambda market, rule: market['entries'].get(rule)})

    def run(markets, rule, assets, nav, **costs):
        if markets['SOXL']['entries'][rule] is None:
            return dict(close_equity=nav, intraday_low=nav, peak_gross=0.), []
        return scan(markets, rule, assets, nav, **costs)

    return run


def early_input(folder):
    calendar = direct.mark_inputs.schedule('2026-07-01', '2026-07-28')
    previous, *days = calendar
    _, rows, hashes = direct.mark_inputs._archive('SOXL', '2026-07', None)
    path = direct.trade_inputs.QUOTES/'raw'/'SOXLUSDT-1m-2026-07.zip'
    checksum = path.with_name(path.name+'.CHECKSUM')
    trade = {r['time']: r for r in direct.trade_inputs.trades_with_volume(
        [path.read_bytes(), checksum.read_bytes()], path.name)}
    hashes.update({str(p): sha(p) for p in (path, checksum)})
    fund = {r['fundingTime']: float(r['fundingRate'])*float(r['markPrice']) for r in read_json(folder/'funding.json')}
    mark = {r['time']: r for r in rows}
    output = {}
    for day in days:
        start, end = calendar[day]
        output[day] = {'SOXL': dict(previous_close=mark[calendar[previous][1]-direct.MIN]['close'],
            minutes=[{**mark[t], 'trade_open': trade[t]['open'], 'trades': trade[t]['trades']}
                     for t in range(start, end, direct.MIN)], funding={t: v for t, v in fund.items() if start <= t < end})}
        previous = day
    cutoff = calendar[days[-1]][1]
    prices = {t+direct.MIN: r['close'] for t, r in mark.items() if t<cutoff and (t+direct.MIN)%basis.FIVE == 0}
    return output, basis.technicals(prices), hashes


def decorate(markets, features, daily, params):
    decorated = {}
    for day, markets_by_asset in markets.items():
        market = markets_by_asset['SOXL']
        index = entry(market, features, daily[day, params['lookback']], params)
        decorated[day] = {'SOXL': {**market, 'entries': {'daily_sector': index}}}
    return decorated


def early_score(markets, scan, costs):
    nav = peak = 1.
    drawdown = 0.
    entry_days = 0
    for day in markets.values():
        row, fills = scan(day, 'daily_sector', ('SOXL',), nav, **costs)
        nav = row['close_equity']
        peak = max(peak, nav)
        drawdown = max(drawdown, 1 - nav/peak)
        entry_days += bool(fills)
    return dict(return_in_window=nav-1, drawdown=drawdown, entry_days=entry_days)


def bound(root, name):
    folder = root/'research'/name
    protocol = read_json(folder/'protocol.json')
    result = read_json(folder/'results.json')
    binding = read_json(root/'backtest_catalog'/name/'backtest_record.json')
    hashes = {str(folder/file): digest for file, digest in binding['artifacts_sha256'].items()}
    if result['protocol_sha256'] != hashes[str(folder/'protocol.json')]:
        raise ValueError(f'Invalid source protocol hash {name}')
    if 'ledger_sha256' in result:
        hashes[str(folder/'ledgers.json')] = result['ledger_sha256']
    return folder, protocol, result, {**protocol['data_visibility']['hashes'], **hashes}


def select(outcomes, cases):
    records = {}
    for name in cases:
        rows = [items[name] for items in outcomes.values()]
        train = [r['metrics']['train'] for r in rows]
        enough = all(r['train_trade_days'] >= d1.TRAIN_DAYS and r['peak_gross'] <= d1.GROSS_AUDIT for r in rows)
        passed = enough and all(t['return_in_window'] > 0 for t in train)
        records[name] = dict(train_pass=passed, train_days=min(r['train_trade_days'] for r in rows),
            score=min(t['return_in_window'] - 1.5*t['drawdown'] for t in train),
            holdout_positive=all(r['metrics']['holdout']['return_in_window'] > 0 for r in rows),
            july_positive=all(r['july']['return_in_window'] > 0 for r in rows))
    eligible = [k for k in records if records[k]['train_pass']]
    return records, sorted(eligible, key=lambda k: records[k]['score'], reverse=True)


def run():
    root = direct.ROOT
    _, protocol, original, evidence = bound(root, SOURCE)
    early, prior_protocol, prior, early_hashes = bound(root, EARLY)
    evidence.update(early_hashes)
    evidence[str(Path(__file__).resolve())] = sha(__file__)
    verify_hashes(evidence)
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    cases = grid()
    save(folder, 'protocol.json', dict(strategy_id=STUDY, baseline=CASE, source_run=SOURCE, initial_equity=1.,
        windows={**protocol['windows'], 'prior_july': prior_protocol['windows']['full']}, costs=direct.COSTS,
        parameters=dict(cases=cases, timeframe=5, macd=[12, 26, 9], rsi_period=14, z_period=20,
                        size=direct.PER_ASSET, gross_cap=direct.GROSS, no_entry_last_minutes=30, exit_before_close=direct.CLOSE_LEAD),
        data_visibility=dict(hashes=evidence, as_of=direct.LAST, indicator='已完成5分钟SOXLUSDT标记价和前收盘相对强弱。'),
        execution='一次入场，真实有成交分钟开价与固定成本，资金费按实际结算，按原D1退出延迟，止损优先。'
                  '止盈两值分别用于高开至少8%及其他交易日。各成本独立复利，7月前段独立起账。',
        scoring='9月底前按两成本最差的收益减1.5倍收盘回撤排序，须各至少8个入场日、两成本收益为正，'
                '历史盘中名义峰值不超过200%。10月后37日及7月前段18日仅做冻结历史复核。'))
    protocol_hash = sha(folder/'protocol.json')
    print('RUN', folder, flush=True)
    try:
        calendar = direct.mark_inputs.schedule(direct.mark_inputs.PREVIOUS, direct.LAST)
        with ThreadPoolExecutor(max_workers=4) as pool:
            tape_job = pool.submit(direct.load_asset, 'SOXL', calendar)
            mark_job = pool.submit(basis.historical_marks, 'SOXL', calendar)
            sip_job = pool.submit(sip.load)
            early_job = pool.submit(early_input, early)
            data, tapes = tape_job.result()
            closes, marks = mark_job.result()
            sessions_sip, _, _, daily, sip_hashes = sip_job.result()
            july, july_features, july_hashes = early_job.result()
        if any(evidence.get(p) != digest for inputs in (tapes, marks, sip_hashes, july_hashes) for p, digest in inputs.items()):
            raise ValueError('Unsealed D1 input')
        assemble_ns = {**direct.assemble.__globals__, 'ASSETS': ('SOXL',)}
        assemble = FunctionType(direct.assemble.__code__, assemble_ns)
        sessions, case = assemble({'SOXL': data}, calendar, root/'research'/direct.CASE_SOURCE/'session_inputs.json')
        assert tuple(sessions_sip) == (*sessions, direct.CASE)
        weekend = read_json(root/'research'/d1.BASE/'case_weekend_marks.json')['SOXL']
        closes.update({r[0]+basis.FIVE: float(r[4]) for r in weekend})
        closes.update({r['time']+direct.MIN: r['close'] for r in case['SOXL']['minutes'] if (r['time']+direct.MIN)%basis.FIVE == 0})
        features = basis.technicals(closes)
        market = {**sessions, direct.CASE: case}
        relative = close_returns(daily, (*july, *market), {p['lookback'] for p in cases.values()})
        for day, m in market.items():
            assert entry(m['SOXL'], features, relative[day, 20], BASE) == hours.signals(m, features, relative[day, 20], basis.FIVE)['SOXL']['entries']['daily_sector']

        outcomes = {c: {} for c in direct.COSTS}
        for name, params in cases.items():
            prepared = decorate(market, features, relative, params)
            single = prepared.pop(direct.CASE)
            prior_markets = decorate(july, july_features, relative, params)
            scan = scanner(params)
            for cost, terms in direct.COSTS.items():
                record, _, _ = d1.evaluate(prepared, single, CASE, terms, scan)
                record['july'] = early_score(prior_markets, scan, terms)
                if name == 'original':
                    assert all(value == original['results'][cost][CASE][k] for k, value in record.items() if k!='july')
                    assert record['july'] == prior['results'][cost]['full']
                outcomes[cost][name] = record
        report(folder, protocol_hash, outcomes, cases)
    except Exception as exc:
        save(folder, 'failed_run.json', dict(protocol_sha256=protocol_hash, error=type(exc).__name__, detail=str(exc)))
        raise
    print('COMPLETE', folder, flush=True)


def report(folder, protocol_hash, outcomes, cases):
    records, ordered = select(outcomes, cases)
    save(folder, 'results.json', dict(strategy_id=STUDY, protocol_sha256=protocol_hash, baseline_verified=True,
                                     scenarios=outcomes, screening=records, train_order=ordered))
    lines = ['# D1 日内做空参数敏感性', '',
             '|方案|入场窗口（分钟）|止损|高开／常态止盈|压力训练收益|压力10月起收益|压力全段收益|压力全段回撤|训练／全段入场日|7月前段压力收益|',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name in ['original', *(n for n in ordered if n!='original'), *(n for n in cases if n!='original' and n not in ordered)]:
        p, r = cases[name], outcomes['stress'][name]
        m = r['metrics']
        x, y = p['take_profit']
        lines.append(f'|{name}|{p["window"][0]}–{p["window"][1]}|{p["stop"]:.0%}|{x:.0%}／{y:.0%}|'
                     f'{m["train"]["return_in_window"]:.2%}|{m["holdout"]["return_in_window"]:.2%}|'
                     f'{m["full"]["return_in_window"]:.2%}|{m["full"]["drawdown"]:.2%}|{r["train_trade_days"]}／{r["entry_days"]}|'
                     f'{r["july"]["return_in_window"]:.2%}|')
    atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))


if __name__ == '__main__':
    run()
