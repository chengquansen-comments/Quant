"""Measure sensitivity to the shared V2 whole-portfolio rebalancing band."""
import datetime as dt
import math
from pathlib import Path
from types import FunctionType, SimpleNamespace

from tools.data_center.storage import UTC, atomic_write
from . import weather_v2_global_rebalance_study as global_study
from .current_independent_monitor import load_active, v3
from .outer_research_study import save, sha


v2 = global_study.v2
BANDS = (1, 2, 3, 4, 5, 6, 7.5, 10)
REFERENCE = v2.three.ROOT / 'research/weather_v2_global_rebalance_20261108T072632_121252Z'


def with_band(points):
    threshold = points / 100
    engine = SimpleNamespace(BAND=threshold + 1e-12, GOAL=v2.engine.GOAL)
    detect = global_study.breaches
    check = FunctionType(detect.__code__, {**detect.__globals__, 'v2': SimpleNamespace(engine=engine)})
    first, second, *tail = global_study.TARGETS
    assert check((first + threshold, second - threshold, *tail)) == (False, [])
    assert check((first + threshold + .001, second - threshold - .001, *tail)) == (False, [0, 1])
    short, long = v2.engine.GOAL
    assert check(((short + threshold + .001) / 3,) * 3 + ((long - threshold - .001) / 3,) * 3) == (True, [])
    replay = global_study.unified_replay
    return FunctionType(replay.__code__, {**replay.__globals__, 'breaches': check})


def summary(book):
    row = global_study.score(book)
    fees = {e['date']: e['costs']['global'] for e in book['transfers'] if 'global' in e['costs']}
    row['global_fee_bp'] = 1e4 * math.fsum(fees[e['date']] / math.fsum(e['before']) for e in book.get('triggers', ()))
    return row


def label(key):
    return '原 V2 分层调资' if key == 'v2' else key + ' 点'


def report(folder, results, starts):
    lines = ['# 半导体晴雨 v2 整体再平衡门槛敏感性', '',
             '2017-01-03 至 2026-11-05。两腿与六份共享同一严格偏离门槛，触发后一次整体调资。',
             '主情景的启用日比较使用四个从等权起步、承接相同影子状态的资金账户。共同窗口有 965 个交易日。', '',
             '|方案|主情景年化|主情景最大回撤|主情景 Calmar|压力 Calmar|主情景调资日|同日触发分歧|期末短腿单份最大权重极差|',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for key, row in results['main'].items():
        full = row['metrics']['full']
        stress = results['stress'][key]['metrics']['full']
        paths = starts[key]
        spread = max(max(c) - min(c) for c in zip(*paths['terminal_short_weights'].values(), strict=True))
        lines.append(f"|{label(key)}|{full['cagr']:.2%}|{full['drawdown']:.2%}|{full['calmar']:.3f}|{stress['calmar']:.3f}|"
                     f"{row['days']}|{len(paths['different_dates'])}|{100*spread:.2f} 点|")
    lines += ['', '|成本|方案|年化|最大收盘回撤|Calmar|2019 回撤|2021 回撤|2022 回撤|近期回撤|调资日|整体调资费用（基点加总）|',
              '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for key, row in cases.items():
            m = row['metrics']
            full = m['full']
            dd = '|'.join(f"{m[w]['drawdown']:.2%}" for w in global_study.PERIODS[1:])
            cost = '—' if key == 'v2' else f"{row['global_fee_bp']:.2f}"
            lines.append(f"|{scenario}|{label(key)}|{full['cagr']:.2%}|{full['drawdown']:.2%}|{full['calmar']:.3f}|"
                         f"{dd}|{row['days']}|{cost}|")
    lines += ['', '调资费用以各触发开盘的调资前权益为分母逐笔加总，原储备部署摩擦另在账本计入。',
              '本轮门槛比较使用已观察历史。ETF 开盘成交与资金费为研究代理。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode())


def main():
    bundle = v2.load_bundle()
    record, _, record_path = load_active(v3.PREVIOUS)
    archived = v2.three.read(REFERENCE / 'results.json')
    archived_book = v2.three.read(REFERENCE / 'accounts/unified.json')
    archived_starts = v2.three.read(REFERENCE / 'entry_dates.json')
    days = bundle['sample']
    prefix = [d for d in days if d <= global_study.PREFIX]
    variants = {str(points): with_band(points) for points in BANDS}
    folder = v2.three.ROOT / 'research' / ('weather_v2_global_band_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    sources = (Path(__file__), Path(global_study.__file__), Path(v2.engine.__file__),
               Path(__file__).with_name('weather_v2_long_search.py'))
    reference = (record_path, *(REFERENCE / p for p in ('results.json', 'accounts/unified.json', 'entry_dates.json')))
    save(folder, 'protocol.json', dict(base=record['id'], variant=global_study.VERSION, start=bundle['start'], end=bundle['end'],
        bands_pp=BANDS, start_years=global_study.YEARS, prefix=global_study.PREFIX,
        inputs={**bundle['hashes'], **{str(p): sha(p) for p in reference}}, code={str(p): sha(p) for p in sources}))
    print('OUTPUT ' + str(folder), flush=True)
    results, starts, checks = {}, {}, {}
    for scenario in v2.base.SCENARIOS:
        inputs = v2.scenario_inputs(bundle, scenario)
        sleeves = inputs['short_series'] + [inputs['new_long'][s]['ledger'] for s in v2.three.SYMBOLS]
        args = (sleeves, inputs['blocked'], inputs['deploy'], inputs['fees'])
        baseline = v2.fixed_replay(bundle, inputs)
        results[scenario] = {'v2': summary(baseline)}
        assert global_study.score(baseline) == archived[scenario]['v2']
        for key, run in variants.items():
            book = run(days, *args)
            results[scenario][key] = summary(book)
            part = run(prefix, *args)
            checks[f'{scenario}_{key}'] = global_study.verify_base(part['ledger'], book['ledger'][:len(prefix)])
            for field in ('transfers', 'triggers'):
                assert part[field] == [e for e in book[field] if e['date'] <= global_study.PREFIX]
            if key == '5':
                assert global_study.score(book) == archived[scenario]['unified']
            if scenario == 'main':
                if key == '5':
                    assert book == archived_book
                entry = global_study.entry_date_check
                compare = FunctionType(entry.__code__, {**entry.__globals__, 'unified_replay': run})
                start_check = compare(bundle, inputs, sleeves)
                assert start_check['v2'] == archived_starts['v2']
                if key == '5':
                    assert start_check == archived_starts
                starts.update(v2=start_check['v2'])
                starts[key] = start_check['unified']
                save(folder, f'accounts/{key}.json', book)
        print(scenario + ' PASS', flush=True)
    save(folder, 'results.json', results)
    save(folder, 'entry_dates.json', starts)
    save(folder, 'checks.json', checks)
    report(folder, results, starts)


if __name__ == '__main__':
    main()
