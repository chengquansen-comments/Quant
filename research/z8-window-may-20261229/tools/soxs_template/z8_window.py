"""Z8 historical scoring windows. Inputs are scheduled closes, never future asset membership."""
from bisect import bisect_left
from datetime import date

VERSION = "z8-window@1.0.0"
FIRST_MONTH = "2021-05-01"


def first_close(calendar, *, v7_standalone=False, ten_year_start=None):
    """Use the strategy's full session calendar, including warm-up, not a candidate's first trade."""
    days = list(calendar)
    if not days or any(a >= b for a, b in zip(days, days[1:])):
        raise ValueError("需要严格递增的有效收盘日历")
    if v7_standalone != (ten_year_start is not None):
        raise ValueError("仅半导体独立研究沿用原十年主窗起点")
    cutoff = ten_year_start if v7_standalone else FIRST_MONTH
    if date.fromisoformat(cutoff).isoformat() != cutoff:
        raise ValueError("起点须为标准日历日期")
    i = bisect_left(days, cutoff)
    if i == len(days):
        raise ValueError("主窗内没有有效收盘")
    return days[i]


def rebase(dates, equity, start, end):
    """Reset evaluation equity and its high-water mark; never reset the simulated account."""
    from math import isfinite
    days = list(dates)
    if len(days) != len(equity) or any(a >= b for a, b in zip(days, days[1:])):
        raise ValueError("日期与净值未逐一对齐")
    a, b = bisect_left(days, start), bisect_left(days, end)
    if a >= b or b >= len(days) or days[a] != start or days[b] != end:
        raise ValueError("主窗覆盖不足，须单列可比短窗")
    nav = [float(x) for x in equity[a:b+1]]
    if not all(isfinite(x) and x > 0 for x in nav):
        raise ValueError("净值缺失或账户已失效")
    return [x / nav[0] for x in nav]
