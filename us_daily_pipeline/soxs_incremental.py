#!/usr/bin/env python3
"""Verified local SIP cache for SOXS/SOXX/QQQ; no new price files or feed fallback."""
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

import exchange_calendars as xc

SYMBOLS = ("SOXS", "SOXX", "QQQ")
FIELDS = ("date", "open", "high", "low", "close", "volume")


def trading_sessions(start, end):
    if end < start:
        return []
    cal = xc.get_calendar("XNYS")
    return [x.date() for x in cal.sessions_in_range(start.isoformat(), end.isoformat())]


def latest_session(start, cutoff):
    dates = trading_sessions(start, cutoff)
    if not dates:
        raise ValueError("NO_COMPLETED_XNYS_SESSION")
    return dates[-1]


def load_verified_cache(root, symbols, start, cutoff):
    """None only for a genuinely empty cache. Invalid caches raise and must be rebuilt."""
    root = Path(root)
    if tuple(symbols) != SYMBOLS:
        raise ValueError("SOXS_INCREMENTAL_EXACT_SYMBOLS_REQUIRED")
    required = [root / (s + ".csv") for s in SYMBOLS]
    required += [root / n for n in ("alpaca_audit.json", "soxs_forward_audit.json", "soxs_monitor_indicators.json")]
    if not any(p.exists() for p in required):
        return None
    if not all(p.is_file() for p in required):
        raise ValueError("PARTIAL_OR_UNVERIFIED_SIP_CACHE")
    audit = json.loads((root / "alpaca_audit.json").read_text(encoding="utf-8"))
    bridge = json.loads((root / "soxs_forward_audit.json").read_text(encoding="utf-8"))
    monitor = json.loads((root / "soxs_monitor_indicators.json").read_text(encoding="utf-8"))
    if any(x.get("status") != "PASS" for x in (audit, bridge, monitor)):
        raise ValueError("SIP_CACHE_AUDIT_NOT_PASS")
    if (audit.get("provider"), audit.get("feed"), audit.get("adjustment")) != ("alpaca", "sip", "split"):
        raise ValueError("SIP_CACHE_SOURCE_MISMATCH")
    if (bridge.get("source"), bridge.get("feed"), bridge.get("adjustment")) != ("Alpaca SIP", "sip", "split"):
        raise ValueError("SIP_CACHE_BRIDGE_SOURCE_MISMATCH")
    if not bridge.get("frozen_overlap_verified") or not bridge.get("first_new_anchor_verified"):
        raise ValueError("SIP_CACHE_FROZEN_ANCHOR_NOT_VERIFIED")
    if set(x.get("symbol") for x in audit.get("symbols", [])) != set(SYMBOLS) or len(audit["symbols"]) != 3:
        raise ValueError("SIP_CACHE_SYMBOL_SET_CHANGED")
    expected_last = latest_session(start, cutoff)
    last = dt.date.fromisoformat(bridge["last"])
    if last > expected_last or monitor.get("latest_daily_session") != last.isoformat():
        raise ValueError("SIP_CACHE_DATE_MISMATCH")
    expected = {d.isoformat() for d in trading_sessions(start, last)}
    rows = {}
    for symbol in SYMBOLS:
        path = root / (symbol + ".csv")
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if (sha != bridge.get("raw_sha256", {}).get(symbol)
                or sha != monitor.get("source_raw_sha256", {}).get(symbol)):
            raise ValueError("SIP_CACHE_HASH_MISMATCH:" + symbol)
        with path.open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if tuple(reader.fieldnames or ()) != FIELDS:
                raise ValueError("SIP_CACHE_BAD_SCHEMA:" + symbol)
            found = {}
            for r in reader:
                day = dt.date.fromisoformat(r["date"])
                vals = [float(r[k]) for k in FIELDS[1:]]
                o, h, l, c, v = vals
                if (not all(math.isfinite(n) for n in vals)
                        or not (0 < l <= min(o, c) <= max(o, c) <= h and v >= 0)
                        or day.isoformat() in found):
                    raise ValueError("SIP_CACHE_BAD_ROW:" + symbol)
                found[day.isoformat()] = [day.isoformat(), *vals]
        if set(found) != expected:
            raise ValueError("SIP_CACHE_MISSING_XNYS_SESSION:" + symbol)
        item = next(x for x in audit["symbols"] if x["symbol"] == symbol)
        if (len(found) != item.get("bars") or item.get("date") != last.isoformat()
                or abs(found[last.isoformat()][4] - float(item["close"])) > 1e-7):
            raise ValueError("SIP_CACHE_AUDIT_ROW_MISMATCH:" + symbol)
        rows[symbol] = found
    return {"last": last, "expected_last": expected_last, "rows": rows}


def merge_incremental(old, fresh, cursor, expected_last):
    """Reject missing or changed overlap. Never silently revise frozen price history."""
    needed = {d.isoformat() for d in trading_sessions(cursor, expected_last)}
    if not needed.issubset(fresh):
        raise ValueError("SIP_INCREMENTAL_MISSING_SESSIONS:" + str(len(needed - set(fresh))))
    overlap = {k for k in old if k >= cursor.isoformat()}
    if not overlap.issubset(fresh):
        raise ValueError("SIP_INCREMENTAL_MISSING_OVERLAP")
    for day in overlap:
        if old[day] != fresh[day]:
            raise ValueError("SIP_INCREMENTAL_PRICE_REVISION:" + day)
    return {**old, **fresh}
