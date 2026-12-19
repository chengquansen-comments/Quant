"""Walk-forward K-line forecasts of the next regular session's reachable prices."""
import math

import numpy as np


PROBABILITIES = (65, 75, 80, 85, 90, 95)
HISTORY = 504
NEIGHBORS = 96
MIN_HISTORY = 96
FEATURE_WINDOW = 20
OHLC = ('open', 'high', 'low', 'close')
FEATURES = ('opening_gap_atr', 'range_atr', 'body_atr', 'close_location',
            'five_day_return_atr', 'twenty_day_return_atr', 'log_atr')


def feature_rows(bars, groups):
    logs = np.log(bars)
    opening, high, low, close = logs.T
    previous_close = np.r_[opening[0], close[:-1]]
    switches = np.r_[True, groups[1:] != groups[:-1]]
    previous_close[switches] = opening[switches]
    ranges = np.maximum(high, previous_close) - np.minimum(low, previous_close)
    atr = np.full(len(bars), np.nan)
    features = np.full((len(bars), len(FEATURES)), np.nan)
    for i in range(FEATURE_WINDOW, len(bars)):
        if groups[i] != groups[i - FEATURE_WINDOW]:
            continue
        atr[i] = max(float(np.mean(ranges[i - FEATURE_WINDOW + 1:i + 1])), .0001)
        location = (close[i] - low[i]) / (high[i] - low[i]) if high[i] > low[i] else .5
        features[i] = ((opening[i] - previous_close[i]) / atr[i],
                       (high[i] - low[i]) / atr[i],
                       (close[i] - opening[i]) / atr[i], location,
                       (close[i] - close[i - 5]) / (atr[i] * math.sqrt(5)),
                       (close[i] - close[i - FEATURE_WINDOW]) / (atr[i] * math.sqrt(FEATURE_WINDOW)),
                       math.log(atr[i]))
    return logs, atr, features


def prediction(outcomes, scale=1.):
    return {side: {str(p): float(v) for p, v in zip(PROBABILITIES, values, strict=True)}
            for side, values in (
                ('buy', np.quantile(outcomes[:, 0], np.asarray(PROBABILITIES) / 100) * scale),
                ('sell', np.quantile(outcomes[:, 1], 1 - np.asarray(PROBABILITIES) / 100) * scale))}


def predict_asset(bars, sample, native_start):
    days = [d for d in sorted(bars) if d <= sample[-1]]
    wanted = set(sample)
    if wanted - set(days):
        raise ValueError('V3_KLINE_SESSION_COVERAGE')
    raw = np.asarray([[bars[d][field] for field in OHLC] for d in days], dtype=float)
    opening, high, low, close = raw.T
    if (not np.all(np.isfinite(raw) & (raw > 0)) or
            not np.all((low <= np.minimum(opening, close)) & (high >= np.maximum(opening, close)))):
        raise ValueError('V3_KLINE_INVALID_OHLC')
    groups = np.asarray([d >= native_start for d in days])
    logs, atr, features = feature_rows(raw, groups)
    outcomes = np.column_stack((logs[1:, 2] - logs[:-1, 3], logs[1:, 1] - logs[:-1, 3]))
    same_asset = groups[:-1] == groups[1:]
    observed = {d: (days[i + 1], outcomes[i]) for i, d in enumerate(days[:-1])
                if d in wanted and same_asset[i]}
    model, unconditional, conditioned = {}, {}, set()
    for i, day in enumerate(days):
        if day not in wanted:
            continue
        first = max(0, i - HISTORY)
        # At session i's close, exactly labels through i-1 have completed.
        pool = np.flatnonzero(same_asset[first:i]) + first
        if len(pool) < MIN_HISTORY:
            continue
        unconditional[day] = prediction(outcomes[pool])
        neighbors = pool[np.isfinite(atr[pool])]
        if not math.isfinite(atr[i]) or len(neighbors) < NEIGHBORS:
            model[day] = unconditional[day]
            continue
        features_before_close = features[neighbors]
        q25, q75 = np.quantile(features_before_close, [.25, .75], axis=0)
        displacement = (features_before_close - features[i]) / np.maximum(q75 - q25, .1)
        distance = np.sum(displacement ** 2, axis=1)
        chosen = neighbors[np.argsort(distance, kind='stable')[:NEIGHBORS]]
        model[day] = prediction(outcomes[chosen] / atr[chosen, None], atr[i])
        conditioned.add(day)
    return model, unconditional, conditioned, observed


def calibration(predictions, observations, days):
    statistics = {}
    for column, side in enumerate(('buy', 'sell')):
        stats = statistics[side] = {}
        realized = np.asarray([observations[d][1][column] for d in days])
        for probability in PROBABILITIES:
            quantile = (probability if side == 'buy' else 100 - probability) / 100
            label = str(probability)
            quoted = np.asarray([predictions[d][side][label] for d in days])
            residual = realized - quoted
            hits = residual < 0 if side == 'buy' else residual > 0
            stats[label] = dict(hit_rate=float(hits.mean()),
                                mean_log_offset_bp=float(quoted.mean() * 10000),
                                pinball_log_bp=float(np.maximum(quantile * residual,
                                      (quantile - 1) * residual).mean() * 10000)) if days else None
    return statistics


def forecast(bars_by_asset, sample, native_start):
    """Return close-relative log limits and diagnostics, including aligned unconditional quotes."""
    sample = list(sample)
    if not sample or sample != sorted(set(sample)):
        raise ValueError('V3_KLINE_INVALID_SAMPLE')
    model, unconditional = {}, {}
    windows = {'since2024': {}, 'native': {}}
    for asset, bars in bars_by_asset.items():
        model[asset], unconditional[asset], conditioned, realized = predict_asset(bars, sample, native_start)
        for tag, start in (('since2024', '2024-01-01'), ('native', native_start)):
            days = [d for d in model[asset] if d in realized and realized[d][0] >= start]
            windows[tag][asset] = dict(sessions=len(days), conditioned_sessions=sum(d in conditioned for d in days),
                kline=calibration(model[asset], realized, days),
                unconditional=calibration(unconditional[asset], realized, days))
    return model, dict(lookback=HISTORY, neighbors=NEIGHBORS, minimum_history=MIN_HISTORY,
                       feature_window=FEATURE_WINDOW, features=FEATURES, windows=windows,
                       unconditional_predictions=unconditional)


def check():
    import datetime as dt

    days = [(dt.date(2023, 6, 1) + dt.timedelta(days=i)).isoformat() for i in range(260)]
    prices = {}
    for i, day in enumerate(days):
        price = 100 + i / 10 + math.sin(i / 5)
        prices[day] = dict(open=price, close=price + .5, low=price - 1, high=price + 1)
    full, info = forecast({'fixture': prices}, days, days[200])
    first, first_info = forecast({'fixture': prices}, days[:245], days[200])
    assert full['fixture'] and set(first['fixture']) <= set(full['fixture'])
    assert first['fixture'] == {d: full['fixture'][d] for d in first['fixture']}
    for d, row in first_info['unconditional_predictions']['fixture'].items():
        assert row == info['unconditional_predictions']['fixture'][d]
    for side in ('buy', 'sell'):
        for quote in full['fixture'].values():
            values = list(quote[side].values())
            assert values == sorted(values, reverse=side == 'sell')
