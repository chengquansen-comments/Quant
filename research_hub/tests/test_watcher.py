import time
from concurrent.futures import ThreadPoolExecutor

from common import GitCase
from research_hub.communication.ledger import Ledger
from research_hub.communication.watcher import Watch, routes
from research_hub.contracts import decode, document
from research_hub.handoff import reconcile

PLANNING = "6b1a924b-f140-83e8-a510-c2ab829428cb"
EXECUTION = "01a2602a-0b3d-74d3-8832-9cb1c1ceae3d"
SENDER = "01a26087-8a73-74f2-8cf0-a649fcd2c42b"
OTHER = "01a2627b-b20e-7652-b725-57340806e16d"
ROUTE = {
    "repository": "chengquansen-comments/Quant", "branch": "research/test-hub", "planning_conversation": PLANNING,
    "execution_conversation": EXECUTION, "planning_author": "planning", "enabled": True,
    "max_notifications": 2, "max_tasks": 1, "retry_seconds": 30,
}


class WatcherTests(GitCase):
    def setUp(self):
        super().setUp()
        self.now = int(time.time())
        self.ledger = Ledger("state", "pilot")
        self.watch = Watch(self.ledger, ROUTE)

    def test_baseline_task_review_restart_ack_and_consumption(self):
        self.snapshot().publish({"research_hub/inbox/old.json": document({**self.task, "task_id": "old"})},
                                "historical task")
        self.assertEqual(self.watch.scan(self.snapshot(), self.now), "BASELINED")
        path = "research_hub/inbox/new.v1.json"
        new_task = {**self.task, "task_id": "new", "hypothesis": "Distinct test hypothesis"}
        task_sha = self.snapshot().publish({path: document(new_task)}, "new Task")
        self.watch.scan(self.snapshot(), self.now)
        task, = self.watch.report(self.now)["outbox"]
        self.assertEqual(task["envelope"]["commit"], task_sha)
        request = task["request"]
        self.assertEqual(self.watch.reserve(request, SENDER, self.now), "CAPABILITY_REQUIRED")
        self.assertEqual(self.watch.reserve(request, SENDER, self.now, "0" * 40), "CURSOR_ADVANCED")
        self.watch.capability("AVAILABLE", self.now)
        self.ledger.pause(True)
        self.assertEqual(self.watch.reserve(request, SENDER, self.now), "PAUSED")
        self.ledger.pause(False)
        with ThreadPoolExecutor(2) as pool:
            states = list(pool.map(lambda sender: self.watch.reserve(request, sender, self.now), [SENDER, OTHER]))
        self.assertCountEqual(states, ["SEND_ONCE", "SENDING"])
        sender = SENDER if states[0] == "SEND_ONCE" else OTHER
        restarted = Watch(Ledger("state", "pilot"), ROUTE)
        self.assertEqual(restarted.reserve(request, SENDER, self.now), "SENDING")
        with self.assertRaisesRegex(ValueError, "receipt sender"):
            restarted.event({"request": request, "sender": PLANNING, "event": "accepted"}, self.now)
        receipt = {"request": request, "sender": sender, "turn": "task-turn"}
        with self.assertRaisesRegex(ValueError, "different conversation"):
            restarted.event({**receipt, "event": "accepted", "target": PLANNING}, self.now)
        restarted.event({**receipt, "event": "accepted", "target": EXECUTION}, self.now)
        restarted.event({**receipt, "event": "delivery"}, self.now)
        restarted.event({**receipt, "event": "ack", "reply": "task-ack"}, self.now)
        result = reconcile(self.snapshot(), "task", "pilot", "new", "v1", path, "planning", consume=True)
        restarted.scan(self.snapshot(), self.now)
        row, = restarted.report(self.now, request)["outbox"]
        self.assertEqual((row["state"], row["ack_id"], row["consumption_commit"]),
                         ("CONSUMED", "task-ack", result["consumption_commit"]))

        _, lease = self.running()
        evidence = self.action("publish", 2, lease=lease, files=self.files())["head"]
        self.action("open-review", 3, actor="planning")
        review_path = "research_hub/inbox/task.review.v1.json"
        review_sha = self.snapshot().publish({
            review_path: document({**self.review(evidence), "reviewer": "planning"}),
        }, "new Review")
        restarted.scan(self.snapshot(), self.now)
        review, = restarted.report(self.now)["outbox"]
        self.assertEqual(review["envelope"]["commit"], review_sha)
        self.assertIn(evidence, review["envelope"]["prompt"])
        self.assertEqual(restarted.reserve(review["request"], SENDER, self.now), "SEND_ONCE")

    def test_retry_is_bounded_and_other_project_cannot_receive(self):
        other_route = {**ROUTE, "execution_conversation": OTHER}
        routes({"version": "1.0", "enabled": True, "projects": {"pilot": ROUTE, "other": other_route}})
        with self.assertRaisesRegex(ValueError, "unique"):
            routes({"version": "1.0", "enabled": True, "projects": {"pilot": ROUTE, "other": ROUTE}})
        other = Watch(Ledger("state", "other"), other_route)
        before = self.snapshot()
        for watch in (self.watch, other):
            watch.scan(before, self.now)
        self.snapshot().publish({
            "research_hub/inbox/new.v1.json": document({
                **self.task, "task_id": "new", "hypothesis": "Second distinct test hypothesis",
            }),
        }, "new task")
        self.watch.scan(self.snapshot(), self.now)
        other.scan(self.snapshot(), self.now)
        self.assertEqual(other.report(self.now)["outbox"], [])
        with self.assertRaisesRegex(ValueError, "persisted project binding"):
            Watch(self.ledger, other_route).report(self.now)
        with self.assertRaises(ValueError):
            self.watch.scan(before, self.now)
        request = self.watch.report(self.now)["outbox"][0]["request"]
        self.watch.capability("AVAILABLE", self.now)
        self.assertEqual(self.watch.reserve(request, SENDER, self.now), "SEND_ONCE")
        unsent = {"request": request, "sender": SENDER, "event": "unsent"}
        self.watch.event(unsent, self.now)
        self.assertEqual(self.watch.reserve(request, SENDER, self.now + 29), "RETRY_WAIT")
        self.assertEqual(self.watch.reserve(request, SENDER, self.now + 30), "SEND_ONCE")
        self.watch.event(unsent, self.now + 30)
        self.assertEqual(self.watch.reserve(request, SENDER, self.now + 90), "EXHAUSTED")

    def test_foreground_request_owns_its_result_until_the_latest_deadline(self):
        self.watch.scan(self.snapshot(), self.now)
        paths = {}
        files = {}
        for task in ("first", "late"):
            path = f"research_hub/inbox/{task}.v1.json"
            paths[task] = path
            files[path] = document({**self.task, "task_id": task, "hypothesis": f"Distinct {task}"})
            files[f"research_hub/requests/{task}/request.json"] = document({
                "request_id": task, "project_id": "pilot", "kind": "task", "task_id": task,
                "task_version": "v1", "actor": "planning", "thread_id": PLANNING,
                "artifact": path, "deadline": self.now + 30,
            })
        files["research_hub/requests/late/retry.json"] = document({
            "request_id": "late", "deadline": self.now + 60,
        })
        self.snapshot().publish(files, "planning responses tied to active requests")
        self.watch.scan(self.snapshot(), self.now)
        self.assertEqual({row["request"] for row in self.watch.report(self.now)["outbox"]},
                         {"first", "late"})
        self.watch.capability("AVAILABLE", self.now)
        self.assertEqual(self.watch.reserve("first", SENDER, self.now), "FOREGROUND_WAIT")
        with self.ledger.lock() as db:
            raw, = db.execute("SELECT envelope FROM watch_outbox WHERE request='first'").fetchone()
            legacy = decode(raw)
            del legacy["foreground_until"]
            db.execute("UPDATE watch_outbox SET envelope=? WHERE request='first'", (document(legacy),))
        self.assertEqual(self.watch.reserve("first", SENDER, self.now, store=self.snapshot()),
                         "FOREGROUND_WAIT")
        self.assertEqual(self.watch.reserve("late", SENDER, self.now + 59), "FOREGROUND_WAIT")
        reconcile(self.snapshot(), "task", "pilot", "first", "v1", paths["first"], "planning", consume=True)
        self.watch.scan(self.snapshot(), self.now + 59)
        self.assertEqual(self.watch.reserve("first", SENDER, self.now + 60), "CONSUMED")
        self.assertEqual(self.watch.reserve("late", SENDER, self.now + 60), "SEND_ONCE")
        self.assertEqual(self.watch.reserve("late", OTHER, self.now + 60), "SENDING")
