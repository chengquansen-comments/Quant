"""Use closed-bar technicals to estimate first-quote touch probabilities for V5."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import inspect
from itertools import product
from pathlib import Path

from .ml_models import StandardScaler, make_pipeline, threadpool_limits
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

from tools.data_center.storage import UTC, atomic_write
from . import dual_tactical_indicators as indicators
from . import weather_independent_v5_limits as v5
from . import weather_v5_limit_session_plan as plan
from . import weather_v5_wider_limit_gap as gap_study
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha
from .weather_v2_long_search import local_variant
from .weather_v3_leverage_inputs import ASSETS


STUDY = 'weather_v5_touch_forecast'
REFERENCE = 'weather_v5_indicator_limits_20261125T234926_567695Z'
GAPS = (50, 75, 100, 125)
THRESHOLDS = {'p40': .40, 'p55': .55, 'p70': .70}
MINUTES = 180
WINDOWS = dict(fit=('2026-07-29', '2026-08-31'), tune=('2026-09-01', '2026-09-30'),
               validation=('2026-10-01', '2026-11-20'), latest_three=('2026-11-23', '2026-11-25'))


def technical_snapshots(closes):
    features = indicators.technicals(closes)
    lag = 3 * indicators.FIVE
    snapshots = {}
    for t, row in features.items():
        if t-lag not in features:
            continue
        prior = features[t-lag]
        snapshots[t] = (row['hist'], row['rsi']-50, row['z'], row['hist']-prior['hist'],
                        row['rsi']-prior['rsi'], row['z']-prior['z'])
    return snapshots


def label_rows(bundle, calendar, marks):
    tape, fixed, _ = bundle['v5_limits']
    rows = []
    for day, asset in product((d for d in bundle['sample'] if d >= v5.FIRST), ASSETS):
        signal = bundle['previous'][day]
        cutoff = calendar[signal][1]
        bars = tape[asset][day]['pre'][:MINUTES]
        if [r['time'] for r in bars] != list(range(cutoff, cutoff+MINUTES*60_000, 60_000)):
            raise ValueError(f'Incomplete first-quote label window {asset} {day}')
        traded = [r for r in bars if r['trades']]
        if not traded:
            raise ValueError(f'No trades in the first-quote label window {asset} {day}')
        high, low = max(r['high'] for r in traded), min(r['low'] for r in traded)
        features = marks[asset][cutoff]
        for side, gap in product((1, -1), GAPS):
            anchor = fixed.limit_price(asset, side, signal, day)
            quote = v5.limit.continuous.stage.bounded_price(anchor, anchor*(1-side*gap/10_000), side)
            hit = int(low < quote if side > 0 else high > quote)
            x = (gap, side, *(int(asset == a) for a in ASSETS), *(side*f for f in features))
            rows.append(dict(day=day, asset=asset, side=side, gap=gap, cutoff=cutoff,
                             label_end=cutoff+MINUTES*60_000, anchor=anchor, quote=quote, x=x, hit=hit))
    return rows


def between(rows, window):
    left, right = window
    return [r for r in rows if left <= r['day'] <= right]


def probabilities(train, validation):
    if max(r['label_end'] for r in train) > min(r['cutoff'] for r in validation):
        raise ValueError('Training labels overlap the quote decision time')
    model = make_pipeline(StandardScaler(), LogisticRegression(C=.5, max_iter=1000, random_state=0))
    with threadpool_limits(limits=1):
        model.fit([r['x'] for r in train], [r['hit'] for r in train])
        raw = model.predict_proba([r['x'] for r in validation])[:, 1]
    averages, counts = Counter(), Counter()
    for row in train:
        key = row['asset'], row['side'], row['gap']
        averages[key] += row['hit']
        counts[key] += 1
    predictions = {}
    for row, predicted in zip(validation, raw, strict=True):
        asset, side, gap = row['asset'], row['side'], row['gap']
        group = predictions.setdefault((row['day'], asset, side), {})
        key = asset, side, gap
        empirical = (averages[key]+1)/(counts[key]+2)
        # More distant quotes cannot be touched without crossing nearer quotes first.
        model_prob = min(float(predicted), group[GAPS[GAPS.index(gap)-1]][0]) if gap != GAPS[0] else float(predicted)
        group[gap] = (model_prob, empirical)
    return predictions


def score_probabilities(rows, estimates):
    out = dict(rows=len(rows), sessions=len({r['day'] for r in rows}))
    y = [r['hit'] for r in rows]
    for i, name in enumerate(('model', 'historical_frequency')):
        prob = [estimates[r['day'], r['asset'], r['side']][r['gap']][i] for r in rows]
        out[name] = dict(brier=float(brier_score_loss(y, prob)), log_loss=float(log_loss(y, prob, labels=[0, 1])),
                         auc=float(roc_auc_score(y, prob)) if len(set(y)) == 2 else None)
    return out


def choose_gap(estimates, threshold, day, asset, side):
    quotes = estimates.get((day, asset, side))
    if quotes is None:
        return 100
    return max((gap for gap, (p, _) in quotes.items() if p >= threshold), default=GAPS[0])


def build_replay(estimates, threshold, calendar):
    def choose_offset(asset, signal, day, quantity, first_minute):
        if signal >= day or calendar[signal][1] != first_minute:
            raise ValueError(f'First quote used the wrong feature cutoff {asset} {signal} {day}')
        return choose_gap(estimates, threshold, day, asset, 1 if quantity > 0 else -1) / 10_000

    text = inspect.getsource(v5.limit.Exchange)
    original = "offset = self.offset if role=='short' else .005"
    if text.count(original) != 1:
        raise ValueError('Could not identify the V5 first quote rule')
    replacement = "offset = choose_offset(asset, signal, day, quantity, self.minutes[asset][day]['pre'][0]['time'])"
    namespace = {**vars(v5.limit), 'choose_offset': choose_offset}
    exec(compile(text.replace(original, replacement), '<V5 learned first quote>', 'exec'), namespace)
    return local_variant(v5.replay, 'exchange = limit.Exchange(', 'exchange = ForecastExchange(',
                         {'ForecastExchange': namespace['Exchange']})


def run():
    root = v5.ROOT
    original = root/'research'/REFERENCE
    precedent = read_json(original/'protocol.json')
    previous = read_json(original/'results.json')
    binding = read_json(root/'backtest_catalog'/REFERENCE/'backtest_record.json')
    bound = {str(original/name): digest for name, digest in binding['artifacts_sha256'].items()}
    if previous['protocol_sha256'] != bound[str(original/'protocol.json')]:
        raise ValueError('Prior indicator protocol does not match its results')
    evidence = {**precedent['data_visibility']['hashes'], **bound, str(Path(__file__).resolve()): sha(__file__)}
    verify_hashes(evidence)

    calendar = v5.limit.continuous.source.schedule(indicators.direct.mark_inputs.PREVIOUS, '2026-11-25')
    fresh_path = (root/'reports/v5_indicator_20261125_inputs/fresh_5m_marks.json').resolve()
    if sha(fresh_path) != evidence[str(fresh_path)]:
        raise ValueError('Recent five-minute mark snapshot changed')
    fresh = read_json(fresh_path)
    with ThreadPoolExecutor(max_workers=len(ASSETS)) as pool:
        loaded = dict(zip(ASSETS, pool.map(lambda a: indicators.historical_marks(a, calendar), ASSETS), strict=True))
    marks = {}
    for asset, (closes, hashes) in loaded.items():
        if any(evidence.get(path) != digest for path, digest in hashes.items()):
            raise ValueError(f'Unsealed historical mark data {asset}')
        five = indicators.FIVE
        bars = fresh['assets'][asset]
        if [r[0] for r in bars] != list(range(max(closes), calendar['2026-11-25'][1], five)):
            raise ValueError(f'Incomplete recent mark data {asset}')
        marks[asset] = technical_snapshots({**closes, **{r[0]+five: float(r[4]) for r in bars}})

    windows = {**precedent['windows'], **WINDOWS}
    costs = precedent['costs']
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder, 'protocol.json', dict(strategy_id=STUDY, baseline=v5.VERSION, source_run=REFERENCE,
        baseline_sha256=precedent['baseline_sha256'], windows=windows, costs=costs, initial_equity=precedent['initial_equity'],
        parameters=dict(bar_minutes=5, macd=(12, 26, 9), rsi=14, z_period=20, slope_minutes=15, horizon_minutes=MINUTES,
                        gaps_bps=GAPS, fallback_bps=50, start_before_tune_bps=100, thresholds=THRESHOLDS,
                        estimator='L2 LogisticRegression, C=0.5; StandardScaler fitted on training rows'),
        data_visibility=dict(as_of='2026-11-25', hashes=evidence),
        execution='每个常规盘收盘用该标的已完成的五分钟标记价和十五分钟指标变化预测。'
                  '标签只使用随后三小时有成交的分钟对各限价严格越价。按挂单方向统一指标方向。'
                  '取达到触价概率门槛的最远第一档，均未达到则用0.5%。第二档、数量和其他执行均按V5。',
        scoring='7月至8月拟合，9月按四成本最差Calmar相对固定1%选门槛。模型用截至9月底的数据重拟合后，'
                '10月起验证，最近3日另列。比较历史频率基线的Brier、Log Loss、AUC，以及策略收益、回撤和成交。'
                '四档价格的同日标签相关，82个交易日和已看过的历史样本限制了外推。'))
    protocol_hash = sha(folder/'protocol.json')
    print('RUN', folder, flush=True)
    try:
        bundle = v5.load_bundle()
        for prior, day, directory in gap_study.RECENT_INPUTS:
            plan.PRIOR, plan.DAY, plan.COLLECTED = prior, day, root/'reports'/directory
            bundle = plan.native_extension(bundle, plan.market_extension(bundle), read_json(plan.COLLECTED/'binance_completed_session.json'))
            print('DATA', day, flush=True)
        rows = label_rows(bundle, calendar, marks)
        source = {k: between(rows, w) for k, w in WINDOWS.items()}
        tune_estimates = probabilities(source['fit'], source['tune'])
        test_estimates = probabilities(source['fit']+source['tune'], source['validation']+source['latest_three'])
        estimates = {**tune_estimates, **test_estimates}
        scoring = {name: score_probabilities(source[name], estimates) for name in ('tune', 'validation', 'latest_three')}
        scoring['validation_1pct'] = score_probabilities([row for row in source['validation'] if row['gap'] == 100], estimates)
        print('PREDICTION', scoring['validation'], flush=True)

        variants = {'fixed_100': gap_study.wider_replay(100),
                    **{name: build_replay(estimates, cutoff, calendar) for name, cutoff in THRESHOLDS.items()}}
        results = {}
        for cost in costs:
            results[cost] = {}
            inputs = v5.scenario_inputs(bundle, cost)
            for variant, replay in variants.items():
                book, _, _, orders, *_ = replay(bundle, inputs)
                if book['status'] != 'ok':
                    raise ValueError(f'{cost} {variant} replay failed: {book.get("failure")}')
                metrics = v5.limit.lab.metrics(book['ledger'], windows)
                if variant == 'fixed_100':
                    sealed = previous['scenarios'][cost][variant]['metrics']
                    if {name: metrics[name] for name in sealed} != sealed:
                        raise ValueError(f'{cost} fixed 1% benchmark did not reproduce')
                fitted = {name: [o for o in orders if left <= o['date'] <= right]
                          for name, (left, right) in windows.items() if name in ('native', 'tune', 'validation', 'latest_three')}
                execution = {k: gap_study.execution_counts(orders) for k, orders in fitted.items()}
                if variant != 'fixed_100':
                    execution['validation']['chosen_gaps'] = dict(Counter(
                        str(choose_gap(estimates, THRESHOLDS[variant], order['date'], order['asset'],
                                       1 if order['stages'][0]['quantity'] > 0 else -1)) for order in fitted['validation']))
                results[cost][variant] = dict(metrics=metrics, execution=execution)
                print('DONE', cost, variant, f'{metrics["validation"]["return_in_window"]:.4%}', flush=True)

        scores = {case: {window: min(values[case]['metrics'][window]['calmar']-values['fixed_100']['metrics'][window]['calmar']
                                     for values in results.values()) for window in ('tune', 'validation', 'native')}
                  for case in THRESHOLDS}
        selected = max(scores, key=lambda case: scores[case]['tune'])
        save(folder, 'results.json', dict(strategy_id=STUDY, protocol_sha256=protocol_hash, benchmark_verified=True,
             windows=windows, prediction=scoring, sample_counts={k: len(v) for k, v in source.items()},
             selected_on_september=selected, worst_cost_calmar_delta=scores, scenarios=results))
        lines = ['# 半导体 V5 三指标触价概率挂单', '',
                 '|方案|真实合约收益|10月起收益|10月起最大收盘回撤|10月起Calmar|10月起成交／计划|',
                 '|---|---:|---:|---:|---:|---:|']
        for case in variants:
            item = results['main'][case]
            overall, row = item['metrics']['native'], item['metrics']['validation']
            fills = item['execution']['validation']
            label = '固定 1.0%' if case == 'fixed_100' else f'触价概率 {THRESHOLDS[case]:.0%}'
            lines.append(f'|{label}|{overall["return_in_window"]:.2%}|{row["return_in_window"]:.2%}|{row["drawdown"]:.2%}|'
                         f'{row["calmar"]:.3f}|{fills["filled"]}/{fills["orders"]}|')
        atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))
    except Exception as exc:
        save(folder, 'failed_run.json', dict(protocol_sha256=protocol_hash, error=type(exc).__name__, detail=str(exc)))
        raise
    print('COMPLETE', folder, flush=True)


if __name__ == '__main__':
    run()
