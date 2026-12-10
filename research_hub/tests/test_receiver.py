import subprocess
from unittest.mock import patch

from common import GitCase
from research_hub.contracts import validate
from research_hub.gitstore import Conflict, git
from research_hub.state import submit


class ReceiverTests(GitCase):
    def test_freeze_and_deduplicate(self):
        store = self.snapshot()
        self.assertEqual(submit(store, self.task, "receiver"), store.head)
        with self.assertRaises(Conflict):
            submit(store, {**self.task, "task_id": "duplicate"}, "receiver")
        with self.assertRaises(Conflict):
            submit(store, {**self.task, "primary_metric": "different"}, "receiver")
        with self.assertRaises(ValueError):
            validate("task", {**self.task, "lease_seconds": 0})

    def test_remote_compare_and_set_and_exact_replay(self):
        stale = self.snapshot()
        receipt = self.action("claim", 0)
        with self.assertRaises(Conflict):
            self.action("claim", 0, store=stale, actor="other")
        replay = self.action("claim", 0)
        self.assertTrue(replay["replayed"])
        self.assertEqual(receipt["state"]["lease"], replay["state"]["lease"])
        with self.assertRaises(Conflict):
            self.action("claim", 0, actor="other")
        with self.assertRaisesRegex(Conflict, "task version"):
            self.action("start", 1, version="wrong")

    def test_reclaim_after_timeout_resume_and_exhaust(self):
        _, lease = self.running()
        checkpoint = "a" * 64
        state = self.action("checkpoint", 2, lease=lease, payload=checkpoint)["state"]
        with patch("research_hub.state.time.time", return_value=state["lease_until"] + 1):
            recovered = self.action("claim", 3, actor="backup")["state"]
            self.assertEqual(recovered["checkpoint"], checkpoint)
            with self.assertRaisesRegex(Conflict, "fencing token"):
                self.action("start", 4, lease=lease)
            final = self.action("fail", 4, lease=recovered["lease"], actor="backup", payload="source unavailable")
        self.assertEqual(final["state"]["status"], "BLOCKED")
        with self.assertRaisesRegex(Conflict, "final"):
            self.action("claim", 5)

    def test_cancel_and_deadline(self):
        self.assertEqual(self.action("cancel", 0, payload="user cancelled")["state"]["status"], "STOPPED")
        with self.assertRaises(Conflict):
            self.action("claim", 1)
        submit(self.snapshot(), {**self.task, "task_id": "expires", "hypothesis": "H2"}, "receiver")
        from research_hub.contracts import epoch
        with patch("research_hub.state.time.time", return_value=epoch(self.task["expires_at"]) + 1):
            self.assertEqual(self.action("expire", 0, task="expires")["state"]["status"], "STOPPED")

    def test_reconcile_push_after_transport_timeout(self):
        def push_but_lose_response(*args, **kwargs):
            result = git(*args, **kwargs)
            if args[0] == "push":
                raise subprocess.TimeoutExpired("git push", 90)
            return result

        store = self.snapshot()
        with patch("research_hub.gitstore.git", side_effect=push_but_lose_response):
            receipt = self.action("claim", 0, store=store)
        self.assertEqual(receipt["head"], self.snapshot().head)
        self.assertTrue(self.action("claim", 0)["replayed"])
