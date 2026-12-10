from common import GitCase
from research_hub.contracts import document
from research_hub.operations import POLICY, reserve, reserve_retry


class OperationsTests(GitCase):
    def test_single_reservation_and_retry(self):
        self.snapshot().publish({POLICY: document({
            "paused": False, "max_wait_seconds": 100, "max_inflight": 1,
            "projects": {"pilot": {"paused": False, "request_budget": 4}},
        })}, "test operations policy")
        # An elapsed deadline lets the second attempt be tested without a live wait.
        request = {"request_id": "request-one", "thread_id": "6b1a924b-f140-83e8-a510-c2ab829428cb",
                   "kind": "task", "project_id": "pilot", "task_id": "next-task", "task_version": "v1",
                   "artifact": "research_hub/inbox/next-task.json", "actor": "planner", "run_id": None,
                   "requested_at": 1, "deadline": 10}
        self.assertEqual(reserve(self.snapshot(), request)["request_status"], "RESERVED_SEND_ONCE")
        self.assertEqual(reserve(self.snapshot(), request)["request_status"], "EXISTING_RESERVATION")
        self.assertEqual(reserve_retry(self.snapshot(), "request-one", 30)["request_status"],
                         "RETRY_RESERVED_SEND_ONCE")
        self.assertEqual(reserve_retry(self.snapshot(), "request-one", 30)["request_status"],
                         "RETRY_ALREADY_RESERVED")
