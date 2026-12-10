from common import GitCase
from research_hub.contracts import FILES
from research_hub.evidence import bundle
from research_hub.gitstore import Conflict
from research_hub.state import read_run


class PublisherTests(GitCase):
    def test_publish_atomic_and_review(self):
        _, lease = self.running()
        files = self.files()
        receipt = self.action("publish", 2, lease=lease, files=files)
        self.assertTrue(self.action("publish", 2, lease=lease, files=files)["replayed"])
        self.assertEqual(receipt["state"]["status"], "RESULT_READY")
        self.assertEqual(read_run(self.snapshot(), self.task, "r1")["run_id"], "r1")
        self.action("open-review", 3, actor="planner")
        review = self.review(receipt["head"])
        with self.assertRaisesRegex(ValueError, "reviewer distinct"):
            self.action("review", 4, actor="worker", payload={**review, "reviewer": "worker"})
        self.assertEqual(self.action("review", 4, actor="planner", payload=review)["state"]["status"], "ACCEPTED")
        with self.assertRaises(Conflict):
            self.action("claim", 5)

    def test_reject_missing_sensitive_or_tampered_evidence(self):
        _, lease = self.running()
        files = self.files()
        missing = {key: value for key, value in files.items() if key != FILES[0]}
        with self.assertRaisesRegex(ValueError, "eight"):
            self.action("publish", 2, lease=lease, files=missing)
        with self.assertRaisesRegex(ValueError, "credential"):
            self.action("publish", 2, lease=lease, files={**files, "README.md": b"api_key=" + b"x" * 40})
        sealed, _ = bundle(self.task, files, seal=True)
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            bundle(self.task, {**sealed, "README.md": b"altered"}, seal=False)
        self.assertFalse(any("/runs/" in path for path in self.snapshot().paths))
