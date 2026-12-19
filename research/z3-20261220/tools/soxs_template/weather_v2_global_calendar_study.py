"""Replay four fixed calendars on the frozen V2 whole-portfolio allocator."""
import datetime as dt
from pathlib import Path
from types import FunctionType

from tools.data_center.storage import UTC, atomic_write
from . import weather_v2_global_band_study as bands
from .current_independent_monitor import load_active, v3
from .outer_research_study import save, sha


study, v2 = bands.global_study, bands.v2
REFERENCE = v2.three.ROOT / 'research/weather_v2_global_band_20261108T073211_710011Z'
LABELS = dict(v2='原 V2 分层', band4='整体 4 点', band5='整体 5 点', daily='每日', weekly='每周',
              biweekly='每两周', monthly='每月')


def calendar(bundle):
    days = bundle['sample']
    next_open = dict(zip(days, days[1:]))
    weeks = [d for d in next_open if d in bundle['ends']]
    return dict(daily=set(days), weekly={next_open[d] for d in weeks},
                biweekly={next_open[d] for d in weeks[1::2]},
                monthly={next_day for d, next_day in next_open.items() if d[:7] != next_day[:7]})


def on_calendar(dates):
    def substitute(original, before, after, extra):
        condition = 'leg, slices = breaches(values)\n        if leg or slices:'
        assert after.count(condition) == 1
        after = after.replace(condition, 'leg, slices = False, []\n        if day in calendar_days:')
        return study.local_variant(original, before, after, {**extra, 'calendar_days': dates})

    replay = study.unified_replay
    return FunctionType(replay.__code__, {**replay.__globals__, 'local_variant': substitute})


def report(folder, results, starts):
    lines = ['# 半导体晴雨 v2 固定周期整体再平衡', '',
             '2017-01-03 至 2026-11-05。每日开盘执行；周、双周、月度在完整周期后的下一开盘执行。',
             '双周首笔在 2017-01-13 收盘后的首个开盘执行，各资金启用日共用同一日历。到点按 V2 目标和储备规则调资。', '',
             '|方案|主情景年化|主情景最大回撤|主情景 Calmar|压力 Calmar|调资日|产生调资费用的天数|同日分歧|期末短腿单份最大权重极差|',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key, row in results['main'].items():
        m = row['metrics']['full']
        stress = results['stress'][key]['metrics']['full']
        path = starts[key]
        spread = max(max(c) - min(c) for c in zip(*path['terminal_short_weights'].values(), strict=True))
        lines.append(f"|{LABELS[key]}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['calmar']:.3f}|{stress['calmar']:.3f}|"
                     f"{row['days']}|{row['paid_days']}|{len(path['different_dates'])}|{100*spread:.2f} 点|")
    lines += ['', '|成本|方案|年化|最大回撤|Calmar|2019 回撤|2021 回撤|2022 回撤|近期回撤|调资日|整体调资费用（基点加总）|',
              '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for scenario, cases in results.items():
        for key, row in cases.items():
            metrics = row['metrics']
            m = metrics['full']
            dd = '|'.join(f"{metrics[k]['drawdown']:.2%}" for k in study.PERIODS[1:])
            fee = '—' if key == 'v2' else f"{row['global_fee_bp']:.2f}"
            lines.append(f"|{scenario}|{LABELS[key]}|{m['cagr']:.2%}|{m['drawdown']:.2%}|{m['calmar']:.3f}|"
                         f"{dd}|{row['days']}|{fee}|")
    lines += ['', '调资日包含只动用现金储备或摩擦为零的计划日。费用用各次调资前开盘净值归一后加总。',
              '同日分歧按 965 个共同交易日统计。各启用日从相同初始权重出发，承接同一套影子策略状态。',
              '回放使用历史开盘价格、固定资金费及已有成本口径。']
    atomic_write(folder / 'report.md', ('\n'.join(lines) + '\n').encode())


def main():
    bundle = v2.load_bundle()
    record, _, record_path = load_active(v3.PREVIOUS)
    archived = v2.three.read(REFERENCE / 'results.json')
    archived_starts = v2.three.read(REFERENCE / 'entry_dates.json')
    references = {'v2': 'v2', 'band4': '4', 'band5': '5'}
    starts = {key: archived_starts[name] for key, name in references.items()}
    days = bundle['sample']
    dates = calendar(bundle)
    assert min(dates['weekly']) == '2017-01-09'
    assert min(dates['biweekly']) == '2017-01-17'
    assert min(dates['monthly']) == '2017-02-01'
    assert dates['biweekly'] <= dates['weekly'] <= dates['daily'] and dates['monthly'] <= dates['daily']
    prefix = [d for d in days if d <= study.PREFIX]
    assert calendar({**bundle, 'sample': prefix}) == {k: {d for d in v if d <= study.PREFIX} for k, v in dates.items()}
    runs = dict(v2=v2.engine.portfolio_replay, band4=bands.with_band(4), band5=bands.with_band(5),
                **{k: on_calendar(v) for k, v in dates.items()})
    folder = v2.three.ROOT / 'research' / ('weather_v2_global_calendar_' + dt.datetime.now(UTC).strftime('%Y%m%dT%H%M%S_%fZ'))
    sources = (Path(__file__), Path(bands.__file__), Path(study.__file__), Path(v2.engine.__file__))
    refs = (record_path, *(REFERENCE / p for p in ('results.json', 'entry_dates.json', 'accounts/4.json', 'accounts/5.json')))
    save(folder, 'protocol.json', dict(base=record['id'], start=bundle['start'], end=bundle['end'], cases=LABELS,
        calendar={k: sorted(v) for k, v in dates.items()}, prefix=study.PREFIX, start_years=study.YEARS,
        inputs={**bundle['hashes'], **{str(p): sha(p) for p in refs}}, code={str(p): sha(p) for p in sources}))
    print('OUTPUT ' + str(folder), flush=True)
    results, checks = {}, {}
    for scenario in v2.base.SCENARIOS:
        inputs = v2.scenario_inputs(bundle, scenario)
        sleeves = inputs['short_series'] + [inputs['new_long'][s]['ledger'] for s in v2.three.SYMBOLS]
        args = (sleeves, inputs['blocked'], inputs['deploy'], inputs['fees'])
        results[scenario] = {}
        for key, run in runs.items():
            book = run(days, *args)
            stats = bands.summary(book)
            if key in references:
                assert stats == archived[scenario][references[key]]
            else:
                assert study.rebalance_dates(book) == dates[key]
            stats['paid_days'] = sum(any(name in ('outer', 'inner_0', 'inner_1', 'global') and fee > 1e-12
                                         for name, fee in e['costs'].items()) for e in book['transfers'])
            results[scenario][key] = stats
            if key in dates:
                part = run(prefix, *args)
                checks[f'{scenario}_{key}'] = study.verify_base(part['ledger'], book['ledger'][:len(prefix)])
                for field in ('transfers', 'triggers'):
                    assert part[field] == [e for e in book[field] if e['date'] <= study.PREFIX]
            if scenario == 'main':
                if key == 'v2':
                    assert book['ledger'] == v2.three.read(record['ledger'])['ledger']
                elif key in references:
                    assert book == v2.three.read(REFERENCE / 'accounts' / (references[key] + '.json'))
                else:
                    check = study.entry_date_check
                    compare = FunctionType(check.__code__, {**check.__globals__, 'unified_replay': run})
                    by_start = compare(bundle, inputs, sleeves)
                    assert by_start['v2'] == archived_starts['v2']
                    assert not by_start['unified']['different_dates']
                    starts[key] = by_start['unified']
                    save(folder, f'accounts/{key}.json', book)
        print(scenario + ' PASS', flush=True)
    save(folder, 'results.json', results)
    save(folder, 'entry_dates.json', starts)
    save(folder, 'checks.json', checks)
    report(folder, results, starts)


if __name__ == '__main__':
    main()
