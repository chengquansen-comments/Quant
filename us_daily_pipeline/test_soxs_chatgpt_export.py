#!/usr/bin/env python3
"""Offline, credential-free snapshot export tests."""
import json
from pathlib import Path
import tempfile
import unittest

from soxs_chatgpt_export import make_snapshot, run


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.alpaca = {"status": "PASS", "feed": "sip", "adjustment": "split",
                       "symbols": [{"symbol": s, "date": "2026-10-13"} for s in ("SOXS", "SOXX", "QQQ")]}
        self.bridge = {"status": "PASS", "feed": "sip", "adjustment": "split",
                       "last": "2026-10-13", "raw_sha256": {"SOXS": "a", "SOXX": "b", "QQQ": "c"},
                       "in_memory_snapshot_sha256": "verified", "missing_sessions": 0,
                       "frozen_overlap_verified": True, "first_new_anchor_verified": True}
        self.monitor = {"status": "PASS", "latest_daily_session": "2026-10-13",
                        "source_raw_sha256": dict(self.bridge["raw_sha256"]),
                        "metrics": {s: {"last_complete_week": "2026-10-09"}
                                    for s in ("SOXS", "SOXX", "QQQ")},
                        "relative_strength": {}}
        self.save()

    def save(self):
        for name, item in (("alpaca_audit.json", self.alpaca),
                           ("soxs_forward_audit.json", self.bridge),
                           ("soxs_monitor_indicators.json", self.monitor)):
            (self.root / name).write_text(json.dumps(item), encoding="utf-8")

    def test_valid_snapshot_no_orders(self):
        report = run(self.root)
        self.assertEqual(report["status"], "PASS")
        self.assertFalse(report["orders_enabled"])
        self.assertIn("BLOCKED", report["strategy_signal"])
        self.assertTrue((self.root / "soxs_chatgpt_snapshot.json").exists())

    def test_reject_bad_source(self):
        self.alpaca["feed"] = "iex"
        self.save()
        with self.assertRaisesRegex(ValueError, "SIP_SPLIT_REQUIRED"):
            make_snapshot(self.root)

    def test_reject_mismatched_hash(self):
        self.monitor["source_raw_sha256"]["SOXS"] = "wrong"
        self.save()
        with self.assertRaisesRegex(ValueError, "HASH_OR_ANCHOR"):
            make_snapshot(self.root)

    def test_optional_sync_folder(self):
        with tempfile.TemporaryDirectory() as sync:
            run(self.root, sync)
            self.assertTrue((Path(sync) / "soxs_chatgpt_snapshot.json").is_file())

    def test_nonexistent_sync_folder_fails(self):
        with self.assertRaisesRegex(ValueError, "SYNC_DIR_MUST_EXIST"):
            run(self.root, self.root / "missing")


if __name__ == "__main__":
    unittest.main()
