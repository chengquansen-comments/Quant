"""Compare one whole-portfolio reset with the frozen V2 layered allocation."""
import datetime as dt
import inspect
import math
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_independent_v2_study as v2
from .current_independent_monitor import load_active, v3
from .outer_research_study import save, sha
from .weather_v2_execution_study import WINDOWS, verify_base
from .weather_v2_long_search import local_variant


VERSION = 'soxs-soxl-independent-global-band5-v1'
TARGETS = tuple(leg * share for leg in v2.engine.GOAL for share in v2.engine.EQUAL)
PREFIX = '2023-12-29'
YEARS = ('2017', '2019', '2021', '2023')
PERIODS = ('full', 'd2019', 'd2021', 'd2022', 'recent')
LABELS = dict(v2='原 V2 分层调资', unified='整体再平衡')


def breaches(values):
    total = math.fsum(values)
    weights = [v / total for v in values]
    leg_weights = (math.fsum(weights[:3]), math.fsum(weights[3:]))
    leg = any(abs(w - t) > v2.engine.BAND for w, t in zip(leg_weights, v2.engine.GOAL, strict=True))
    sleeves = [i for i, (w, t) in enumerate(zip(weights, TARGETS, strict=True)) if abs(w - t) > v2.engine.BAND]
    return leg, sleeves


def unified_replay(days, sleeves, blocked, deploy, fees):
    triggers = []

    def record(day, before, after, leg, slices):
        total = math.fsum(after)
        assert all(math.isclose(value / total, target, abs_tol=1e-12)
                   for value, target in zip(after, TARGETS, strict=True))
        triggers.append(dict(date=day, leg=leg, sleeves=slices, before=before, after=after))

    original = v2.engine.portfolio_replay
    source = inspect.getsource(original)
    first = source.index('        leg_values = ')
    last = source.index('        assert all(not stops', first)
    # shortcut: this substitution binds to frozen V2; extract an allocation policy if promoted.
    run = local_variant(original, source[first:last], '''        stops = list(blocked[day]) + [False] * 3
        leg, slices = breaches(values)
        if leg or slices:
            units, reserves, costs['global'] = allocate(units, reserves, opening, notional, TARGETS, stops, fees)
            after = [u * p + c for u, p, c in zip(units, opening, reserves, strict=True)]
            record(day, values, after, leg, slices)
''', dict(breaches=breaches, record=record, TARGETS=TARGETS))
    book = run(days, sleeves, blocked, deploy, fees)
    assert [e['date'] for e in book['transfers'] if 'global' in e['costs']] == [t['date'] for t in triggers]
    return dict(book, triggers=triggers)


def rebalance_dates(book):
    return {e['date'] for e in book['transfers'] if {'outer', 'inner_0', 'inner_1', 'global'} & e['costs'].keys()}


def entry_date_check(bundle, inputs, sleeves):
    days = bundle['sample']
    starts = [next(d for d in days if d >= year + '-01-01') for year in YEARS]
    common = [d for d in days if d >= starts[-1]]
    result = {}
    for key, run in (('v2', v2.engine.portfolio_replay), ('unified', unified_replay)):
        triggers, terminal = [], {}
        for start in starts:
            dates = [d for d in days if d >= start]
            marks = [{d: {field: s[d][field] / s[start]['before_open']
                          for field in ('nav', 'before_open', 'low_nav', 'pre_notional')} for d in dates}
                     for s in sleeves]
            book = run(dates, marks, inputs['blocked'], inputs['deploy'], inputs['fees'])
            triggers.append(rebalance_dates(book))
            navs = book['ledger'][-1]['sleeve_nav'][:3]
            terminal[start] = [v / math.fsum(navs) for v in navs]
        disagreement = [d for d in common if len({d in path for path in triggers}) > 1]
        result[key] = dict(common_days=len(common), different_dates=disagreement, terminal_short_weights=terminal)
    return result


def score(book):
    return dict(metrics={k: v2.mix.measure(book['ledger'], *WINDOWS[k]) for k in PERIODS},
                days=len(rebalance_dates(book)),
                batches=sum(len({'outer', 'inner_0', 'inner_1', 'global'} & e['costs'].keys()) for e in book['transfers']))


def report(folder, results, starts):
    lines = ['# 半导体晴雨 v2 整体再平衡', '',
             '每天开盘以全仓净值计算两腿和六份权重。任一腿或任一份偏离目标严格超过 5 个百分点，当次统一调回 75/25 及腿内等权。',
             '受保护份额的资金流入记为现金储备。每个开盘最多一次整体再平衡，储备部署按原时钟单列。', '',
             '|成本|方案|年化|最大收盘回撤|Calmar|2019 回撤|2021 回撤|2022 回撤|近期回撤|调资日|调资批次|',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for key, row in cases.items():
            m = row['metrics']
            full = m['full']
            dd = '|'.join(f"{m[k]['drawdown']:.2%}" for k in PERIODS[1:])
            lines.append(f"|{scenario}|{LABELS[key]}|{full['cagr']:.2%}|{full['drawdown']:.2%}|{full['calmar']:.3f}|"
                         f"{dd}|{row['days']}|{row['batches']}|")
    lines += ['', '|方案|共同交易日|启用日不同而调资触发有分歧的天数|期末短腿 XSD 权重范围|期末短腿 SMH 权重范围|',
              '|---|---:|---:|---:|---:|']
    for key, row in starts.items():
        columns = list(zip(*row['terminal_short_weights'].values(), strict=True))
        ranges = '|'.join(f'{min(col):.2%}–{max(col):.2%}' for col in columns[1:])
        lines.append(f"|{LABELS[key]}|{row['common_days']}|{len(row['different_dates'])}|{ranges}|")
    lines += ['', '启用日诊断沿用同一套影子策略状态，各资金账户按起点开盘权益重新等权。',
              '回放使用冻结 ETF 开盘价格、资金费代理和既有摩擦口径。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode())


def main():
    assert breaches((30., 25., 20., 8., 8., 9.)) == (False, [])
    assert breaches((27., 27., 27., 6., 6., 7.)) == (True, [])
    assert breaches((31., 22., 22., 8., 8., 9.)) == (False, [0])
    assert breaches((31., 25., 25., 6., 6., 7.)) == (True, [0])
    bundle = v2.load_bundle()
    record, _, record_path = load_active(v3.PREVIOUS)
    days = bundle['sample']
    prefix = [d for d in days if d <= PREFIX]
    folder = v2.three.ROOT / 'research' / ('weather_v2_global_rebalance_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    files = (Path(__file__), Path(v2.engine.__file__), Path(__file__).with_name('weather_v2_long_search.py'))
    save(folder, 'protocol.json', dict(version=VERSION, base=record['id'], start=bundle['start'], end=bundle['end'],
        targets=TARGETS, band_pp=5, prefix=PREFIX, start_years=YEARS, inputs={**bundle['hashes'], str(record_path): sha(record_path)},
        code={str(p): sha(p) for p in files}))
    print('OUTPUT ' + str(folder), flush=True)
    results, checks = {}, {}
    for scenario in v2.base.SCENARIOS:
        inputs = v2.scenario_inputs(bundle, scenario)
        sleeves = inputs['short_series'] + [inputs['new_long'][s]['ledger'] for s in v2.three.SYMBOLS]
        args = (sleeves, inputs['blocked'], inputs['deploy'], inputs['fees'])
        baseline = v2.fixed_replay(bundle, inputs)
        variant = unified_replay(days, *args)
        results[scenario] = dict(v2=score(baseline), unified=score(variant))
        assert results[scenario]['v2']['metrics']['full'] == record['scenarios'][scenario]['full']
        part = unified_replay(prefix, *args)
        checks[scenario] = verify_base(part['ledger'], variant['ledger'][:len(prefix)])
        for k in ('transfers', 'triggers'):
            assert part[k] == [e for e in variant[k] if e['date'] <= PREFIX]
        if scenario == 'main':
            assert baseline['ledger'] == v2.three.read(record['ledger'])['ledger']
            starts = entry_date_check(bundle, inputs, sleeves)
            save(folder, 'entry_dates.json', starts)
            save(folder, 'accounts/v2.json', baseline)
            save(folder, 'accounts/unified.json', variant)
        print(scenario, results[scenario]['unified']['metrics']['full'], flush=True)
    save(folder, 'results.json', results)
    save(folder, 'checks.json', checks)
    report(folder, results, starts)


if __name__ == '__main__':
    main()
