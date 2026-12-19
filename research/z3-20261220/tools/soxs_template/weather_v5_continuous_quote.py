"""Interpolate the V5 touch curve and quote to the exchange tick."""

from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import inspect
from statistics import median

from . import weather_v5_touch_forecast_wider as wider


STUDY = 'weather_v5_continuous_quote'
TICK = Decimal('.01')


def first_quote(estimates, policy, day, asset, side, anchor):
    quote = wider.base.v5.limit.continuous.stage.bounded_price
    probabilities = estimates.get((day, asset, side))
    if probabilities is None:
        return quote(anchor, anchor*(1-side*.01), side)
    cap, threshold = policy
    if probabilities[wider.GAPS[0]][0] < threshold:
        return quote(anchor, anchor*(1-side*.005), side)

    reference = Decimal(str(anchor))
    distance = Decimal(cap)/10_000
    points = [(abs(Decimal(str(quote(anchor, anchor*(1-side*g/10_000), side)))-reference)/reference,
               probabilities[g][0]) for g in wider.GAPS]
    for (near, p_near), (far, p_far) in zip(points, points[1:]):
        if p_far < threshold:
            share = Decimal(str((p_near-threshold)/(p_near-p_far)))
            distance = min(distance, near+share*(far-near))
            break
    limit = reference*(1-side*distance)
    return float(limit.quantize(TICK, rounding=ROUND_CEILING if side > 0 else ROUND_FLOOR))


def build_replay(estimates, policy, calendar):
    v5 = wider.base.v5

    def select_first_quote(asset, signal, day, quantity, first_minute, anchor):
        if signal >= day or calendar[signal][1] != first_minute:
            raise ValueError(f'First quote used the wrong feature cutoff {asset} {signal} {day}')
        return first_quote(estimates, policy, day, asset, 1 if quantity > 0 else -1, anchor)

    code = inspect.getsource(v5.limit.Exchange)
    original = ("offset = self.offset if role=='short' else .005\n"
                '        passive = continuous.stage.bounded_price(center,center*(1-side*offset),side)')
    if code.count(original) != 1:
        raise ValueError('Could not identify the V5 first quote rule')
    changed = "passive = select_first_quote(asset, signal, day, quantity, self.minutes[asset][day]['pre'][0]['time'], center)"
    namespace = {**vars(v5.limit), 'select_first_quote': select_first_quote}
    exec(compile(code.replace(original, changed), '<V5 continuous quote>', 'exec'), namespace)
    return wider.base.local_variant(v5.replay, 'exchange = limit.Exchange(', 'exchange = ContinuousQuoteExchange(',
                                   {'ContinuousQuoteExchange': namespace['Exchange']})


def gap_statistics(orders, bundle):
    _, fixed, _ = bundle['v5_limits']
    gaps = []
    for order in orders:
        quote = order['stages'][0]
        anchor = fixed.limit_price(order['asset'], quote['quantity'], order['signal_date'], order['date'])
        gaps.append(abs(quote['limit']/anchor-1)*10_000)
    return dict(median_bps=median(gaps) if gaps else None, max_bps=max(gaps) if gaps else None,
                above_125_bps=sum(g > 125+1e-8 for g in gaps), above_200_bps=sum(g > 200+1e-8 for g in gaps))


def predict_quote_example(rows, estimates):
    evidence = wider.predict_quote_example(rows, estimates)
    evidence['selections'] = {name: {label: first_quote(estimates, policy, rows[0]['day'], 'SOXS', side, evidence['anchor'])
                                   for label, side in (('buy', 1), ('sell', -1))} for name, policy in wider.POLICIES.items()}
    return evidence


def run():
    code = inspect.getsource(wider.run)
    changes = (
        ('str(Path(__file__).resolve()): sha(__file__)}',
         'str(Path(__file__).resolve()): sha(__file__), str(Path(wider.__file__).resolve()): sha(wider.__file__)}'),
        ('\'policies\': POLICIES}', "'policies': POLICIES, 'quote_method': 'piecewise_linear_probability_to_tick'}"),
        ('拟合时加入更远价位，回放在每个配置的上限内取达到概率门槛的最远第一档。',
         '拟合时加入更远价位，线性插值求达到概率门槛的最远价，在上限内向前收盘方向取整到价位。'),
        ("executions[scope]['chosen_gaps'] = dict(Counter(\n"
         "                            str(choose_gap(estimates, POLICIES[name], o['date'], o['asset'],\n"
         "                                           1 if o['stages'][0]['quantity'] > 0 else -1)) for o in observed))",
         "executions[scope]['quote_gaps'] = gap_statistics(observed, bundle)"),
        ('# 半导体 V5 扩大触价预测报价范围', '# 半导体 V5 触价曲线连续报价'),
    )
    for old, new in changes:
        if code.count(old) != 1:
            raise ValueError('The sealed wide-grid runner no longer matches its continuous variant')
        code = code.replace(old, new)
    namespace = {**vars(wider), 'wider': wider, '__file__': __file__, 'STUDY': STUDY, 'build_replay': build_replay,
                 'predict_quote_example': predict_quote_example, 'gap_statistics': gap_statistics}
    exec(compile(code, '<V5 continuous quote study>', 'exec'), namespace)
    namespace['run']()


if __name__ == '__main__':
    run()
