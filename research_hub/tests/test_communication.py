from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from common import GitCase
from research_hub.communication.__main__ import bundled
from research_hub.communication.core import ROOT, export_evidence, published_run, reserve_recovery, resolve, review_receipt, validate_message
from research_hub.communication.ledger import Ledger
from research_hub.communication.orchestration import observe
from research_hub.contracts import SCHEMAS, decode, document
from research_hub.gitstore import git
from research_hub.handoff import reconcile
from research_hub.operations import POLICY

REGISTRY = bundled("agent_registry.json")
POLICY_SETTINGS = bundled("communication_policy.json")
PLANNING = "6b1a924b-f140-83e8-a510-c2ab829428cb"


def message(**changes):
    return {
        "protocol_version": "1.0.0", "project_id": "crypto-cycle-surface",
        "message_id": "m1", "request_id": "req1", "correlation_id": "req1",
        "message_type": "REVIEW_REQUEST", "task_id": "task", "task_version": "v1", "run_id": "r1",
        "sender_agent_id": "codex-execution", "receiver_agent_id": "chatgpt-planning",
        "target_conversation_id": PLANNING, "evidence_commit_sha": "a" * 40,
        "source_refs": ["https://github.com/chengquansen-comments/Quant/commit/" + "a" * 40],
        "authorization_scope": "research-handoff", "expected_response": "review",
        "expected_artifact_path": "research_hub/inbox/example.json",
        "created_at": "1970-01-01T00:00:01Z", "expires_at": "1970-01-01T00:10:00Z",
        **changes,
    }


class DeliveryTests(TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = self.directory.name
        self.ledger = Ledger(self.root, "crypto-cycle-surface")
        self.ledger.queue(validate_message(message()))

    def begin(self, now=10, status="idle", capability="VERIFIED"):
        return self.ledger.begin_send("req1", now, status, capability, POLICY_SETTINGS)

    def test_repeated_input_wrong_route_and_evidence_conflict(self):
        self.assertEqual(self.ledger.queue(message(message_id="m2")), "QUEUED")
        with self.assertRaisesRegex(ValueError, "conflicts"):
            self.ledger.queue(message(evidence_commit_sha="b" * 40))
        with self.assertRaisesRegex(ValueError, "different request"):
            self.ledger.queue(message(request_id="req2"))
        with self.assertRaisesRegex(ValueError, "registered"):
            resolve(REGISTRY, message(target_conversation_id="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"))
        with self.assertRaisesRegex(ValueError, "schema"):
            validate_message(message(evidence_commit_sha=None))
        with self.assertRaisesRegex(ValueError, "diagnostic"):
            resolve(REGISTRY, message(authorization_scope="diagnostics"))

    def test_restart_uncertain_network_and_bounded_retry(self):
        self.assertEqual(self.begin(), "SEND_ONCE")
        self.ledger = Ledger(self.root, "crypto-cycle-surface")
        self.assertEqual(self.begin(), "SENDING")
        with self.assertRaisesRegex(ValueError, "uncertain send"):
            self.ledger.record("req1", "RETRY_WAIT", 11, "timeout", "a")
        self.ledger.record("req1", "RETRY_WAIT", 11, "confirmed-not-delivered", "attempt-1")
        self.assertEqual(self.begin(70), "RETRY_WAIT")
        self.assertEqual(self.begin(71), "SEND_ONCE")
        self.ledger.record("req1", "RETRY_WAIT", 72, "confirmed-not-delivered", "attempt-2")
        self.assertEqual(self.begin(200), "DEAD_LETTER")
        self.assertEqual(self.ledger.state("req1")["attempts"], 2)

    def test_capability_wait_busy_expired_and_project_pause(self):
        self.assertEqual(self.begin(status="active"), "TARGET_BUSY_OR_UNVERIFIED")
        self.assertEqual(self.begin(capability="UNAVAILABLE"), "CAPABILITY_BLOCKED")
        self.assertEqual(self.begin(capability="PERMISSION_PENDING"), "PERMISSION_PENDING")
        self.ledger.pause(True)
        self.assertEqual(self.begin(), "PAUSED")
        other = Ledger(self.root, "factor-library")
        with self.assertRaisesRegex(ValueError, "no local ledger"):
            other.state("req1")
        other.queue(message(project_id="factor-library"))
        self.assertEqual(other.begin_send("req1", 10, "idle", "VERIFIED", POLICY_SETTINGS), "SEND_ONCE")
        self.assertEqual(self.ledger.state("req1")["attempts"], 0)
        self.ledger.pause(False)
        self.assertEqual(self.begin(600), "EXPIRED")

    def test_delivered_acknowledged_and_formal_receipts_are_separate(self):
        self.assertEqual(self.begin(), "SEND_ONCE")
        with self.assertRaisesRegex(ValueError, "invalid receipt"):
            self.ledger.record("req1", "ACKNOWLEDGED", 11, "native", "reply")
        self.ledger.record("req1", "DELIVERED", 11, "native", "turn")
        self.ledger.record("req1", "ACKNOWLEDGED", 12, "native", "reply")
        with self.assertRaisesRegex(ValueError, "GitHub"):
            self.ledger.record("req1", "ARTIFACT_COMMITTED", 13, "native", "reply")
        self.ledger.record("req1", "ARTIFACT_COMMITTED", 13, "github", "a" * 40)
        self.ledger.record("req1", "ARTIFACT_VERIFIED", 14, "github", "a" * 40)
        self.ledger.record("req1", "CONSUMED", 15, "github", "b" * 40)
        self.assertEqual(self.ledger.record("req1", "DELIVERED", 16, "native", "turn"), "CONSUMED")
        self.assertEqual(len(self.ledger.state("req1")["receipts"]), 5)


class FormalTests(GitCase):
    def prepare_review(self):
        _, lease = self.running()
        result = self.action("publish", 2, lease=lease, files=self.files())
        self.action("open-review", 3, actor="planner")
        return result["head"], {
            "request_id": "request-one", "kind": "review", "project_id": "pilot", "actor": "planner",
            "task_id": "task", "task_version": "v1", "run_id": "r1",
            "artifact": "research_hub/inbox/review.json", "thread_id": PLANNING,
        }

    def test_original_evidence_and_artifact_commits(self):
        commit, request = self.prepare_review()
        self.assertEqual(published_run(self.snapshot(), "pilot", "task", "r1")[0], commit)
        current = self.snapshot()
        self.assertEqual(observe(current, "pilot", POLICY_SETTINGS)["items"][0]["action"], "REVIEW_REQUEST")
        later = current.publish({"research_hub/aux.json": b"{}"}, "same evidence at a different head")
        misleading = self.review(later)
        self.snapshot().publish({request["artifact"]: document(misleading)}, "wrong bound review")
        with self.assertRaisesRegex(ValueError, "exact evidence commit"):
            review_receipt(self.snapshot(), request)
        self.snapshot().publish({request["artifact"]: document(self.review(commit))}, "rewrite")
        with self.assertRaisesRegex(ValueError, "replaced"):
            review_receipt(self.snapshot(), request)

    def test_archive_and_one_capability_recovery(self):
        schema_path = "research_hub/schemas/review.schema.json"
        self.snapshot().publish({schema_path: document(SCHEMAS["review"])}, "frozen review schema")
        commit, request = self.prepare_review()
        request_id = request["request_id"]
        folder = f"research_hub/requests/{request_id}"
        registry = deepcopy(REGISTRY)
        registry["projects"]["pilot"] = {"agents": {"planner": registry["projects"][
            "crypto-cycle-surface"]["agents"]["chatgpt-planning"]}}
        self.snapshot().publish({
            f"{folder}/request.json": document(request),
            f"{folder}/retry.json": document({"deadline": 1}),
            f"{ROOT}/agent_registry.json": document(registry),
            f"{ROOT}/communication_policy.json": document({"authorized_recovery_requests": [request_id]}),
            POLICY: document({"paused": False, "projects": {"pilot": {"paused": False}}}),
        }, "recovery fixtures")
        probe = {"thread_id": PLANNING, "request_id": request_id, "evidence_commit_sha": commit,
                 "blob_sha": git("rev-parse", f"{commit}:{schema_path}").decode().strip(),
                 "required": SCHEMAS["review"]["required"], "target_status": "idle",
                 "observed_at": datetime.fromtimestamp(11, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        with self.assertRaisesRegex(ValueError, "matching read probe"):
            reserve_recovery(self.snapshot(), request_id, {**probe, "blob_sha": "0" * 40}, 12)
        first = reserve_recovery(self.snapshot(), request_id, probe, 12)
        second = reserve_recovery(self.snapshot(), request_id, probe, 12)
        self.assertEqual(first["request_status"], "RECOVERY_RESERVED_SEND_ONCE")
        self.assertEqual(second["request_status"], "RECOVERY_ALREADY_RESERVED")
        self.assertEqual(first["head"], second["head"])
        with TemporaryDirectory() as root:
            archive = Path(root) / "bundle.zip"
            exported = export_evidence(self.snapshot(), request, archive)
            self.assertEqual(exported["manifest"]["source_commit"], commit)
            with ZipFile(archive) as proof:
                manifest = decode(proof.read("evidence_manifest.json"))
                self.assertEqual(len(manifest["source_paths"]), 8)
                for path in manifest["source_paths"]:
                    self.assertEqual(proof.read(path), self.snapshot().raw(path, commit))
            with self.assertRaises(FileExistsError):
                export_evidence(self.snapshot(), request, archive)

    def test_existing_and_consumed_review_resolve_original_shas(self):
        commit, request = self.prepare_review()
        old = self.snapshot().publish({request["artifact"]: document(self.review(commit))}, "Planning")
        data = review_receipt(self.snapshot(), request)
        self.assertEqual(data["source"]["commit"], old)
        result = reconcile(self.snapshot(), "review", "pilot", "task", "v1", request["artifact"], "planner",
                           "r1", consume=True, evidence_commit=commit)
        data = review_receipt(self.snapshot(), request)
        self.assertEqual(data["request_status"], "CONSUMED")
        self.assertEqual(data["source"]["commit"], old)
        self.assertEqual(data["consumption_commit"], result["head"])
        self.assertEqual(observe(self.snapshot(), "pilot", POLICY_SETTINGS)["items"][0]["action"], "CLOSED")
