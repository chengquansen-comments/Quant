"""Causal, five-minute D1 signals, evaluated independently for each contract."""
import math
from statistics import median, pstdev, mean

from . import dual_tactical_indicators as basis, dual_tactical_shorts as direct


FIVE = basis.FIVE
PARAMETERS = dict(bar_minutes=5, entry_limit_minutes=180, ema=(20, 50), ema_touch=.001,
    sector_daily_sessions=20, sector_intraday_minutes=30, breadth_fraction=.60,
    range_minutes=30, rel_volume_multiple=1.5, rel_volume_sessions=20, rel_volume_min_sessions=10,
    bollinger_period=20, bollinger_std=2, width_band_history=120, width_quantile=.20,
    close_location=.25, channel_entries=(20, 55), channel_exit=10, pivot_radius=3,
    retracement_minimum_fall=.02, retracement_range=(.4, .8), fibonacci_levels=(.5, .618, .786),
    fibonacci_tolerance=.04, mean_path_bars=20, mean_efficiency_max=.30, mean_entry_z=2.)


def five_minute_bars(market):
    minutes = market['minutes']
    if len(minutes) % 5:
        raise ValueError('D1_INCOMPLETE_REGULAR_BAR')
    bars = []
    for i in range(0, len(minutes), 5):
        chunk = minutes[i:i+5]
        bars.append(dict(time=chunk[-1]['time']+direct.MIN, open=chunk[0]['open'],
                         close=chunk[-1]['close'], high=max(b['high'] for b in chunk),
                         low=min(b['low'] for b in chunk), volume=math.fsum(b['volume'] for b in chunk)))
    return bars


def indicators(closes):
    features = basis.technicals(closes)
    log_prices, widths = [], []
    fast = slow = math.log(next(iter(closes.values())))
    params = PARAMETERS
    for t, close in sorted(closes.items()):
        p = math.log(close)
        fast = basis.ema(p, fast, params['ema'][0])
        slow = basis.ema(p, slow, params['ema'][1])
        log_prices.append(p)
        band = log_prices[-params['bollinger_period']:]
        if len(band) == params['bollinger_period']:
            sigma = pstdev(band)
            if t in features:
                h = params['width_band_history']
                floor = sorted(widths[-h:])[int(h*params['width_quantile'])] if len(widths) >= h else None
                features[t].update(ema20=fast, ema50=slow, lower=mean(band)-params['bollinger_std']*sigma,
                                   squeeze=floor is not None and 0 < sigma <= floor, log_close=p)
            widths.append(sigma)
    return features


def retracement_anchor(ranging):
    high_i = max(range(len(ranging)), key=lambda i: ranging[i]['high'])
    tail = ranging[high_i+1:]
    if not tail:
        return None
    high, low = ranging[high_i]['high'], min(b['low'] for b in tail)
    if low / high - 1 <= -PARAMETERS['retracement_minimum_fall']:
        return math.log(low), math.log(high/low)
    return None


def decisions(asset, market, features, previous_bars, past_volumes, context):
    params = PARAMETERS
    start = market['minutes'][0]['time']
    end = market['minutes'][-1]['time']+direct.MIN
    limit = min(start + params['entry_limit_minutes']*direct.MIN, end-30*direct.MIN)
    bars = five_minute_bars(market)
    range_bars = params['range_minutes']//5
    opening_range = bars[:range_bars]
    range_high = max(b['high'] for b in opening_range)
    retracement = retracement_anchor(opening_range)
    high_gap = market['minutes'][0]['open']/market['previous_close']-1 >= direct.GAP
    criteria = 1 if asset == 'SOXS' else -1
    entries = {'gap': direct.entry_order(market, 'gap_open')}
    exits = {'channel': [], 'mean': []}
    history = list(previous_bars)
    highs = []
    range_broken, range_trap, volume_trap = False, None, None
    divergence_break = None
    total_close = 0.
    for i, bar in enumerate(bars):
        stamp = bar['time']
        index = (stamp-start)//direct.MIN
        total_close += bar['close']
        previous_10 = history[-params['channel_exit']:]
        if len(previous_10) == params['channel_exit'] and bar['close'] > max(b['high'] for b in previous_10):
            exits['channel'].append(index)
        if bar['close'] <= total_close/(i+1):
            exits['mean'].append(index)
        if stamp > limit:
            history.append(bar)
            continue

        current, prior = features[stamp], features[stamp-FIVE]
        technical = basis.triggered(current, [features[stamp-FIVE*n] for n in (3, 2, 1)])
        vols = past_volumes[i][-params['rel_volume_sessions']:]
        liquid = (len(vols) >= params['rel_volume_min_sessions'] and median(vols) > 0
                  and bar['volume'] >= params['rel_volume_multiple']*median(vols))

        def enter(label, allowed):
            if allowed:
                entries.setdefault(label, index)

        enter('fade', technical['fade_all'])
        if technical['trend_all']:
            enter('trend', True)
            enter('ema_reject', current['ema20'] < current['ema50'] and current['ema20'] < prior['ema20']
                  and prior['log_close'] < prior['ema20'] and current['log_close'] < current['ema20']
                  and math.log(bar['high']) >= current['ema20']+math.log1p(-params['ema_touch']))
            enter('daily_sector', context['daily'] is not None and criteria*context['daily'] > 0)
            momentum = context['intraday'].get(stamp)
            enter('intraday_sector', momentum is not None and all(criteria*x > 0 for x in momentum))
            participation = context['breadth'].get(stamp)
            enter('breadth', participation is not None and participation[criteria > 0] >= params['breadth_fraction'])

        if high_gap and i >= range_bars:
            enter('failed_range', range_trap is not None and bar['close'] < range_trap)
            enter('failed_range_volume', volume_trap is not None and bar['close'] < volume_trap)
            range_broken |= bar['high'] > range_high
            if range_broken and bar['close'] < range_high:
                if range_trap is None:
                    range_trap = bar['low']
                if liquid and volume_trap is None:
                    volume_trap = bar['low']

        span = bar['high']-bar['low']
        breakout = prior['squeeze'] and prior['log_close'] >= prior['lower'] > current['log_close']
        enter('squeeze', breakout)
        enter('squeeze_close', breakout and span > 0 and (bar['close']-bar['low'])/span <= params['close_location'])
        enter('squeeze_volume', breakout and liquid)
        for n in params['channel_entries']:
            enter(f'channel{n}', len(history) >= n and bar['close'] < min(b['low'] for b in history[-n:]))

        enter('divergence', divergence_break is not None and bar['close'] < divergence_break)
        width = params['pivot_radius']
        if i >= 2*width:
            pivot = i-width
            peak = bars[pivot]['high']
            if all(peak > bars[j]['high'] for j in range(i-2*width, i+1) if j != pivot):
                hist = features[bars[pivot]['time']]['hist']
                if highs and peak > highs[-1][1] and hist < highs[-1][2]:
                    divergence_break = min(b['low'] for b in bars[highs[-1][0]+1:pivot])
                else:
                    divergence_break = None
                highs.append((pivot, peak, hist))

        if retracement and i >= range_bars and bar['close'] < bar['open']:
            low, span_log = retracement
            ratio = (math.log(bar['high'])-low)/span_log
            lower, upper = params['retracement_range']
            enter('ordinary_pullback', lower <= ratio <= upper)
            enter('fibonacci', lower <= ratio <= upper and any(abs(ratio-level) <= params['fibonacci_tolerance']
                  for level in params['fibonacci_levels']))

        n = params['mean_path_bars']
        if high_gap and i >= n and prior['z'] >= params['mean_entry_z'] > current['z']:
            log_path = [math.log(b['close']) for b in bars[i-n:i+1]]
            variation = math.fsum(abs(y-x) for x,y in zip(log_path, log_path[1:]))
            enter('mean_fade', variation > 0 and abs(log_path[-1]-log_path[0])/variation <= params['mean_efficiency_max'])
        history.append(bar)
    return {**market, 'entries': entries, 'exits': exits}, bars
