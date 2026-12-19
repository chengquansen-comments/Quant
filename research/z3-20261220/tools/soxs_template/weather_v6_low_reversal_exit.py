"""Study SOXX low-reversal exits against the frozen V6 five-day overlay."""

from dataclasses import asdict, dataclass
from datetime import datetime
from itertools import product
from math import log
from pathlib import Path

from tools.data_center.storage import UTC, atomic_write
from . import weather_v6_low_reversal_refine as prior
from .current_independent_monitor import load_active
from .d1_parameter_study import bound
from .decade_credit_study import verify_hashes
from .outer_research_study import save, sha


STUDY = 'weather_v6_low_reversal_exit'
SOURCE = 'weather_v6_low_reversal_refine_20261126T231654_701007Z'
SOURCE_CONTROLS = {'daily_cut': 'A', 'original': 'AD', 'hold_3': 'adx25_rsi40_price_3',
                   'hold_5': 'adx25_rsi40_price_5'}
v6 = prior.v6
selected = prior.selected
MIN_FOLDS = 2


@dataclass(frozen=True)
class Exit:
    limit: int
    extension: str = ''
    strength: float = 0.
    early: str = ''
    threshold: float = 0.
    grace: int = 0


def cases():
    rules = {'original': Exit(0), **{f'hold_{n}': Exit(n) for n in (3, 5, 7, 10)}}
    strengths = {'gain': (0., .15, .30), 'band': (.35, .55, .75), 'rsi': (0., 4., 8.)}
    for (name, levels), limit in product(strengths.items(), (8, 10)):
        for level in levels:
            rules[f'extend_{name}_{level:g}_{limit}'] = Exit(limit, name, level)
    stops = {'loss': (0., .15, .30), 'giveback': (.25, .50, .75)}
    for (name, levels), grace in product(stops.items(), (1, 2)):
        for level in levels:
            rules[f'early_{name}_{level:g}_{grace}'] = Exit(5, early=name, threshold=level, grace=grace)
    for strength, threshold in product((0., .15), (.25, .50)):
        rules[f'gain_{strength:g}_giveback_{threshold:g}'] = Exit(10, 'gain', strength, 'giveback', threshold, 1)
    return rules


def targets(history, info, raw, confirms, rule):
    loan = {}
    start = None
    for index, day in enumerate(history):
        if raw.get(day) != 'low':
            start = None
            continue
        today = info[day]
        close = log(today.close)
        if day in confirms:
            start = index
            anchor_close = peak = close
            anchor_rsi = today.rsi
            width = (today.middle - today.lower) / today.middle
        if start is None:
            continue
        age = index - start
        peak = max(peak, close)
        gain = (close - anchor_close) / width
        giveback = (peak - close) / width
        enough = {'gain': gain, 'band': (today.close - today.lower) / (today.middle - today.lower),
                  'rsi': today.rsi - anchor_rsi}
        failed = {'loss': -gain, 'giveback': giveback}
        if ((rule.limit and age >= rule.limit)
                or (rule.early and age >= rule.grace and failed[rule.early] > rule.threshold)
                or (rule.extension and age >= 5 and enough[rule.extension] < rule.strength)):
            start = None
            continue
        loan[day] = prior.FULL_GEAR
    return loan


def scores(results):
    rows = {}
    for name in results['main']:
        costs = list(results.values())
        minimum = min(c[name]['activity']['train']['episodes'] for c in costs)
        folds = min(sum(c[name]['activity'][w]['episodes'] > 0 for w in selected.TRAIN_FOLDS) for c in costs)
        deltas = {w: min(c[name]['metrics'][w]['calmar'] - c['hold_5']['metrics'][w]['calmar'] for c in costs)
                  for w in selected.SCORING_WINDOWS}
        rows[name] = dict(episodes=minimum, folds=folds, deltas=deltas,
                          eligible=name not in ('daily_cut', 'original') and
                          minimum >= prior.MIN_TRAIN_EPISODES and folds >= MIN_FOLDS)
    ranking = sorted((name for name, s in rows.items() if s['eligible']),
                     key=lambda name: (-round(rows[name]['deltas']['train'], 10),
                                       -round(min(rows[name]['deltas'][w] for w in selected.TRAIN_FOLDS), 10),
                                       name != 'hold_5', name))
    return ranking, rows


def replay(bundle, cost, terms, windows, schedules, frozen):
    dates, previous, history = bundle['sample'], bundle['previous'], bundle['days']
    flags = selected.local.bands.states(bundle['market']['SOXX'], history)
    cut = {previous[d] for d in selected.cap_days(dates, previous, flags, 'z10', .75, 5)}
    _, _, market, _, plans, short, _ = v6.replay(bundle, v6.scenario_inputs(bundle, cost))
    allowed = selected.attack.protection(bundle, short, plans)
    reduced = {day: min(plan, .75) if day in cut else plan for day, plan in plans.items()}
    cache, rows = {}, {}
    for name, loans in {'daily_cut': {}, **schedules}.items():
        desired = prior.run_targets(plans, reduced, loans, allowed)
        signature = tuple((day, size) for day, size in desired.items() if size != reduced[day])
        if signature not in cache:
            book = v6.V5.capped_replay(dates, market, desired, gross_cap=selected.RISK_CAP,
                                       trade_fee=terms['external_trade_fee'], borrow_rate=terms['external_borrow'])
            if book['status'] != 'ok':
                raise ValueError(f'Replay failed {cost}/{name}: {book["failure"]}')
            ledger = book['ledger']
            if name == 'daily_cut':
                control = ledger
            cache[signature] = dict(metrics=selected.metrics(ledger, windows),
                                    activity=prior.added_days((control, ledger), windows))
        rows[name] = cache[signature]
        if name in SOURCE_CONTROLS:
            check = frozen[SOURCE_CONTROLS[name]]
            selected.frozen_controls(rows[name]['metrics'], check['metrics'])
            assert rows[name]['activity'] == check['activity'], (cost, name)
    return rows, len(cache)


def run():
    root = v6.V5.ROOT
    _, source, fixed, evidence = bound(root, SOURCE)
    record, _, path = load_active(v6.ACTIVE, version=v6.VERSION)
    if source['baseline_sha256'] != sha(path) or not fixed['baselines_verified']:
        raise ValueError('Frozen V6 baseline changed')
    evidence[str(Path(__file__).resolve())] = sha(__file__)
    verify_hashes(evidence)
    costs, windows = source['costs'], fixed['windows']
    rules = cases()
    folder = root/'research'/f'{STUDY}_{datetime.now(UTC):%Y%m%dT%H%M%S_%fZ}'
    save(folder, 'protocol.json', dict(strategy_id=STUDY, source_run=SOURCE, baseline='日线减仓＋低位2倍固定5日',
        baseline_sha256=sha(path), windows=windows, costs=costs, initial_equity=source['initial_equity'],
        parameters=dict(cases={k: asdict(v) for k, v in rules.items()}, fixed_days=5, low_gear=2.,
                        adx=25, rsi=40, breakdown_cap=(.75, 5), minimum_train_episodes=prior.MIN_TRAIN_EPISODES,
                        minimum_train_folds=MIN_FOLDS),
        data_visibility=dict(as_of=record['through_date'], contract_from=v6.V5.FIRST, hashes=evidence,
                             signal='完成的 SOXX 日线，收盘确认后次开盘执行。'),
        execution='固定入场、日线减仓、V6杠杆许可、资金成本和170%开盘名义上限。'
                  '固定3、5、7、10日与原自然退出并列。第5个交易日收盘后，以涨幅、带内位置或RSI恢复逐日判断续持。'
                  '另一组在前1或2日后用低于确认价或自最高收盘回吐提前退出。对数涨跌除以确认日布林半带宽占中轨比例。'
                  '到期、回中轨或再出下轨后结束，等待下一次触轨和确认。计时不等首次加仓成交。',
        scoring='2017至2023年四成本相对固定5日的最小Calmar增量优先，至少五轮实际加仓并覆盖至少两个训练子段。'
                '同分依次取三个训练子段的最差增量、固定5日、方案名。原自然退出为并列对照。'
                '2024年起、2026年3月和真实合约段为已见历史复核。'))
    digest = sha(folder/'protocol.json')
    print('RUN', folder, flush=True)
    try:
        bundle = v6.load_bundle()
        assert bundle['end'] == record['through_date']
        history = bundle['days']
        info = prior.indicator_features(bundle['market']['SOXX'], history)
        raw, confirms = prior.INDICATORS.reversals(dict.fromkeys(history, {'cycle': 'normal'}), info, (25, 40, 60.))
        assert targets(history, info, raw, confirms, rules['hold_5']) == prior.low_states(
            history, info, raw, confirms, prior.Rule(hold=5))
        prefix = [day for day in history if day <= windows['train'][1]]
        prefix_info = prior.indicator_features(bundle['market']['SOXX'], prefix)
        prefix_raw, prefix_confirms = prior.INDICATORS.reversals(
            dict.fromkeys(prefix, {'cycle': 'normal'}), prefix_info, (25, 40, 60.))
        schedules = {k: targets(history, info, raw, confirms, v) for k, v in rules.items()}
        for k, v in rules.items():
            assert targets(prefix, prefix_info, prefix_raw, prefix_confirms, v) == {
                day: gear for day, gear in schedules[k].items() if day <= prefix[-1]}
        outcomes, distinct = {}, {}
        for cost, terms in costs.items():
            outcomes[cost], distinct[cost] = replay(bundle, cost, terms, windows, schedules, fixed['scenarios'][cost])
            print('DONE', cost, distinct[cost], flush=True)
        ranking, rows = scores(outcomes)
        save(folder, 'results.json', dict(strategy_id=STUDY, protocol_sha256=digest,
            baselines_verified=True, windows=windows, cases={k: asdict(v) for k, v in rules.items()},
            selected=ranking[0], ranking=ranking, selection_scores=rows, unique_executed_plans=distinct, scenarios=outcomes))
        lines = ['# V6 低位两倍动态退出', '',
                 '|方案|训练四成本最差增量|训练加仓轮数|全期主成本 Calmar|2024年起主成本 Calmar|3月收益／回撤|',
                 '|---|---:|---:|---:|---:|---:|']
        for name in dict.fromkeys([*SOURCE_CONTROLS, *ranking, *rules]):
            metrics = outcomes['main'][name]['metrics']
            march = metrics['march']
            lines.append(f'|{name}|{rows[name]["deltas"]["train"]:+.3f}|{rows[name]["episodes"]}|'
                         f'{metrics["full"]["calmar"]:.3f}|{metrics["holdout"]["calmar"]:.3f}|'
                         f'{march["return_in_window"]:.2%}／{march["drawdown"]:.2%}|')
        atomic_write(folder/'report.md', ('\n'.join(lines)+'\n').encode('utf-8'))
    except Exception as exc:
        save(folder, 'failed_run.json', dict(protocol_sha256=digest, error=type(exc).__name__, detail=str(exc)))
        raise
    print('COMPLETE', folder, flush=True)


if __name__ == '__main__':
    run()
