import unittest
from unittest.mock import Mock, patch

from common import GitCase
from research_hub.contracts import document
from research_hub.operations import POLICY, await_receipt, reserve, reserve_retry


class OperationsTests(GitCase):
    def test_single_reservation_and_retry(self):
        self.snapshot().publish({POLICY: document({
            "paused": False, "max_wait_seconds": 100, "max_inflight": 1,
            "projects": {"pilot": {"paused": False}},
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


class ActiveWaitTests(unittest.TestCase):
    def test_lifetime_count_does_not_block_a_new_reservation(self):
        store = Mock()
        prior = {f"research_hub/requests/old-{i}/request.json": {
            "project_id": "pilot", "deadline": 10, "artifact": f"research_hub/inbox/old-{i}.json",
        } for i in range(12)}
        store.paths = set(prior)
        store.read.side_effect = prior.get
        request = {"request_id": "new-review", "project_id": "pilot", "requested_at": 20, "deadline": 30,
                   "thread_id": "6b1a924b-f140-83e8-a510-c2ab829428cb", "artifact": "research_hub/inbox/new.json"}
        with patch("research_hub.operations.guard", return_value=(
                {"max_wait_seconds": 100, "max_inflight": 1}, {"request_budget": 9})), \
                patch("research_hub.operations.probe", return_value={"request_status": "WAITING_FOR_ARTIFACT"}):
            self.assertEqual(reserve(store, request)["request_status"], "RESERVED_SEND_ONCE")
            prior["research_hub/requests/old-0/request.json"]["deadline"] = 25
            with self.assertRaisesRegex(ValueError, "dispatch concurrency exhausted"):
                reserve(store, request)

    def test_checks_immediately_then_every_ten_seconds_until_consumed(self):
        time_now = [100]
        check_times = []
        store = Mock()
        store.read.side_effect = {
            "research_hub/requests/request-one/request.json": {
                "request_id": "request-one", "project_id": "pilot", "deadline": 280,
            },
            "research_hub/requests/request-one/retry.json": None,
            "research_hub/communication/recoveries/request-one.json": None,
        }.__getitem__

        def snapshot(*_):
            check_times.append(time_now[0])
            time_now[0] += 3
            return store

        def sleep(seconds):
            time_now[0] += seconds

        with patch("research_hub.operations.Snapshot", side_effect=snapshot), \
                patch("research_hub.operations.guard", return_value=(
                    {"min_check_interval_seconds": 10, "max_checks_per_wait": 18}, {})), \
                patch("research_hub.operations.probe", side_effect=[
                    {"request_status": "WAITING_FOR_ARTIFACT"}, {"request_status": "CONSUMED"},
                ]) as probe, \
                patch("research_hub.operations.time.time", side_effect=lambda: time_now[0]), \
                patch("research_hub.operations.time.sleep", side_effect=sleep) as sleeper:
            result = await_receipt("request-one")

        self.assertEqual(check_times, [100, 110])
        sleeper.assert_called_once_with(7)
        self.assertEqual(result["request_status"], "CONSUMED")
        self.assertEqual(probe.call_count, 2)

    def test_known_deadline_also_stops_after_remote_failure(self):
        time_now = [100]
        store = Mock()
        store.read.side_effect = [
            {"request_id": "request-one", "project_id": "pilot", "deadline": 115},
            None,
            None,
        ]

        def sleep(seconds):
            time_now[0] += seconds

        with patch("research_hub.operations.Snapshot", side_effect=[store, OSError("unavailable")]) as snapshot, \
                patch("research_hub.operations.guard", return_value=(
                    {"min_check_interval_seconds": 10, "max_checks_per_wait": 18}, {})), \
                patch("research_hub.operations.probe",
                      return_value={"request_status": "WAITING_FOR_ARTIFACT"}), \
                patch("research_hub.operations.time.time", side_effect=lambda: time_now[0]), \
                patch("research_hub.operations.time.sleep", side_effect=sleep) as sleeper:
            result = await_receipt("request-one")

        self.assertEqual(result["request_status"], "AWAITING_MANUAL_OR_LATE_RECEIPT")
        self.assertEqual(result["probes"][-1]["state"], "REMOTE_UNAVAILABLE")
        self.assertEqual(snapshot.call_count, 2)
        sleeper.assert_called_once_with(10)
