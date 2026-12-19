"""Compare V3 SOXL entry timing, idle-equity sizing and closing stops."""
import datetime as dt
import inspect
from itertools import product
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_v3_extreme_soxl as prior
from .current_independent_monitor import load_active
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant


CHAMPION = prior.champion
ROOT = CHAMPION.v2.three.ROOT
FIRST = 'weather_v3_extreme_soxl_20261121T030849_559197Z'
COHORT = 'weather_v3_extreme_soxl_cohort_20261121T031029_153605Z'
TIMING = ('10_one', '10_two', '15_one')
BUDGETS = (.10, .20, .30)
STOPS = {'none': None, 'fixed12': .12, 'fixed20': .20, 'trail15': .15}
REFERENCE = ('10_one', .20, 'none')


def identifier(settings):
    entry, budget, stop = settings
    return f'{entry}_size{round(budget * 100)}_{stop}'


def entries(days, previous, protective, deep, entry):
    armed = False
    orders = {}
    for day in days:
        signal = previous[day]
        ready = (signal in deep if entry == '15_one'
                 else entry == '10_one' or previous.get(signal) in protective)
        armed = signal in protective and (armed or ready)
        if armed:
            orders[day] = signal
    return orders


def replay_at(budget, stop):
    source = inspect.getsource(prior.add_short)
    body = source
    for before, after in (
        ('    active = False', '    active = stop_pending = False\n    anchor = 0.'),
        ('if quantity and signal is None:', 'if quantity and (signal is None or stop_pending):'),
        ("quantity=quantity, price=price, fee=cost))",
         "quantity=quantity, price=price, fee=cost, **({'reason': 'STOP'} if stop_pending else {})))"),
        ('                cost = quantity * price * fee', '                anchor = price\n                cost = quantity * price * fee'),
        ('        active = signal is not None', '''        active = signal is not None
        if quantity and trailing:
            anchor = min(anchor, bar['close'])
        stop_pending = quantity > 0 and limit is not None and bar['close'] / anchor >= 1 + limit
'''),
    ):
        assert body.count(before) == 1, before
        body = body.replace(before, after)
    return local_variant(prior.add_short, source, body,
                         dict(BUDGET=budget, limit=STOPS[stop], trailing=stop=='trail15'))


def check():
    prior.check_account()
    days = ['2026-01-0'+str(i) for i in range(2, 9)]
    previous = dict(zip(days[1:], days))
    protective = set(days[1:4])
    assert list(entries(days[1:], previous, protective, {days[2]}, '15_one')) == days[3:5]
    assert list(entries(days[1:], previous, protective, set(), '10_two')) == days[3:5]
    rows = dict.fromkeys(days, dict(nav=1., before_open=1., pre_notional=0., low_nav=1.))
    prices = [10., 10., 12., 13., 10., 10., 10.]
    marks = {d: dict(open=p, high=p, close=p) for d, p in zip(days, prices, strict=True)}
    planned = {d: previous[d] for d in (days[1], days[2], days[3], days[4], days[-1])}
    args = (days, rows, planned, dict.fromkeys(days, 0.), marks, {}, {}, {}, 0., 0., 0.)
    assert replay_at(.2, 'none')(*args) == prior.add_short(*args)
    ledger, fills = replay_at(.2, 'fixed12')(*args)
    assert [f['date'] for f in fills] == [days[1], days[3], days[-1]]
    assert fills[1]['reason']=='STOP' and fills[1]['price']==13.
    assert math.isclose(ledger[days[3]]['nav'], .94)
    marks[days[2]] = dict(open=8., high=8., close=8.)
    marks[days[3]] = dict(open=9.25, high=9.25, close=9.25)
    _, trail = replay_at(.2, 'trail15')(*args)
    assert trail[1]['date']==days[4] and trail[1]['reason']=='STOP'


def load_prior(name):
    path = ROOT/'research'/name
    binding = ROOT/'backtest_catalog'/name/'backtest_record.json'
    digest = CHAMPION.v2.three.read(binding)['artifacts_sha256']
    evidence = {str(path/k): digest[k] for k in ('protocol.json', 'results.json')}
    verify_hashes(evidence)
    protocol = CHAMPION.v2.three.read(path/'protocol.json')
    result = CHAMPION.v2.three.read(path/'results.json')
    assert result['protocol_sha256']==evidence[str(path/'protocol.json')]
    verify_hashes(protocol['data_visibility']['source_hashes'])
    return path, protocol, result, evidence


def market_inputs(bundle, inputs, days, *, cohort=False):
    parent = CHAMPION.parent
    parts, blocked, deploy, fees = parent.portfolio_inputs(days, inputs)
    scale = [p[days[0]]['before_open'] if cohort else 1. for p in parts]
    if cohort:
        parts = [{d: {k: v / z for k, v in p[d].items()
                      if k in ('before_open', 'nav', 'low_nav', 'pre_notional')} for d in days}
                 for p, z in zip(parts, scale, strict=True)]
    recover = {s: {} for s in parent.two.GAUGES}
    for i, s in enumerate(recover):
        history = inputs['accounts'][s]['ledger']
        seed = next(r['nav'] for r in reversed(history) if r['date'] < bundle['start'])
        recover[s] = {r['date']: r['post_notional']/seed/scale[i] for r in history if r['date'] >= days[0]}
    return parts, blocked, deploy, fees, recover


def variants(bundle, inputs, days, data, scenario, settings, prices):
    v2, parent = CHAMPION.v2, CHAMPION.parent
    parts, blocked, deploy, fees, positions = data
    broad, deep = prices
    neutral, slip, _ = v2.base.SCENARIOS[scenario]
    entry, budget, stop = settings
    marks = {**bundle['etf_soxl'], **bundle['native_marks']['SOXL']}
    sleeves, events = list(parts), {}
    trade = replay_at(budget, stop)
    for i, s in enumerate(parent.two.GAUGES):
        protective = {d for d, r in inputs['native_status'][s].items()
                      if d in broad and r['weather'] >= .25 and not r['new_allowed']}
        planned = entries(days, bundle['previous'], protective, deep, entry)
        sleeves[i], events[s] = trade(days, parts[i], planned, positions[s], marks,
            bundle['native_trades']['SOXL'], bundle['native_funding']['SOXL'],
            bundle['etf_dividends']['SOXL'] if neutral else {}, slip, v2.base.SHORT_FEE, prior.ETF_BORROW)
    return CHAMPION.portfolio()(days, sleeves, blocked, deploy, fees), events


def counts(events):
    fills = [f for series in events.values() for f in series]
    entry_dates = sorted({f['date'] for f in fills if f['side']=='short'})
    return dict(entry_dates=entry_dates, stop_exits=sum(f.get('reason')=='STOP' for f in fills),
                contract_entry_dates=[d for d in entry_dates if d>=CHAMPION.full.FIRST])


def signals(bundle):
    deep = local_variant(prior.extreme_days, '1 - DRAWDOWN', '1 - .15')
    args = bundle['days'], bundle['market']
    return prior.extreme_days(*args), deep(*args)


def run():
    v2, full = CHAMPION.v2, CHAMPION.full
    first_path, first, reference, evidence = load_prior(FIRST)
    cohort_path, cohort_protocol, cohort_reference, cohort_evidence = load_prior(COHORT)
    record, _, record_path = load_active(CHAMPION.ACTIVE, version=CHAMPION.VERSION)
    bundle = CHAMPION.load_bundle()
    days = bundle['sample']
    cohort_start, cohort_end = cohort_protocol['windows']['cohort']
    windows = first['windows']
    grid = {identifier(p): p for p in product(TIMING, BUDGETS, STOPS)}
    ref = identifier(REFERENCE)
    stamp = dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ')
    folder = ROOT/'research'/f'weather_v3_soxl_timing_{stamp}'
    selector = '2017–2023 年四成本中最小的相对 V3 Calmar 增量最高，平手先取更低仓位，再按编号排序'
    protocol = dict(baseline=record['id'], baseline_sha256=sha(record_path),
        reference=first['strategy_id']['defensive_breakdown'],
        strategy_id=f"{record['id']}-soxl-timing-grid",
        parameters=dict(grid=grid, base_parameters=first['parameters'], reference=ref),
        windows={**windows, 'current_cohort': (cohort_start, cohort_end)},
        initial_equity=dict(full=1., current_cohort=cohort_protocol['initial_equity']),
        costs=first['costs'], scoring=selector,
        data_visibility=dict(full_end=days[-1], cohort_end=cohort_end, contract_from=full.FIRST,
            source_hashes={**first['data_visibility']['source_hashes'], **evidence, **cohort_evidence,
                           **cohort_protocol['data_visibility']['source_hashes'], str(Path(__file__)): sha(__file__)}),
        execution='原晴雨防守且暂停新增SOXS才允许开空。10/15%均指SOXX及至少另一尺距20日收盘高点的回撤，'
                  '且两尺均低于各自MA200。两日档要求上述基础门槛含晴雨限制连续两个收盘。'
                  '15%加严入场，持有和退出仍按10%原门槛。仓位为当次闲置权益的10/20/30%。'
                  '固定止损按开空成交价，移动止损按开空价和已持仓最低收盘价的较低者。'
                  '止损只看已完成收盘，下一开盘成交，包含跳空。止损后等原门槛解除才重新武装。')
    save(folder, 'protocol.json', protocol)
    print('RUN', folder, flush=True)
    try:
        check()
        verify_hashes(protocol['data_visibility']['source_hashes'])
        assert reference['protocol_sha256']==sha(first_path/'protocol.json')
        signals_by_day = signals(bundle)
        results = {}
        for scenario in v2.base.SCENARIOS:
            inputs = CHAMPION.scenario_inputs(bundle, scenario)
            raw = CHAMPION.fixed_replay(bundle, inputs)
            baseline = prior.metrics(raw['ledger'], windows)
            assert baseline==reference['results'][scenario]['v3']['metrics']
            data = market_inputs(bundle, inputs, days)
            cases = {'v3': dict(metrics=baseline)}
            for name, params in grid.items():
                book, events = variants(bundle, inputs, days, data, scenario, params, signals_by_day)
                cases[name] = dict(metrics=prior.metrics(book['ledger'], windows), **counts(events))
                starts = cases[name]['entry_dates']
                assert all(a==b for a,b in zip(book['ledger'],raw['ledger'],strict=True)
                           if not starts or a['date']<starts[0])
                if name==ref:
                    assert cases[name]['metrics']==reference['results'][scenario]['defensive_breakdown']['metrics']
            results[scenario] = cases
            print(scenario, 'verified', flush=True)
        def training(name):
            return min(c[name]['metrics']['through2023']['calmar']-c['v3']['metrics']['through2023']['calmar']
                       for c in results.values())
        scores = {k: training(k) for k in grid}
        ranked = sorted(grid, key=lambda k: (-scores[k], grid[k][1], k))
        best = ranked[0]
        baseline_inputs = CHAMPION.scenario_inputs(bundle, 'main')
        data = market_inputs(bundle, baseline_inputs, days)
        book, events = variants(bundle, baseline_inputs, days, data, 'main', grid[best], signals_by_day)
        prefix = [d for d in days if d <= windows['through2023'][1]]
        prefix_book, prefix_events = variants(bundle, baseline_inputs, prefix, data, 'main', grid[best], signals_by_day)
        assert prefix_book['ledger']==book['ledger'][:len(prefix)]
        assert all(prefix_events[s]==[f for f in e if f['date']<=prefix[-1]] for s,e in events.items())
        save(folder, 'selected_main_ledger.json', dict(book=book, soxl_fills=events))
        cohort = replay_cohort(cohort_path, cohort_protocol, cohort_reference, record, grid, (ref, best))
        save(folder, 'cohort_ledger.json', cohort.pop('ledgers'))
        report(folder, results, ref, best, scores, cohort)
        save(folder, 'results.json', dict(protocol_sha256=sha(folder/'protocol.json'),
            results=results, training=dict(selection=selector, scores=scores, ranking=ranked, selected=best),
            cohort=cohort))
        print('COMPLETE', folder, flush=True)
    except Exception as error:
        save(folder, 'failed_run.json', dict(error=type(error).__name__, detail=str(error),
                                              protocol_sha256=sha(folder/'protocol.json')))
        raise


def replay_cohort(path, protocol, reference, record, grid, selected):
    v2, full = CHAMPION.v2, CHAMPION.full
    core = CHAMPION.parent.parent
    work = path/'inputs'
    start, end = protocol['windows']['cohort']
    bundle, views = v2.observe(core.common.refresh_bundle,
        {core.common.refresh_bundle:lambda r:(r['market'],r['distributions'])},full.champion.load_bundle(),work)
    etf, dividends = views[core.common.refresh_bundle]
    native, trades, funding, _ = core.common.load_market(work/'binance', end)
    bundle.update(native_marks=native, native_trades=trades, native_funding=funding,
                  etf_soxs={r['date']:r for r in bundle['bars']},etf_soxl=etf['SOXL'],etf_dividends=dividends)
    assert bundle['end']==end
    inputs = CHAMPION.scenario_inputs(bundle, 'main')
    original = CHAMPION.fixed_replay(bundle, inputs)
    assert [r for r in original['ledger'] if r['date']<=record['through_date']]==v2.three.read(record['ledger'])['ledger']
    days = [d for d in bundle['sample'] if d>=start]
    data = market_inputs(bundle, inputs, days, cohort=True)
    prices = signals(bundle)
    reports, ledgers = {}, {}
    for name in dict.fromkeys(('v3', *selected)):
        if name=='v3':
            book, events = CHAMPION.portfolio()(days, *data[:4]), {}
        else:
            book, events = variants(bundle, inputs, days, data, 'main', grid[name], prices)
        row = prior.metrics(book['ledger'], {'cohort': (start,end)})['cohort']
        row['final_equity'] = book['ledger'][-1]['nav']*protocol['initial_equity']
        if name in ('v3', selected[0]):
            original_key = 'v3' if name=='v3' else 'defensive_breakdown'
            expected = reference['main'][original_key]['metrics']
            assert all(math.isclose(x, expected[k], rel_tol=1e-12, abs_tol=1e-12)
                       for k,x in row.items() if isinstance(x,(float,int)))
        qty = sum(r[-1]['quantity']*book['units'][i]*protocol['initial_equity']
                  for i,r in enumerate(events.values()) if r and r[-1]['side']=='short')
        reports[name] = dict(metrics=row, short_soxl=qty, **counts(events))
        ledgers[name] = dict(book=book, soxl_fills=events)
    return dict(main=reports, ledgers=ledgers)


def report(folder, results, ref, best, scores, cohort):
    lines = ['# 半导体晴雨 V3 的 SOXL 空仓择时、仓位和止损', '',
             f'2017–2023 年四成本最低增量选出的候选为 {best}，Calmar 增量 {scores[best]:+.4f}。',
             '2024 年以后和合约段用于复核。15 万 U 账本另按 10 月 5 日开盘承接原 SOXS 仓位。',
             '', '| 成本 | 方案 | 全期年化 | 全期回撤 | 2024 年起年化 | 2024 年起回撤 | 实际合约段收益 | 止损笔数 |',
             '|---|---|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for name in dict.fromkeys(('v3', ref, best)):
            row, m = cases[name], cases[name]['metrics']
            lines.append(f"| {scenario} | {name} | {m['full']['cagr']:.2%} | {m['full']['drawdown']:.2%} | "
                         f"{m['since2024']['cagr']:.2%} | {m['since2024']['drawdown']:.2%} | "
                         f"{m['native']['return_in_window']:.2%} | {row.get('stop_exits', 0)} |")
    lines += ['', '| 10 月 5 日起 | 期末净值 U | 累计收益 | 最大收盘回撤 | SOXL 空仓单位 |',
              '|---|---:|---:|---:|---:|']
    for name,row in cohort['main'].items():
        m = row['metrics']
        lines.append(f"| {name} | {m['final_equity']:,.2f} | {m['return_in_window']:.2%} | "
                     f"{m['drawdown']:.2%} | {row['short_soxl']:.2f} |")
    atomic_write(folder/'report.md', ('\n'.join(lines) + '\n').encode())


if __name__ == '__main__':
    run()
