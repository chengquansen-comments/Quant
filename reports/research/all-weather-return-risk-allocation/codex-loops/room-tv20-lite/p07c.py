"""PR10-07-TV@1.0.0：日频风险覆盖。只接收已完成的历史，不读取交易账户。"""
import numpy as np
import pandas as pd

LIMITS = (0.08, 0.10, 0.12)
EQUITY = [0, 5]  # SPY、QQQ


def advance(level, pending, sigma):
    """达到门槛只降一档。连续两次不高于本档门槛减一个百分点才回一档。"""
    if not np.isfinite(sigma):
        return level, pending
    if level < 3 and sigma >= LIMITS[level]:
        return level + 1, False
    if level and sigma <= LIMITS[level - 1] - 0.01:
        return (level - 1, False) if pending else (level, True)
    return level, False


def stock_rc(w, cov):
    contribution = w * (cov @ w)
    return (contribution[0] + contribution[5]) / contribution[:6].sum()


def fit(test, n=40):
    if test(1.0):
        return 1.0
    if not test(0.0):
        return 0.0
    lo, hi = 0.0, 1.0
    for _ in range(n):
        mid = (lo + hi) / 2
        if test(mid):
            lo = mid
        else:
            hi = mid
    return lo


def stock_cap(w, cov, limit):
    """只把超限股票转入短债；保留原版 35 步二分。"""

    def adjust(k):
        x = w.copy()
        x[EQUITY] *= k
        x[6] = 1 - x[:6].sum()
        return x

    k = fit(lambda v: stock_rc(adjust(v), cov) <= limit + 1e-10, 35)
    return w if k == 1 else adjust(k)


def signals(shadow_returns, month_targets, guarded, covariance):
    """t 表示收盘时点。外部传入原商品保护前六腿目标与当月股票风险上限。"""
    sigma = pd.Series(shadow_returns).rolling(20).std(ddof=1).to_numpy() * np.sqrt(252)
    level, pending = 0, False
    for i, t in enumerate(range(min(month_targets), len(guarded) - 1)):
        previous = level
        vol = sigma[i - 1] if i else np.nan
        level, pending = advance(level, pending, vol)
        monthly = t in month_targets
        if monthly:
            raw, limit = month_targets[t]
        scale = 1.0 - 0.25 * level
        goal = None
        if monthly or level != previous:
            cov = covariance(t)
            x = raw.copy()
            if guarded[t]:
                x[4] *= 0.5
            unscaled = stock_cap(np.r_[x, 1.0 - x.sum()], cov, limit)
            x = unscaled[:6] * scale
            w = stock_cap(np.r_[x, 1.0 - x.sum()], cov, limit)
            goal = (w, raw[4] * scale, limit, cov)
        yield t, previous, level, scale, pending, vol, goal
