from common import GitCase
from research_hub.contracts import document
from research_hub.handoff import reconcile


class HandoffTests(GitCase):
    def test_ready_review_consumes_once_and_stops_new_trigger(self):
        _, lease = self.running()
        result = self.action("publish", 2, lease=lease, files=self.files())
        self.action("open-review", 3, actor="planner")
        path = "research_hub/inbox/review.json"
        args = ("review", "pilot", "task", "v1", path, "planner", "r1")
        self.assertEqual(reconcile(self.snapshot(), *args)["request_status"], "WAITING_FOR_ARTIFACT")
        self.snapshot().publish({path: document(self.review(result["head"]))}, "planning review")
        first = reconcile(self.snapshot(), *args, consume=True)
        second = reconcile(self.snapshot(), *args, consume=True)
        self.assertEqual(first["state"]["status"], "ACCEPTED")
        self.assertEqual(first["head"], second["head"])
        self.assertEqual(second["request_status"], "CONSUMED")
