#!/usr/bin/env python3
"""Offline tests: verified SIP incremental merge; no Alpaca credentials or network."""
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from soxs_incremental import load_verified_cache, merge_incremental, trading_sessions


class SOXSIncrementalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.start = dt.date(2026, 10, 5)
        self.last = dt.date(2026, 10, 9)
        self.days = trading_sessions(self.start, self.last)
        self.rows = {}
        hashes = {}
        audit_items = []
        for symbol in ("SOXS", "SOXX", "QQQ"):
            rows = [[d.isoformat(), 10.0, 11.0, 9.0, 10.5, 1000.0] for d in self.days]
            self.rows[symbol] = {r[0]: r for r in rows}
            path = self.root / (symbol + ".csv")
            with path.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["date", "open", "high", "low", "close", "volume"])
                w.writerows(rows)
            hashes[symbol] = hashlib.sha256(path.read_bytes()).hexdigest()
            audit_items.append({"symbol": symbol, "bars": len(rows),
                                "date": self.last.isoformat(), "close": 10.5})
        (self.root / "alpaca_audit.json").write_text(json.dumps({
            "status": "PASS", "provider": "alpaca", "feed": "sip",
            "adjustment": "split", "symbols": audit_items}), encoding="utf-8")
        (self.root / "soxs_forward_audit.json").write_text(json.dumps({
            "status": "PASS", "source": "Alpaca SIP", "feed": "sip",
            "adjustment": "split", "last": self.last.isoformat(),
            "raw_sha256": hashes, "frozen_overlap_verified": True,
            "first_new_anchor_verified": True}), encoding="utf-8")
        (self.root / "soxs_monitor_indicators.json").write_text(json.dumps({
            "status": "PASS", "latest_daily_session": self.last.isoformat(),
            "source_raw_sha256": hashes}), encoding="utf-8")

    def cache(self):
        return load_verified_cache(self.root, ("SOXS", "SOXX", "QQQ"),
                                   self.start, self.last)

    def test_verified_cache(self):
        cache = self.cache()
        self.assertEqual(cache["last"], self.last)
        self.assertEqual(cache["expected_last"], self.last)
        self.assertEqual(set(cache["rows"]["SOXS"]), set(self.rows["SOXS"]))

    def test_missing_cache_returns_none(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(load_verified_cache(d, ("SOXS", "SOXX", "QQQ"),
                                                 self.start, self.last))

    def test_modified_price_hash_rejected(self):
        p = self.root / "SOXS.csv"
        p.write_bytes(p.read_bytes().replace(b"10.5", b"10.6", 1))
        with self.assertRaisesRegex(ValueError, "SIP_CACHE_HASH_MISMATCH"):
            self.cache()

    def test_missing_file_rejected(self):
        (self.root / "QQQ.csv").unlink()
        with self.assertRaisesRegex(ValueError, "PARTIAL_OR_UNVERIFIED"):
            self.cache()

    def test_wrong_source_rejected(self):
        p = self.root / "alpaca_audit.json"
        a = json.loads(p.read_text())
        a["feed"] = "iex"
        p.write_text(json.dumps(a))
        with self.assertRaisesRegex(ValueError, "SOURCE_MISMATCH"):
            self.cache()

    def test_valid_overlap_and_new_day(self):
        old = self.cache()["rows"]["SOXS"]
        next_day = dt.date(2026, 10, 13)
        fresh = {k: v[:] for k, v in old.items() if k >= "2026-10-07"}
        fresh["2026-10-12"] = ["2026-10-12", 10.0, 11.0, 9.0, 10.5, 1000.0]
        fresh["2026-10-13"] = [next_day.isoformat(), 10.0, 11.0, 9.0, 10.5, 1000.0]
        merged = merge_incremental(old, fresh, dt.date(2026, 10, 7), next_day)
        self.assertEqual(len(merged), len(old) + 2)

    def test_price_revision_rejected(self):
        old = self.cache()["rows"]["SOXS"]
        fresh = {k: v[:] for k, v in old.items()}
        fresh["2026-10-08"][4] = 10.6
        with self.assertRaisesRegex(ValueError, "PRICE_REVISION"):
            merge_incremental(old, fresh, self.start, self.last)

    def test_missing_new_session_rejected(self):
        old = self.cache()["rows"]["SOXS"]
        fresh = {k: v[:] for k, v in old.items()}
        fresh.pop("2026-10-08")
        with self.assertRaisesRegex(ValueError, "MISSING_SESSIONS"):
            merge_incremental(old, fresh, self.start, self.last)


if __name__ == "__main__":
    unittest.main()
