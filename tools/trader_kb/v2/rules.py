"""TKB2.01A–08B @0.1.0. Daily long-only hypotheses, no execution or I/O."""
from math import log, exp, isfinite
from statistics import pstdev


def require(ok):
    if not ok:
        raise ValueError("incomplete or invalid input")


def prices(x, n):
    require(
        isinstance(n, int)
        and n > 0
        and len(x) >= n
        and all(isfinite(v) and v > 0 for v in x)
    )


def ema(x, n):
    prices(x, n)
    y = sum(x[:n]) / n
    for v in x[n:]:
        y += (v - y) * 2 / (n + 1)
    return y


def trend(x, f, s):
    require(isinstance(f, int) and 0 < f < s)
    prices(x, s)
    a = x[-1] > ema(x, s)
    return a, a and ema(x, f) > ema(x, s)


def rotation(universe, benchmark, n):
    def change(x):
        prices(x, n + 1)
        return log(x[-1] / x[-1 - n])

    require(isinstance(n, int) and n > 0)
    b = change(benchmark)
    scores = {key: change(x) for key, x in universe.items()}
    top = max(scores.values(), default=0)
    winners = [k for k, v in scores.items() if v == top]

    def allocation(floor):
        return {k: 1 / len(winners) for k in winners} if top > floor else {}

    return allocation(0), allocation(max(0, b))


def entry(x, n, allowed):
    require(n >= 2)
    prices(x, n + 1)
    hist = x[-n - 1 : -1]
    lo, hi = min(hist), max(hist)
    if not allowed or hi == lo:
        return "wait", "wait"
    if x[-1] > hi:
        return "break", "break"
    return "wait", "probe" if x[-2] < x[-1] <= lo + (hi - lo) / 2 else "wait"


def advance(level, streak, event, steps, h):
    require(
        all(isinstance(i, int) for i in (level, streak, steps, h))
        and steps >= 2
        and h >= 1
        and 0 <= level <= steps
        and 0 <= streak < h
        and event in (-1, 0, 1)
    )
    if event < 0:
        return max(0, level - 1), 0
    if not event:
        return level, 0
    if streak + 1 >= h:
        return min(steps, level + 1), 0
    return level, streak + 1


def size(r, d, u, level, steps):
    require(
        0 < r <= 1 and 0 < d < 1 and 0 <= u <= 1 and steps >= 2 and 0 <= level <= steps
    )
    return min(u, r / d), min(u, r * max(1, level) / steps / d)


def stops(history, support, n, k):
    prices(history, n + 1)
    require(n >= 2 and 0 < support < history[-1] and isfinite(k) and k > 0)
    v = pstdev(log(b / a) for a, b in zip(history[-n - 1 : -1], history[-n:]))
    return support, support * exp(-k * v)


def exit_signal(x, f, entry_price, stop, m, trimmed):
    require(entry_price > stop > 0 and isfinite(m) and m > 0 and f >= 2)
    prices(x, f)
    if x[-1] < ema(x, f):
        return "exit", "exit"
    trim = (
        not trimmed
        and x[-1] >= entry_price + m * (entry_price - stop)
        and x[-1] < x[-2]
    )
    return "hold", "trim" if trim else "hold"


def reentry(after_exit, boundary, h, failed, strong):
    prices(after_exit, 1)
    require(boundary > 0 and isinstance(h, int) and h >= 1)
    days = h * (2 if failed else 1)
    # Require a fresh crossing after the latest exit; one signal per crossing.
    a = len(after_exit) > days and after_exit[-days - 1] <= boundary < min(
        after_exit[-days:]
    )
    return a, a and strong


def stress(x, volume, slow, window, n, q, drop, count):
    prices(x, max(slow + window, n + 1))
    prices(volume, n + 1)
    require(
        len(volume) == len(x)
        and 0 < q < 1
        and 0 < drop < 1
        and 1 <= count <= n
        and window >= 2
    )
    require(isinstance(window, int) and isinstance(count, int) and n >= 1)
    avg = ema(x[:-window], slow)
    deviations = [log(x[-window - 1] / avg)]
    for value in x[-window:]:
        avg += (value - avg) * 2 / (slow + 1)
        deviations.append(log(value / avg))
    rank = sum(z < deviations[-1] for z in deviations[:-1]) / window
    sells = sum(
        x[i] / x[i - 1] < 1 - drop and volume[i] > volume[i - 1] for i in range(-n, 0)
    )
    return rank >= q, sells >= count
