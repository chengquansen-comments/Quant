#!/usr/bin/env python3
"""Fail-closed, in-memory Alpaca SIP -> SOXS v11.2 frozen replay adapter.

The existing us_daily_pipeline/alpaca_collect.py runs twice, with separated
symbol sets and output directories. This adapter has no credentials, network
calls, trade decisions, or fallback data providers.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

SYMBOLS = ("SOXS", "SOXX", "QQQ")
FIRST = dt.date(2026, 8, 7)
OVERLAP = dt.date(2026, 8, 6)
FROZEN = {"SOXS": 44.76, "SOXX": 532.52, "QQQ": 714.65}
AUG7 = {"SOXS": (41.54, 42.08), "SOXX": (545.20, 543.27), "QQQ": (720.15, 723.03)}
RAW_FIELDS = ("date", "open", "high", "low", "close", "volume")
REPLAY_FIELDS = ("date", "SOXS_open", "SOXS_close", "SOXX_open", "SOXX_close",
                 "QQQ_open", "QQQ_close", "source", "quality")


def sessions(start, end):
    import exchange_calendars as xc
    cal = xc.get_calendar("XNYS")
    return [t.date() for t in cal.sessions_in_range(start.isoformat(), end.isoformat())]


def load_symbol(root, symbol, audit_item):
    path = root / (symbol + ".csv")
    if not path.is_file():
        raise ValueError("MISSING_SYMBOL_CSV:" + symbol)
    with path.open(newline="", encoding="utf-8") as fd:
        reader = csv.DictReader(fd)
        if tuple(reader.fieldnames or ()) != RAW_FIELDS:
            raise ValueError("BAD_RAW_SCHEMA:" + symbol)
        rows = list(reader)
    if not rows or len(rows) != int(audit_item["bars"]):
        raise ValueError("BAR_COUNT_MISMATCH:" + symbol)
    bars = {}
    previous = None
    for row in rows:
        day = dt.date.fromisoformat(row["date"])
        if previous is not None and day <= previous:
            raise ValueError("DUPLICATE_OR_UNSORTED:" + symbol + ":" + str(day))
        previous = day
        values = {k: float(row[k]) for k in RAW_FIELDS[1:]}
        o, h, l, c, v = (values[k] for k in RAW_FIELDS[1:])
        if not all(math.isfinite(n) for n in (o, h, l, c, v)) or not (
            0 < l <= min(o, c) <= max(o, c) <= h and v >= 0
        ):
            raise ValueError("INVALID_OHLCV:" + symbol + ":" + str(day))
        bars[day] = values
    if rows[-1]["date"] != audit_item["date"] or abs(
        bars[previous]["close"] - float(audit_item["close"])
    ) > 1e-7:
        raise ValueError("AUDIT_BAR_MISMATCH:" + symbol)
    if OVERLAP not in bars or FIRST not in bars:
        raise ValueError("MISSING_ANCHOR:" + symbol)
    if abs(bars[OVERLAP]["close"] - FROZEN[symbol]) >= 0.04:
        raise ValueError("FROZEN_PRICE_BREAK_OR_SPLIT:" + symbol)
    if (
        abs(bars[FIRST]["open"] - AUG7[symbol][0]) >= 0.04
        or abs(bars[FIRST]["close"] - AUG7[symbol][1]) >= 0.04
    ):
        raise ValueError("FIRST_NEW_ANCHOR_MISMATCH:" + symbol)
    return bars, hashlib.sha256(path.read_bytes()).hexdigest()


def load_verified_alpaca(input_dir):
    """Read and validate the collector's EXISTING three CSVs; keep prices in memory.

    Returns (rows, audit). No new price CSV, no second provider, no network.
    The v11.2 runner can pass rows straight into pandas.DataFrame.
    """
    input_dir = Path(input_dir)
    audit = json.loads((input_dir / "alpaca_audit.json").read_text(encoding="utf-8"))
    if (
        audit.get("status") != "PASS"
        or audit.get("provider") != "alpaca"
        or audit.get("feed") != "sip"
        or audit.get("adjustment") != "split"
        or audit.get("failures")
    ):
        raise ValueError("ALPACA_SIP_SPLIT_PASS_REQUIRED")
    items = {x["symbol"]: x for x in audit["symbols"]}
    if len(items) != len(audit["symbols"]) or set(items) != set(SYMBOLS):
        raise ValueError("EXACT_THREE_SYMBOLS_REQUIRED")
    bars, digests = {}, {}
    for symbol in SYMBOLS:
        bars[symbol], digests[symbol] = load_symbol(input_dir, symbol, items[symbol])
    ends = {max(bars[symbol]) for symbol in SYMBOLS}
    if len(ends) != 1:
        raise ValueError("UNALIGNED_LATEST_SESSION")
    last = ends.pop()
    if last > dt.date.fromisoformat(audit["latest_complete_ny"]):
        raise ValueError("UNFINISHED_SESSION")
    expected = sessions(FIRST, last)
    if not expected or expected[0] != FIRST:
        raise ValueError("BAD_CALENDAR_RANGE")
    for symbol in SYMBOLS:
        seen = {x for x in bars[symbol] if FIRST <= x <= last}
        if seen != set(expected):
            raise ValueError("MISSING_OR_EXTRA_SESSIONS:" + symbol)
    source = "Alpaca SIP historical 1Day adjustment=split | us_daily_pipeline/alpaca_collect.py"
    rows = []
    for day in expected:
        row = {"date": day.isoformat(), "source": source, "quality": "source_verified"}
        for symbol in SYMBOLS:
            row[symbol + "_open"] = bars[symbol][day]["open"]
            row[symbol + "_close"] = bars[symbol][day]["close"]
        rows.append(row)
    snapshot_sha = hashlib.sha256(
        json.dumps(rows, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    result = {
        "status": "PASS", "purpose": "SOXS_v11.2_direct_frozen_paper_replay",
        "source": "Alpaca SIP", "feed": "sip", "adjustment": "split",
        "first": FIRST.isoformat(), "last": last.isoformat(),
        "sessions": len(expected), "symbols": list(SYMBOLS),
        "raw_sha256": digests,
        "in_memory_snapshot_sha256": snapshot_sha,
        "frozen_overlap_verified": True, "first_new_anchor_verified": True,
        "exchange_calendar": "XNYS", "missing_sessions": 0,
        "historical_freeze": "2026-08-06",
        "validation_class": "POST_TRAINING_RETROSPECTIVE_UNTIL_2026_10_12__LATER_PROSPECTIVE",
        "generated_price_csv": False,
        "orders_enabled": False,
    }
    return rows, result


def load_verified_alpaca_frame(input_dir):
    """Direct in-memory DataFrame for v11.2 frozen engine; no intermediate CSV."""
    import pandas as pd
    rows, _ = load_verified_alpaca(input_dir)
    return pd.DataFrame(rows, columns=REPLAY_FIELDS)


def audit_direct(input_dir):
    """Write metadata only. Reuse original Alpaca raw CSVs for any later replay."""
    rows, audit = load_verified_alpaca(input_dir)
    dest = Path(input_dir) / "soxs_forward_audit.json"
    dest.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return audit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", default=str(Path(__file__).resolve().parent / "output" / "soxs"))
    opts = parser.parse_args()
    print(json.dumps(audit_direct(opts.input_dir), ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
