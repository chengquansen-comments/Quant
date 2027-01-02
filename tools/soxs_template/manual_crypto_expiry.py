"""Live manual crypto orders only. Dates are determined by exchange creation timestamps."""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

BJ = ZoneInfo("Asia/Shanghai")


def local_time(ms):
    if not isinstance(ms, int) or ms <= 0:
        raise ValueError("缺少有效交易所时间戳")
    return datetime.fromtimestamp(ms / 1000, BJ)


def crypto_expiry(created_ms):
    day = local_time(created_ms).date() + timedelta(days=1)
    return datetime.combine(day, time(8), BJ)


def due_yesterday(created_ms, now_ms):
    now = local_time(now_ms)
    due = crypto_expiry(created_ms)
    return now.date() == due.date() and now >= due
