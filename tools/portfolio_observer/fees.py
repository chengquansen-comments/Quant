"""Read-only fee evidence. Preserve original currency and strictly earlier marks."""
from decimal import Decimal as D
from hashlib import sha256
import json
from urllib.parse import urlencode
from urllib.request import urlopen
import time


def check(value, detail):
    if not value:
        raise ValueError(detail)


def canonical(x):
    return json.dumps(
        x, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode()


def minute(t):
    return (t // 60000 - 1) * 60000


def read_minute(start):
    params = urlencode(
        dict(symbol="BNBUSDT", interval="1m", startTime=start, endTime=start + 59999, limit=1)
    )
    for i in range(3):
        try:
            with urlopen("https://api.binance.com/api/v3/klines?" + params, timeout=10) as r:
                rows = json.load(r)
            break
        except (OSError, TimeoutError):
            if i == 2:
                raise ValueError("public fee mark unavailable") from None
            time.sleep(i + 1)
    check(isinstance(rows, list) and len(rows) == 1, "fee mark absent")
    return rows[0]


def normalize(fills, fetch=read_minute):
    seen = set()
    converted = []
    marks = {}
    evidence = []
    for f in fills:
        key = f["symbol"], str(f["id"])
        check(key not in seen, "duplicate fill")
        seen.add(key)
        fee = D(f["commission"])
        asset = f["commissionAsset"]
        check(fee.is_finite() and asset in ("BNB", "USDT"), "unverified fee")
        price = D(1)
        start = None
        if fee and asset == "BNB":
            start = minute(f["time"])
            if start not in marks:
                marks[start] = fetch(start)
            row = marks[start]
            check(
                len(row) >= 7 and row[0] == start and row[6] == start + 59999 < f["time"], "fee mark time"
            )
            price = D(row[4])
            check(
                price.is_finite() and D(row[2]) >= price >= D(row[3]) > 0 and D(row[5]) > 0,
                "fee mark invalid",
            )
        usdt = format(fee * price, "f")
        evidence.append(
            dict(
                symbol=f["symbol"],
                id=str(f["id"]),
                currency=asset,
                original=f["commission"],
                minute=start,
                rate=str(price),
                estimate_usdt=usdt,
            )
        )
        converted.append(dict(f, commissionAsset="USDT", commission=usdt))
    return converted, dict(
        method="prior-closed-spot-minute@1",
        original_sha256=sha256(canonical(fills)).hexdigest(),
        marks={str(k): v for k, v in marks.items()},
        items=evidence,
    )


def recheck(fills, evidence):
    normalized, expected = normalize(fills, lambda t: evidence["marks"][str(t)])
    check(canonical(expected) == canonical(evidence), "fee audit mismatch")
    return normalized
