"""Re-run the sealed V5 touch forecast with complete fifteen-minute mark bars."""

import inspect
from itertools import product
from types import FunctionType

from . import weather_v5_touch_forecast as forecast
from . import dual_tactical_indicators as indicators


STUDY = 'weather_v5_touch_forecast_15m'
REFERENCE = 'weather_v5_touch_forecast_20261126T001721_966925Z'
BAR = 3 * indicators.FIVE


def with_fifteen_minutes(function):
    return FunctionType(function.__code__, {**function.__globals__, 'FIVE': BAR}, function.__name__)


historical_marks = with_fifteen_minutes(indicators.historical_marks)
technicals = with_fifteen_minutes(indicators.technicals)


def features(closes):
    rows = technicals(closes)
    return {stamp: (now['hist'], now['rsi']-50, now['z'], now['hist']-rows[stamp-BAR]['hist'],
                    now['rsi']-rows[stamp-BAR]['rsi'], now['z']-rows[stamp-BAR]['z'])
            for stamp, now in rows.items() if stamp-BAR in rows}


def next_examples(bundle, calendar, marks):
    as_of = bundle['end']
    next_day = '2026-11-27'
    cutoff = calendar[as_of][1]
    _, fixed, _ = bundle['v5_limits']
    rows = []
    for asset, side, gap in product(forecast.ASSETS, (1, -1), forecast.GAPS):
        anchor = fixed.limit_price(asset, side, as_of, next_day)
        price = forecast.v5.limit.continuous.stage.bounded_price(anchor, anchor*(1-side*gap/10_000), side)
        x = (gap, side, *(int(asset == name) for name in forecast.ASSETS), *(side*f for f in marks[asset][cutoff]))
        rows.append(dict(day=next_day, asset=asset, side=side, gap=gap, cutoff=cutoff, anchor=anchor, price=price, x=x))
    return rows


def quote_example(rows, estimates, case):
    table = {}
    threshold = forecast.THRESHOLDS[case]
    for row in rows:
        day, asset, side, gap = (row[k] for k in ('day', 'asset', 'side', 'gap'))
        name = 'buy' if side == 1 else 'sell'
        item = table.setdefault(asset, {}).setdefault(name, dict(anchor=row['anchor'], prices={}))
        prob, frequency = estimates[day, asset, side][gap]
        item['prices'][str(gap)] = dict(price=row['price'], model_probability=prob, historical_frequency=frequency)
        if gap == forecast.choose_gap(estimates, threshold, day, asset, side):
            item['selected_gap_bps'], item['selected_price'], item['selected_probability'] = gap, row['price'], prob
    return dict(for_session=rows[0]['day'], cutoff_ms=rows[0]['cutoff'], threshold=threshold, quotes=table)


def run():
    # Apply the single timeframe change to the previous replay without altering that sealed study.
    code = inspect.getsource(forecast.run)
    changes = (
        ('indicators.historical_marks(a, calendar)', 'historical_marks(a, calendar)'),
        ("technical_snapshots({**closes, **{r[0]+five: float(r[4]) for r in bars}})",
         "features({**closes, **{r[0]+five: float(r[4]) for r in bars if (r[0]+five) % BAR == 0}})"),
        ('parameters=dict(bar_minutes=5,', "parameters=dict(bar_minutes=15, warmup_bars=60, quote_example_session='2026-11-27',"),
        ('已完成的五分钟标记价和十五分钟指标变化预测。', '已完成的十五分钟标记价和最近一根十五分钟线的指标变化预测。'),
        ("test_estimates = probabilities(source['fit']+source['tune'], source['validation']+source['latest_three'])",
         "examples = next_examples(bundle, calendar, marks)\n"
         "        test_estimates = probabilities(source['fit']+source['tune'], source['validation']+source['latest_three']+examples)"),
        ('selected_on_september=selected, worst_cost_calmar_delta=scores, scenarios=results))',
         'selected_on_september=selected, worst_cost_calmar_delta=scores, scenarios=results,\n'
         '             next_quote_example=quote_example(examples, estimates, selected)))'),
        ('# 半导体 V5 三指标触价概率挂单', '# 半导体 V5 十五分钟触价预测挂单'),
    )
    for old, new in changes:
        if code.count(old) != 1:
            raise ValueError('The sealed 5-minute study no longer matches its 15-minute variant')
        code = code.replace(old, new)
    namespace = {**vars(forecast), '__file__': __file__, 'STUDY': STUDY, 'REFERENCE': REFERENCE,
                 'historical_marks': historical_marks, 'features': features, 'BAR': BAR,
                 'next_examples': next_examples, 'quote_example': quote_example}
    exec(compile(code, '<V5 15-minute touch study>', 'exec'), namespace)
    namespace['run']()


if __name__ == '__main__':
    run()
