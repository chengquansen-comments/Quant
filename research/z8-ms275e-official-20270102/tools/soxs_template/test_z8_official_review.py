import json
from hashlib import sha256
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import z8_official_review as review


class OfficialReview(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.file = self.folder / "selection.json"
        self.select("a")

    def select(self, name):
        record = dict(strategy=name, entry_point=f"tools.soxs_template.z8_{name}_official",
                      status="USER_DESIGNATED_OFFICIAL_READ_ONLY", **review.SAFETY)
        data = json.dumps(record).encode()
        digest = sha256(data).hexdigest()
        (self.folder / f"{name}.json").write_bytes(data)
        pointer = dict(record, record=f"{name}.json", sha256=digest)
        (self.folder / f"active_{name}.json").write_text(json.dumps(pointer))
        (self.folder / f"{name}.md").touch()
        self.role = dict(strategy=name, pointer=f"active_{name}.json", registration=digest,
                         runbook=f"{name}.md", entry_point=record["entry_point"])
        self.file.write_text(json.dumps(self.role))
        self.report = dict(record, registration=digest, cost="main", complete=True,
                           asof="d", upstream="d", recorded="d", independent_records=1)

    def resolve(self):
        return review.resolve(self.file, self.folder)

    def test_only_explicit_selection_changes_both_reviews(self):
        self.assertEqual(self.resolve()["strategy"], "a")
        self.select("b")
        self.assertEqual(self.resolve()["strategy"], "b")
        (self.folder / "active_b.json").unlink()
        with self.assertRaises(FileNotFoundError):
            self.resolve()

    def test_rejects_ambiguity(self):
        for data in ['{"strategy":"a","strategy":"b"}', json.dumps([self.role, self.role]),
                     json.dumps(dict(self.role, fallback="old"))]:
            self.file.write_text(data)
            with self.assertRaises(ValueError):
                self.resolve()

    def test_no_order_permission_or_digest_change(self):
        path = self.folder / self.role["pointer"]
        obj = json.loads(path.read_text())
        for change in [dict(orders_enabled=True), dict(auto_promote=True),
                       dict(read_only=False), dict(strategy="other"), dict(sha256="wrong")]:
            path.write_text(json.dumps(dict(obj, **change)))
            with self.assertRaises(ValueError):
                self.resolve()

    def test_current_status_independent_of_selection(self):
        for changes, current in [({}, True), ({"independent_records": 0}, False),
                                 ({"complete": False}, False), ({"recorded": "old"}, False),
                                 ({"upstream": None}, False)]:
            payload = SimpleNamespace(stdout=json.dumps(dict(self.report, **changes)))
            with patch.object(review, "resolve", return_value=self.role), \
                    patch.object(review.subprocess, "run", return_value=payload) as run:
                out = review.verify()
                self.assertTrue(out["daily_review"] and out["default_review"])
                self.assertIs(out["receipts_current"], current)
                self.assertEqual(run.call_args.args[0][-2:], [self.role["entry_point"], "verify"])
                run.assert_called_once()

    def test_mid_review_switch_rejected(self):
        payload = SimpleNamespace(stdout=json.dumps(self.report))
        with patch.object(review, "resolve", side_effect=[self.role, dict(self.role, strategy="b")]), \
                patch.object(review.subprocess, "run", return_value=payload):
            with self.assertRaises(ValueError):
                review.verify()
