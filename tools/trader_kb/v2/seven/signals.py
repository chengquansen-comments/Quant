"""TKB2.01C–08C @0.1.0, research only. All arrays end at the closed session."""
from math import isfinite, log
from statistics import pstdev

if __package__:
    from .. import rules as base
else:
    import rules as base


def check(ok):
    if not ok:
        raise ValueError("invalid observation or configuration")


def integer(x, low=1):
    check(type(x) is int and x >= low)


def positive(*xs):
    check(all(isfinite(x) and x > 0 for x in xs))


def fraction(x):
    check(isfinite(x) and 0 <= x <= 1)


def series(x, n):
    integer(n)
    check(len(x) >= n)
    positive(*x[-n:])


def compression(x, fast, slow, short, long, cut):
    """01C: preserve trend permission, separate antecedent contraction."""
    for v in (fast, slow, short, long):
        integer(v, 2)
    check(short < long and fast < slow and 0 < cut < 1)
    series(x, max(long + 2, slow))
    r = [log(x[i] / x[i - 1]) for i in range(-long - 1, -1)]
    den = pstdev(r)
    return base.trend(x, fast, slow)[1], den > 0 and pstdev(r[-short:]) / den < cut


def breadth(pool, benchmark, n, minimum):
    """02C: only the eligible and prewarmed universe, ties share budget."""
    integer(n)
    fraction(minimum)
    series(benchmark, n + 1)
    for x in pool.values():
        series(x, n + 1)
    if not pool:
        return {}
    b = sum(x[-1] > x[-1 - n] for x in pool.values()) / len(pool)
    return base.rotation(pool, benchmark, n)[1] if b >= minimum else {}


def retest(close, low, volume, edge, ttl, allowed):
    """03C: arrays start on a qualified breakout day, edge frozen before it."""
    integer(ttl)
    positive(edge)
    n = len(close)
    check(n == len(low) == len(volume))
    for a in (close, low, volume):
        series(a, n)
    check(all(l <= c for l, c in zip(low, close)))
    if n < 2 or n > ttl + 1 or not allowed or close[0] <= edge:
        return False
    return (
        all(v > edge for v in low[1:-1])
        and low[-1] <= edge <= close[-1]
        and volume[-1] < volume[0]
    )


def capacity(equity, risk, distance, cap, used, pending, free, loss_reserved):
    """04C: additional notional only. All amounts unlevered and disjoint."""
    positive(equity, distance)
    fraction(distance)
    fraction(risk)
    fraction(cap)
    check(all(isfinite(v) and v >= 0 for v in (used, pending, free, loss_reserved)))
    return max(
        0,
        min(
            (equity * risk - loss_reserved) / distance,
            equity * cap - used - pending,
            free,
        ),
    )


def buffered(entry, support, atr, k, budget, cap):
    """05C: fixed ATR cushion at signal time. Return line and weight ceiling."""
    positive(entry, support, atr, k)
    fraction(cap)
    fraction(budget)
    stop = support - k * atr
    check(0 < stop < support < entry)
    return stop, min(cap, budget / (1 - stop / entry))


def volume_exit(close, line, hard, volume, n, multiple):
    """06C: line contains today's and yesterday's completed EMA values."""
    integer(n)
    positive(hard, multiple)
    series(close, 2)
    series(line, 2)
    series(volume, n + 1)
    if close[-1] <= hard:
        return True
    return close[-1] < line[-1] and (
        close[-2] < line[-2] or volume[-1] >= multiple * sum(volume[-n - 1 : -1]) / n
    )


def retry(after_exit, boundary, h, failed, strong, spent, reserved, limit, one_risk):
    """07C: total attempt budget in frozen original equity units."""
    integer(h)
    positive(boundary, limit, one_risk)
    check(all(isfinite(x) and x >= 0 for x in (spent, reserved)))
    return (
        base.reentry(after_exit, boundary, h, failed, strong)[1]
        and spent + reserved + one_risk <= limit
    )


def joint_step(pool, n, share, frequency, level, streak, steps, h):
    """08C: a fixed eligible cohort over this window, no pre-admission returns."""
    integer(n)
    fraction(share)
    fraction(frequency)
    check(share > 0 and frequency > 0)
    for x in pool.values():
        series(x, n + 1)
    if len(pool) < 2:
        return level, 0, None
    hits = sum(
        sum(x[i] < x[i - 1] for x in pool.values()) / len(pool) >= share
        for i in range(-n, 0)
    )
    pressure = hits / n >= frequency
    return (*base.advance(level, streak, -1 if pressure else 1, steps, h), pressure)
