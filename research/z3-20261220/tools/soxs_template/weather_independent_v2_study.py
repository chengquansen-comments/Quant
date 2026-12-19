"""Validate and register the revised independent 75/25 research strategy."""
import argparse
import datetime as dt
import hashlib
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write, canonical
from . import weather_independent_v2 as engine, weather_shared_bubble_low38 as old_engine
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_monthly_champion_monitor import observe, long_intent

base, early, mix, three, grid, ratio = (old_engine.base, old_engine.early, old_engine.mix,
    old_engine.three, old_engine.grid, old_engine.ratio)
SOURCE = three.ROOT / 'research/weather_shared_bubble_low38_20261107T023711_127807Z'
REGISTRY = three.ROOT / 'research_champions'
ACTIVE = REGISTRY / 'active_independent.json'
PARAMETERS = dict(leg_weights=[.75, .25], sleeve_weights=[1 / 3] * 3, rebalance_band=.05,
    soxs_annual_nominal_funding=.057, bubble_drawdown=.38, bubble_price='session_low_over_prior_peak_close',
    ordinary_short_release='first_session_close_of_month', long_signal='every_completed_close',
    protected_short_inflow='cash_reserve', reserve_deploy='next_accepted_positive_short_order')


def load_bundle():
    protocol = three.read(SOURCE / 'protocol.json')
    verify_hashes(protocol['inputs'])
    spot, spot_hashes = base.read_spot(grid.SPOT)
    read_short = mix.sizes.previous.inputs
    data, captured = observe(read_short, {read_short: lambda v: (v['raw_risk'], v['tr'])})
    raw, returns = captured[read_short]
    days, bars, ends, prices, dividends, forecasts, _, strict, checked, _ = data
    features = ratio.grid.release_features(days, returns, raw)
    data, captured = observe(mix.long.long_inputs, {mix.long.long_inputs: lambda v: v['bubble']},
                             days, prices, dividends)
    market, distributions, signals, carry, long_checks, _ = data
    trace = captured[mix.long.long_inputs]
    sample = list(signals)
    start, end = sample[0], sample[-1]
    assert (start, end) == (protocol['start'], protocol['end'])
    first_spot = next(iter(spot))
    assert list(spot) == [d for d in sample if d >= first_spot]
    sahm = {d: r['SOXX']['sahm'] for d, r in signals.items()}
    soxx, qqq = ({d: market[s][d]['close'] for d in days} for s in ('SOXX', 'QQQ'))
    lows = {d: market['SOXX'][d]['low'] for d in days}
    bubble, releases = old_engine.low_release_path(trace, soxx, lows, early.qqq_volatility(days, qqq), sahm)
    signals = {d: {s: {**r, 'bubble': bubble[d]['active']} for s, r in v.items()} for d, v in signals.items()}
    gate = {d: bubble[d]['active'] if d in bubble else trace[d]['bubble_active'] for d in days}
    signal_path = mix.sizes.SOURCE / 'signals.json'
    bridge = three.read(signal_path)['active']
    schedules = {s: ratio.shared.bubble_levels(days, rows, strict[s], bridge, gate, False)
                 for s, rows in features.items()}
    relative = three.relative_features(days, prices, ends)
    spot_market = {**market, 'SOXL': {**market['SOXL'], **spot}}
    spot_divs = {**distributions, 'SOXL': {d: n for d, n in distributions['SOXL'].items() if d < first_spot}}
    prev = {d: days[i - 1] for i, d in enumerate(days) if i}
    uncertain = (set(distributions['SOXL']) & set(spot)) | {first_spot}
    evidence = (Path(__file__), Path(engine.__file__), SOURCE / 'protocol.json', SOURCE / 'results.json',
                SOURCE / 'accounts/low.json', signal_path)
    hashes = {**protocol['inputs'], **spot_hashes, **checked, **long_checks, **{str(p): sha(p) for p in evidence}}
    return dict(days=days, bars=bars, ends=ends, prices=prices, dividends=dividends, forecasts=forecasts,
        signals=signals, market=spot_market, distributions=spot_divs, carry=carry, sample=sample,
        schedules=schedules, relative=relative, previous=prev, uncertain=uncertain,
        releases=releases, hashes=hashes, start=start, end=end)


def scenario_inputs(bundle, scenario):
    b = bundle
    neutral, slip, cash_yield = base.SCENARIOS[scenario]
    dv = b['dividends']['SOXS'] if neutral else {}
    cash = b['carry'] if cash_yield else dict.fromkeys(b['sample'], 0.)
    fees = [base.SHORT_FEE + slip] * 3 + [base.SPOT_FEE + slip] * 3
    short, status = {}, {}
    for s, (_, levels) in b['schedules'].items():
        a, trace = engine.short_replay(b['bars'], b['ends'], b['relative'], dv, b['forecasts'],
                                      levels, base.FUNDING, slip, three.START)
        reference = mix.targets.direct.replay(b['bars'], b['ends'], b['relative'], dv,
            b['forecasts'], levels, 1., base.FUNDING, slip)
        assert a == reference
        short[s], status[s] = a, trace
    short_series = [mix.short_marks(three.sleeve_account(a), b['bars'], b['sample']) for a in short.values()]
    old_long, new_long = {}, {}
    for s in three.SYMBOLS:
        old_long[s] = mix.long.replay(s, b['signals'], b['market'], b['distributions'], cash, fees[3], {})[0]
        new_long[s] = engine.long_replay(s, b['signals'], b['market'], b['distributions'], cash, fees[3])
        assert all(new_long[s]['ledger'][b['previous'][d]]['asset'] != 'SOXL' for d in b['uncertain'])
    blocked = {d: [not status[s][b['previous'][d]]['new_allowed'] for s in three.SYMBOLS] for d in b['sample']}
    deploy = {d: [status[s][b['previous'][d]]['deploy'] for s in three.SYMBOLS] for d in b['sample']}
    quantities = {s: {r['date']: r['short_shares'] for r in a['ledger']} for s, a in short.items()}
    for d in b['sample']:
        for i, s in enumerate(three.SYMBOLS):
            if blocked[d][i]:
                by = quantities[s]
                assert by[d] <= by[b['previous'][d]] + 1e-9
    return dict(short=short, status=status, short_series=short_series, old_long=old_long,
                new_long=new_long, blocked=blocked, deploy=deploy, fees=fees)


def fixed_replay(bundle, inputs, capital_fix=True, long_fix=True):
    longs = [inputs['new_long'][s]['ledger'] if long_fix else inputs['old_long'][s] for s in three.SYMBOLS]
    sleeves = inputs['short_series'] + longs
    if capital_fix:
        return engine.portfolio_replay(bundle['sample'], sleeves, inputs['blocked'], inputs['deploy'], inputs['fees'])
    marks = base.pack(bundle['sample'], sleeves, inputs['fees'])
    rows, _ = base.replay(bundle['sample'], marks, (.75, .25))
    return dict(ledger=rows)


def terminal_state(bundle, inputs, replay):
    d = bundle['end']
    row = replay['ledger'][-1]
    total, units, reserves = row['nav'], replay['units'], replay['reserves']
    sleeves = []
    for i, s in enumerate(three.SYMBOLS):
        account = inputs['short'][s]
        last = account['ledger'][-1]
        seed = next(r['nav'] for r in reversed(account['ledger']) if r['date'] < bundle['start'])
        quantity = units[i] * last['short_shares'] / seed
        notional = quantity * last['close']
        own_nav = row['sleeve_nav'][i]
        risk = inputs['status'][s][d]
        order = risk['pending']
        sleeves.append(dict(leg='short', gauge=s, asset='SOXS', capital_weight=own_nav / total,
            notional_weight=-notional / total, sleeve_exposure=-notional / own_nav,
            reserve_weight=reserves[i] / total, new_allowed=risk['new_allowed'],
            risk=dict(weather=risk['weather'], trend=risk['trend'], ml=risk['ml']),
            next_open=dict(action='无') if order is None else dict(
                action='补空' if order['quantity'] > 0 else '回补', signal_date=order['signal_date'], reason=order['reason'])))
    for j, s in enumerate(three.SYMBOLS, 3):
        data = inputs['new_long'][s]
        last = data['ledger'][d]
        notional = units[j] * last['quantity'] * bundle['market'][last['asset']][d]['close'] if last['asset'] else 0.
        own_nav = row['sleeve_nav'][j]
        sleeves.append(dict(leg='long', gauge=s, asset=last['asset'] or '现金', capital_weight=own_nav / total,
            notional_weight=notional / total, sleeve_exposure=notional / own_nav, reserve_weight=0.,
            state=last['state'], next_open=long_intent(last, data['pending'], bundle['market'], d)))
    return dict(strategy_id=engine.VERSION, as_of=d, parameters=PARAMETERS, sleeves=sleeves,
        short_capital_weight=sum(s['capital_weight'] for s in sleeves if s['leg'] == 'short'),
        short_notional_weight=-sum(s['notional_weight'] for s in sleeves if s['leg'] == 'short'),
        long_notional_weight=sum(s['notional_weight'] for s in sleeves if s['leg'] == 'long'),
        guarded_short_additions=0, paper_budget_usdt=100000.)


def activate(folder):
    protocol = three.read(folder / 'protocol.json')
    verify_hashes(protocol['inputs'])
    results = three.read(folder / 'results.json')
    snapshot = three.read(folder / 'state.json')
    assert snapshot['strategy_id'] == engine.VERSION and snapshot['parameters'] == PARAMETERS
    evidence = {str(p): sha(p) for p in (folder / 'protocol.json', folder / 'results.json',
        folder / 'state.json', folder / 'accounts/fixed.json')}
    record_name = engine.VERSION + '_' + folder.name.removeprefix('weather_independent_v2_') + '.json'
    record = dict(id=engine.VERSION, research_only=True, status='USER_AUTHORIZED_CORRECTION',
        parameters=PARAMETERS, parameter_sha256=hashlib.sha256(canonical(PARAMETERS)).hexdigest(),
        inputs=protocol['inputs'], evidence=evidence, snapshot=str(folder / 'state.json'),
        ledger=str(folder / 'accounts/fixed.json'), from_date=protocol['start'], through_date=protocol['end'],
        scenarios={k: v['fixed'] for k, v in results['scenarios'].items()})
    path = REGISTRY / record_name
    if path.exists() and three.read(path) != record:
        raise ValueError('INDEPENDENT_V2_IMMUTABLE_RECORD_EXISTS')
    save(REGISTRY, record_name, record)
    save(REGISTRY, ACTIVE.name, dict(id=engine.VERSION, record=record_name, sha256=sha(path), research_only=True))


def run(register=False):
    b = load_bundle()
    reference = three.read(SOURCE / 'results.json')['scenarios']
    windows = dict(full=(b['start'], b['end']), test=('2024-01-01', b['end']),
                   wave=('2026-06-23', b['end']), year2022=('2022-01-01', '2022-12-31'))
    scenarios, books = {}, {}
    for scenario in base.SCENARIOS:
        inputs = scenario_inputs(b, scenario)
        cases = {}
        for name, capital_fix, long_fix in (('baseline', False, False), ('long_fix', False, True),
                                            ('capital_fix', True, False), ('fixed', True, True)):
            result = fixed_replay(b, inputs, capital_fix, long_fix)
            values = {k: mix.measure(result['ledger'], *dates) for k, dates in windows.items()}
            if name == 'baseline':
                assert all(values[k] == reference[scenario]['low']['portfolio'][k] for k in windows)
                if scenario == 'main':
                    assert result['ledger'] == three.read(SOURCE / 'accounts/low.json')['portfolio']
            cases[name] = values
            if scenario == 'main':
                books[name] = result
                if name == 'fixed':
                    snapshot = terminal_state(b, inputs, result)
        scenarios[scenario] = cases
        print(scenario + ' complete', flush=True)
    verify_hashes(b['hashes'])
    folder = three.ROOT / 'research' / ('weather_independent_v2_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    save(folder, 'protocol.json', dict(inputs=b['hashes'], start=b['start'], end=b['end'],
                                      strategy_id=engine.VERSION, parameters=PARAMETERS))
    save(folder, 'results.json', dict(scenarios=scenarios))
    save(folder, 'state.json', snapshot)
    for name, book in books.items():
        save(folder, f'accounts/{name}.json', book)
    lines = ['# 独立时机 v2 修复复核', '',
        f'同窗 {b["start"]} 至 {b["end"]}。普通短腿控制器逐日复现旧版。',
        '长腿每个收盘重判。防守短腿新增资本记为独立现金，仅在后续实际正向补空订单对应开盘投入。',
        '', '|情景|版本|年化|最大回撤|Calmar|留后 Calmar|近期回撤|',
        '|---|---|---:|---:|---:|---:|---:|']
    for scenario, cases in scenarios.items():
        for name, value in cases.items():
            f = value['full']
            lines.append(f'|{scenario}|{name}|{f["cagr"]:.2%}|{f["drawdown"]:.2%}|{f["calmar"]:.3f}|'
                         f'{value["test"]["calmar"]:.3f}|{value["wave"]["drawdown"]:.2%}|')
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode('utf-8'))
    if register:
        activate(folder)
    print('COMPLETE ' + str(folder), flush=True)
    return folder


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--register', action='store_true')
    run(parser.parse_args().register)
