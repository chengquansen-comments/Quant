"""Keep V5 quotes at 1% unless a directional overnight tail is forecast."""

import inspect
import math
from itertools import product

from . import weather_v5_continuous_quote as continuous
from . import weather_v5_touch_forecast_wider as wider


STUDY = 'weather_v5_overnight_extremes'
REFERENCE = 'weather_v5_continuous_quote_20261126T011039_180884Z'
TRIGGERS = (50, 65, 80)
EXECUTABLE_PROBABILITIES = (60, 75, 90)
PROBABILITY_EDGE = .10
MIN_TRIGGER_SESSIONS = 3
POLICIES = {f'tail{tail}_fill{fill}': (tail/100, fill/100)
            for tail, fill in product(TRIGGERS, EXECUTABLE_PROBABILITIES)}


def tail_features(closes):
    bar = wider.fifteen.BAR
    rows = wider.fifteen.features(closes)
    output = {}
    for stamp, technical in rows.items():
        steps = [closes[stamp-i*bar] for i in range(16, -1, -1)]
        realized = math.sqrt(sum(math.log(b/a)**2 for a, b in zip(steps, steps[1:])))
        output[stamp] = (*technical, realized)
    return output


def feature_vector(asset, side, gap, state, minutes):
    return (gap, side, *(int(asset == name) for name in wider.base.ASSETS),
            *(side*v for v in state[:-1]), state[-1], math.log1p(minutes/60))


def label_rows(bundle, calendar, marks):
    v5 = wider.base.v5
    tape, fixed, _ = bundle['v5_limits']
    data = []
    for day, asset in product((d for d in bundle['sample'] if d >= v5.FIRST), wider.base.ASSETS):
        signal = bundle['previous'][day]
        cutoff = calendar[signal][1]
        opening = calendar[day][0]
        minutes = (opening-cutoff)//60_000
        bars = tape[asset][day]['pre']
        if [r['time'] for r in bars] != list(range(cutoff, opening, 60_000)):
            raise ValueError(f'Incomplete close-to-open tape {asset} {day}')
        traded = [r for r in bars if r['trades']]
        if not traded:
            raise ValueError(f'Empty close-to-open tape {asset} {day}')
        lower, upper = min(b['low'] for b in traded), max(b['high'] for b in traded)
        for side, gap in product((1, -1), wider.GAPS):
            anchor = fixed.limit_price(asset, side, signal, day)
            price = v5.limit.continuous.stage.bounded_price(anchor, anchor*(1-side*gap/10_000), side)
            hit = int(lower < price if side > 0 else upper > price)
            data.append(dict(day=day, asset=asset, side=side, gap=gap, cutoff=cutoff, label_end=opening,
                             x=feature_vector(asset, side, gap, marks[asset][cutoff], minutes), hit=hit))
    return data


def next_examples(bundle, calendar, marks):
    v5 = wider.base.v5
    as_of, next_day = bundle['end'], '2026-11-27'
    cutoff = calendar[as_of][1]
    opening, _ = v5.limit.continuous.source.schedule(as_of, next_day)[next_day]
    _, fixed, _ = bundle['v5_limits']
    minutes = (opening-cutoff)//60_000
    rows = []
    for asset, side, gap in product(wider.base.ASSETS, (1, -1), wider.GAPS):
        anchor = fixed.limit_price(asset, side, as_of, next_day)
        price = v5.limit.continuous.stage.bounded_price(anchor, anchor*(1-side*gap/10_000), side)
        rows.append(dict(day=next_day, asset=asset, side=side, gap=gap, cutoff=cutoff, anchor=anchor, price=price,
                         x=feature_vector(asset, side, gap, marks[asset][cutoff], minutes)))
    return rows


def tail_quote(estimates, policy, day, asset, side, anchor):
    quote = wider.base.v5.limit.continuous.stage.bounded_price
    fixed = quote(anchor, anchor*(1-side*.01), side)
    levels = estimates.get((day, asset, side))
    if levels is None:
        return fixed
    minimum_tail, minimum_fill = policy
    p_tail, historical = levels[300]
    if p_tail < minimum_tail or p_tail-historical < PROBABILITY_EDGE or levels[200][0] < minimum_fill:
        return fixed
    return continuous.first_quote(estimates, (300, minimum_fill), day, asset, side, anchor)


build_replay = wider.with_globals(continuous.build_replay, first_quote=tail_quote)


def extreme_statistics(orders, bundle, actual_tails):
    _, fixed, _ = bundle['v5_limits']
    extremes = []
    for order in orders:
        quote = order['stages'][0]
        anchor = fixed.limit_price(order['asset'], quote['quantity'], order['signal_date'], order['date'])
        if abs(quote['limit']/anchor-1) > .015:
            extremes.append(order)
    return dict(extreme_orders=len(extremes), extreme_days=len({o['date'] for o in extremes}),
                extreme_pre_fills=sum(any(r['phase'] == 'pre' for r in o['fills']) for o in extremes),
                extreme_any_fills=sum(bool(o['fills']) for o in extremes),
                three_percent_realized=sum(actual_tails[o['date'], o['asset'], 1 if o['stages'][0]['quantity'] > 0 else -1]
                                           for o in extremes))


def example(rows, estimates):
    anchor = next(row['anchor'] for row in rows if row['asset'] == 'SOXS')
    day, cutoff = rows[0]['day'], rows[0]['cutoff']
    return dict(for_session=day, cutoff_ms=cutoff, anchor=anchor,
                tail_probabilities={name: estimates[day, 'SOXS', side][300] for name, side in (('buy', 1), ('sell', -1))},
                quotes={name: {key: tail_quote(estimates, policy, day, 'SOXS', side, anchor)
                               for key, side in (('buy', 1), ('sell', -1))} for name, policy in POLICIES.items()})


def run():
    code = inspect.getsource(wider.run)
    changes = (
        ('str(Path(__file__).resolve()): sha(__file__)}',
         'str(Path(__file__).resolve()): sha(__file__), str(Path(continuous.__file__).resolve()): sha(continuous.__file__)}'),
        ('fifteen.features({**closes', 'tail_features({**closes'),
        ("parameters={**protocol['parameters'], 'gaps_bps': GAPS, 'caps_bps': CAPS, 'thresholds': THRESHOLDS, 'policies': POLICIES},",
         "parameters=dict(bar_minutes=15, macd=(12,26,9), rsi=14, z_period=20, warmup_bars=60, slope_minutes=15, "
         "estimator=protocol['parameters']['estimator'], gaps_bps=GAPS, policies=POLICIES, "
         "overnight_horizon='prior_close_to_next_open', extreme_tail_bps=300, tail_triggers_pct=TRIGGERS, "
         "execution_threshold_pct=EXECUTABLE_PROBABILITIES, min_edge=PROBABILITY_EDGE, "
         "min_tune_sessions=MIN_TRIGGER_SESSIONS, realized_vol_bars=16, fallback_bps=100, second_gap_bps=0),"),
        ("execution='保留15分钟三指标和随后3小时触价标签。拟合时加入更远价位，回放在每个配置的上限内取达到概率门槛的最远第一档。'\n"
         "                  '均未达标用0.5%，第二档和其他执行按V5。',",
         "execution='用前收前已完成的15分钟三指标、最近四小时已实现波动及已知隔夜时长，预测标的从前收至次开盘的同方向极端触价。'\n"
         "                  '3% 触价高于门槛且比训练期历史频率高至少十个百分点，且2%档可达成交门槛，才使用2%至3%连续报价。'\n"
         "                  '常态第一档固定1%，第二档仍取前收。严格越价，沿用V5原账本与仓位。',"),
        ("'报价上限1.25%的旧模型作为封存对照。同口径分列宽档和原价距内的触价预测准度。'",
         "'要求各成本至少三个独立交易日启用极限报价。之前连续报价选型作为封存对照。3%标签单列准度。'"),
        ('labeled = label_rows(bundle, calendar, marks)', 'labeled = label_rows(bundle, calendar, marks)\n'
         "        actual_tails = {(r['day'], r['asset'], r['side']): r['hit'] for r in labeled if r['gap'] == 300}"),
        ("prediction['validation_narrow'] = base.score_probabilities([r for r in source['validation'] if r['gap'] <= 125], estimates)",
         "prediction['validation_tail_3pct'] = base.score_probabilities([r for r in source['validation'] if r['gap'] == 300], estimates)"),
        ("executions[scope]['chosen_gaps'] = dict(Counter(\n"
         "                            str(choose_gap(estimates, POLICIES[name], o['date'], o['asset'],\n"
         "                                           1 if o['stages'][0]['quantity'] > 0 else -1)) for o in observed))",
         "executions[scope].update(extreme_statistics(observed, bundle, actual_tails))"),
        ("and deltas[n]['tune']['worst_drawdown_increase'] <= 1e-10]",
         "and deltas[n]['tune']['worst_drawdown_increase'] <= 1e-10\n"
         "                    and min(v[n]['execution']['tune']['extreme_days'] for v in results.values()) >= MIN_TRIGGER_SESSIONS]"),
        ("# 半导体 V5 扩大触价预测报价范围", "# 半导体 V5 隔夜极限挂单"),
        ("|验证 Calmar|压力验证收益|成交／计划|'", "|验证 Calmar|压力验证收益|成交／计划|极限单隔夜成交／发出|'"),
        ("'|---|---:|---:|---:|---:|---:|---:|']", "'|---|---:|---:|---:|---:|---:|---:|---:|']"),
        ("{filled[\"filled\"]}/{filled[\"orders\"]}|')",
         "{filled[\"filled\"]}/{filled[\"orders\"]}|{filled.get(\"extreme_pre_fills\", 0)}/{filled.get(\"extreme_orders\", 0)}|')"),
        ("narrow_old='原 1.25% 上限模型'", "narrow_old='上轮连续调价模型'"),
        ("cap, threshold = POLICIES[name]\n                label = f'{cap/100:g}% 上限，{threshold:.0%} 门槛'",
         "tail, fill = POLICIES[name]\n                label = f'3%触价≥{tail:.0%}，报价触价≥{fill:.0%}'"),
    )
    for old, new in changes:
        if code.count(old) != 1:
            raise ValueError('The sealed runner no longer matches its overnight-tail variant')
        code = code.replace(old, new)
    namespace = {**vars(wider), 'continuous': continuous, '__file__': __file__, 'STUDY': STUDY, 'REFERENCE': REFERENCE,
                 'TRIGGERS': TRIGGERS, 'EXECUTABLE_PROBABILITIES': EXECUTABLE_PROBABILITIES,
                 'PROBABILITY_EDGE': PROBABILITY_EDGE, 'MIN_TRIGGER_SESSIONS': MIN_TRIGGER_SESSIONS,
                 'POLICIES': POLICIES, 'tail_features': tail_features, 'label_rows': label_rows, 'next_examples': next_examples,
                 'build_replay': build_replay, 'extreme_statistics': extreme_statistics, 'predict_quote_example': example}
    exec(compile(code, '<V5 overnight tail study>', 'exec'), namespace)
    namespace['run']()


if __name__ == '__main__':
    run()
