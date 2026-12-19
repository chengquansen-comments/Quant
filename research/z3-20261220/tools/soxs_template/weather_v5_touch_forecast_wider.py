"""Sweep quote bounds and touch thresholds in the sealed V5 fifteen-minute study."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from itertools import product
from pathlib import Path
from types import FunctionType, SimpleNamespace

from tools.data_center.storage import UTC, atomic_write
from . import weather_v5_touch_forecast as base
from . import weather_v5_touch_forecast_15m as fifteen
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'weather_v5_touch_forecast_wider'
REFERENCE = 'weather_v5_touch_forecast_15m_20261126T003351_677023Z'
GAPS = (50, 75, 100, 125, 150, 200, 250, 300)
CAPS = (125, 200, 300)
THRESHOLDS = (25, 40, 55)
POLICIES = {f'cap{cap}_p{p}': (cap, p/100) for cap, p in product(CAPS, THRESHOLDS)}


def with_globals(function, **overrides):
    return FunctionType(function.__code__, {**function.__globals__, **overrides}, function.__name__)


label_rows = with_globals(base.label_rows, GAPS=GAPS)
probabilities = with_globals(base.probabilities, GAPS=GAPS)
next_examples = with_globals(fifteen.next_examples, forecast=SimpleNamespace(ASSETS=base.ASSETS, GAPS=GAPS, v5=base.v5))


def choose_gap(estimates, policy, day, asset, side):
    quotes = estimates.get((day, asset, side))
    if quotes is None:
        return 100
    cap, threshold = policy
    return max((gap for gap, (p, _) in quotes.items() if gap <= cap and p >= threshold), default=GAPS[0])


build_replay = with_globals(base.build_replay, choose_gap=choose_gap)


def comparison(results, name, ref, window):
    pairs = [(cases[name]['metrics'][window], cases[ref]['metrics'][window]) for cases in results.values()]
    return dict(worst_return_delta=min(a['return_in_window']-b['return_in_window'] for a, b in pairs),
                worst_drawdown_increase=max(a['drawdown']-b['drawdown'] for a, b in pairs),
                worst_calmar_delta=min(a['calmar']-b['calmar'] for a, b in pairs))


def predict_quote_example(rows, estimates):
    quote = {}
    for row in rows:
        if row['asset'] != 'SOXS':
            continue
        side, gap = row['side'], row['gap']
        direction = 'buy' if side > 0 else 'sell'
        probs = estimates[row['day'], row['asset'], side][gap]
        quote.setdefault(direction, {})[str(gap)] = dict(price=row['price'], probability=probs[0], historical_frequency=probs[1])
    return dict(cutoff_ms=rows[0]['cutoff'], anchor=next(row['anchor'] for row in rows if row['asset'] == 'SOXS'),
                quotes=quote, selections={name: {label: choose_gap(estimates, policy, rows[0]['day'], 'SOXS', side)
                                                 for label, side in (('buy', 1), ('sell', -1))} for name, policy in POLICIES.items()})


def run():
    v5 = base.v5
    root = v5.ROOT
    old = root/'research'/REFERENCE
    protocol = read_json(old/'protocol.json')
    previous = read_json(old/'results.json')
    binding = read_json(root/'backtest_catalog'/REFERENCE/'backtest_record.json')
    evidence = {**protocol['data_visibility']['hashes'], **{str(old/f): digest for f, digest in binding['artifacts_sha256'].items()},
                str(Path(__file__).resolve()): sha(__file__)}
    if previous['protocol_sha256'] != evidence[str(old/'protocol.json')] or protocol['parameters']['bar_minutes'] != 15:
        raise ValueError('Prior fifteen-minute reference is not bound to its results')
    verify_hashes(evidence)
    calendar = v5.limit.continuous.source.schedule(base.indicators.direct.mark_inputs.PREVIOUS, '2026-11-25')
    fresh = read_json(root/'reports/v5_indicator_20261125_inputs/fresh_5m_marks.json')
    with ThreadPoolExecutor(max_workers=len(base.ASSETS)) as pool:
        histories = dict(zip(base.ASSETS, pool.map(lambda a: fifteen.historical_marks(a, calendar), base.ASSETS), strict=True))
    marks = {}
    for asset, (closes, hashes) in histories.items():
        if any(evidence.get(path) != digest for path, digest in hashes.items()):
            raise ValueError(f'Unsealed historical mark data {asset}')
        five = base.indicators.FIVE
        bars = fresh['assets'][asset]
        if [r[0] for r in bars] != list(range(max(closes), calendar['2026-11-25'][1], five)):
            raise ValueError(f'Incomplete recent mark data {asset}')
        marks[asset] = fifteen.features({**closes, **{r[0]+five: float(r[4]) for r in bars if (r[0]+five) % fifteen.BAR == 0}})

    windows, costs = protocol['windows'], protocol['costs']
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder, 'protocol.json', dict(strategy_id=STUDY, baseline=v5.VERSION, source_run=REFERENCE,
        baseline_sha256=protocol['baseline_sha256'], windows=windows, costs=costs, initial_equity=protocol['initial_equity'],
        parameters={**protocol['parameters'], 'gaps_bps': GAPS, 'caps_bps': CAPS, 'thresholds': THRESHOLDS, 'policies': POLICIES},
        data_visibility=protocol['data_visibility'] | {'hashes': evidence},
        execution='保留15分钟三指标和随后3小时触价标签。拟合时加入更远价位，回放在每个配置的上限内取达到概率门槛的最远第一档。'
                  '均未达标用0.5%，第二档和其他执行按V5。',
        scoring='7至8月拟合，9月在四成本收益均不降且收盘最大回撤均不增的配置中按最差Calmar增量排序。'
                '无合格配置时以固定1%为主方案，单列未设门槛的排名首位。10月起冻结核验。'
                '报价上限1.25%的旧模型作为封存对照。同口径分列宽档和原价距内的触价预测准度。'))
    protocol_hash = sha(folder/'protocol.json')
    print('RUN', folder, flush=True)

    try:
        bundle = v5.load_bundle()
        for prior, day, directory in base.gap_study.RECENT_INPUTS:
            base.plan.PRIOR, base.plan.DAY, base.plan.COLLECTED = prior, day, root/'reports'/directory
            extension = base.plan.market_extension(bundle)
            bundle = base.plan.native_extension(bundle, extension, read_json(base.plan.COLLECTED/'binance_completed_session.json'))
            print('DATA', day, flush=True)
        labeled = label_rows(bundle, calendar, marks)
        source = {key: base.between(labeled, dates) for key, dates in base.WINDOWS.items()}
        examples = next_examples(bundle, calendar, marks)
        estimates = {**probabilities(source['fit'], source['tune']),
                     **probabilities(source['fit']+source['tune'], source['validation']+source['latest_three']+examples)}
        prediction = {window: base.score_probabilities(source[window], estimates) for window in ('tune', 'validation', 'latest_three')}
        prediction['validation_narrow'] = base.score_probabilities([r for r in source['validation'] if r['gap'] <= 125], estimates)
        variants = {'fixed_100': base.gap_study.wider_replay(100),
                    **{name: build_replay(estimates, policy, calendar) for name, policy in POLICIES.items()}}
        results = {}
        old_selection = previous['selected_on_september']
        for cost in costs:
            inputs = v5.scenario_inputs(bundle, cost)
            results[cost] = {'narrow_old': previous['scenarios'][cost][old_selection]}
            for name, replay in variants.items():
                book, _, _, orders, *_ = replay(bundle, inputs)
                if book['status'] != 'ok':
                    raise ValueError(f'{cost} {name} replay failed: {book.get("failure")}')
                metrics = v5.limit.lab.metrics(book['ledger'], windows)
                if name == 'fixed_100' and metrics != previous['scenarios'][cost]['fixed_100']['metrics']:
                    raise ValueError(f'{cost} fixed 1% benchmark did not reproduce')
                executions = {}
                for scope in ('native', 'tune', 'validation', 'latest_three'):
                    left, right = windows[scope]
                    observed = [o for o in orders if left <= o['date'] <= right]
                    executions[scope] = base.gap_study.execution_counts(observed)
                    if name in POLICIES:
                        executions[scope]['chosen_gaps'] = dict(Counter(
                            str(choose_gap(estimates, POLICIES[name], o['date'], o['asset'],
                                           1 if o['stages'][0]['quantity'] > 0 else -1)) for o in observed))
                results[cost][name] = dict(metrics=metrics, execution=executions)
                print('DONE', cost, name, f'{metrics["validation"]["return_in_window"]:.4%}', flush=True)

        deltas = {name: {window: comparison(results, name, 'fixed_100', window) for window in ('tune', 'validation', 'native')}
                  for name in POLICIES}
        rank = sorted(POLICIES, key=lambda n: deltas[n]['tune']['worst_calmar_delta'], reverse=True)
        eligible = [n for n in rank if deltas[n]['tune']['worst_return_delta'] >= -1e-10
                    and deltas[n]['tune']['worst_drawdown_increase'] <= 1e-10]
        selected = eligible[0] if eligible else 'fixed_100'
        save(folder, 'results.json', dict(strategy_id=STUDY, protocol_sha256=protocol_hash, windows=windows,
             baseline_verified=True, old_selection=old_selection, selected_on_september=selected,
             unconstrained_september_rank=rank, eligible_september=eligible, deltas=deltas, prediction=prediction,
             prior_prediction=previous['prediction'], quote_example=predict_quote_example(examples, estimates), scenarios=results))

        lines = ['# 半导体 V5 扩大触价预测报价范围', '',
                 '|方案|9 月收益|验证收益|验证最大收盘回撤|验证 Calmar|压力验证收益|成交／计划|',
                 '|---|---:|---:|---:|---:|---:|---:|']
        labels = dict(fixed_100='固定 1%', narrow_old='原 1.25% 上限模型')
        for name in ('fixed_100', 'narrow_old', *POLICIES):
            item = results['main'][name]
            tuned, row = item['metrics']['tune'], item['metrics']['validation']
            stress = results['stress'][name]['metrics']['validation']
            filled = item['execution']['validation']
            if name in POLICIES:
                cap, threshold = POLICIES[name]
                label = f'{cap/100:g}% 上限，{threshold:.0%} 门槛'
            else:
                label = labels[name]
            lines.append(f'|{label}|{tuned["return_in_window"]:.2%}|{row["return_in_window"]:.2%}|{row["drawdown"]:.2%}|'
                         f'{row["calmar"]:.3f}|{stress["return_in_window"]:.2%}|{filled["filled"]}/{filled["orders"]}|')
        atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))
    except Exception as exc:
        save(folder, 'failed_run.json', dict(protocol_sha256=protocol_hash, error=type(exc).__name__, detail=str(exc)))
        raise
    print('COMPLETE', folder, flush=True)


if __name__ == '__main__':
    run()
