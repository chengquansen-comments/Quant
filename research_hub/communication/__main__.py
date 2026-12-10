"""Run one bounded communication operation. No command wakes a conversation itself."""

import argparse
import subprocess
import time
from pathlib import Path

from ..contracts import decode, document, identifier
from ..gitstore import Snapshot, git
from ..handoff import reconcile
from ..operations import BRANCH, guard
from .core import ROOT, SCHEMA, export_evidence, published_run, reserve_recovery, resolve, review_receipt, validate_message
from .ledger import Ledger
from .orchestration import observe


def bundled(name):
    return decode(Path(__file__).with_name(name).read_bytes())


def saved_request(store, request_id):
    request = store.read(f"research_hub/requests/{identifier(request_id)}/request.json")
    if not request:
        raise ValueError("unknown Research Hub request")
    return request


def check_formal(store, message):
    expected = message["expected_response"]
    path = message["expected_artifact_path"]
    if expected in ("review", "task", "consumption") and not path:
        raise ValueError("formal receipt requires an artifact path")
    sha = message["evidence_commit_sha"]
    if sha:
        git("merge-base", "--is-ancestor", sha, store.head)
        if not any(ref.startswith("https://github.com/chengquansen-comments/Quant/")
                   and (ref.endswith(f"/{sha}") or f"/{sha}/" in ref) for ref in message["source_refs"]):
            raise ValueError("source refs do not include the evidence commit")
    if expected == "task":
        return reconcile(store, "task", message["project_id"], message["task_id"],
                         message["task_version"], path, message["receiver_agent_id"])
    if expected in ("review", "consumption"):
        project, task, run = (message[k] for k in ("project_id", "task_id", "run_id"))
        original, _ = published_run(store, project, task, run)
        if original != sha:
            raise ValueError("message does not use the original evidence publication")
        author = message["receiver_agent_id"]
        if expected == "consumption":
            source_request = saved_request(store, message["correlation_id"])
            if any(source_request[k] != message[k] for k in ("project_id", "task_id", "task_version", "run_id")):
                raise ValueError("consumption notice differs from the source review request")
            author = source_request["actor"]
        return reconcile(store, "review", project, task, message["task_version"], path, author,
                         run, evidence_commit=sha)
    return {"request_status": "NO_FORMAL_ARTIFACT"}


def sync(ledger, request, result, now):
    status = result["request_status"]
    if status not in ("SCHEMA_VALIDATED", "CONSUMED"):
        return None
    current = ledger.state(request)["state"]
    origin = result["source"]["commit"]
    if current not in ("ARTIFACT_COMMITTED", "ARTIFACT_VERIFIED", "CONSUMED"):
        ledger.record(request, "ARTIFACT_COMMITTED", now, "github", origin)
        current = "ARTIFACT_COMMITTED"
    if current == "ARTIFACT_COMMITTED":
        ledger.record(request, "ARTIFACT_VERIFIED", now, "github", origin)
    if status == "CONSUMED":
        ledger.record(request, "CONSUMED", now, "github", result["consumption_commit"])
    return ledger.state(request)["state"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger-dir", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("schema")
    scan = sub.add_parser("scan")
    scan.add_argument("project_id")
    for name in ("check-review", "reserve-recovery", "export-evidence"):
        command = sub.add_parser(name)
        command.add_argument("request_id")
        if name != "check-review":
            command.add_argument("file", type=Path)
    for name in ("queue", "prepare", "reconcile"):
        command = sub.add_parser(name)
        command.add_argument("file", type=Path)
        if name == "prepare":
            command.add_argument("--target-status", choices=("idle", "active", "unknown"), required=True)
            command.add_argument("--capability", choices=("VERIFIED", "PARTIAL", "UNVERIFIED",
                                                        "BLOCKED", "UNAVAILABLE", "PERMISSION_PENDING"),
                                 required=True)
    for name in ("status", "receipt", "pause", "resume"):
        command = sub.add_parser(name)
        command.add_argument("project_id")
        if name in ("status", "receipt"):
            command.add_argument("request_id")
        if name == "receipt":
            command.add_argument("state", choices=("DELIVERED", "ACKNOWLEDGED", "PROCESSING", "RETRY_WAIT",
                                                   "BLOCKED", "CANCELLED"))
            command.add_argument("source")
            command.add_argument("reference")
    args = parser.parse_args()
    now = int(time.time())
    command = args.command
    if command == "schema":
        return SCHEMA
    if command == "scan":
        store = Snapshot("origin", BRANCH)
        policy = store.read(f"{ROOT}/communication_policy.json") or bundled("communication_policy.json")
        return observe(store, args.project_id, policy)
    if command in ("check-review", "reserve-recovery", "export-evidence"):
        store = Snapshot("origin", BRANCH)
        if command == "reserve-recovery":
            return reserve_recovery(store, args.request_id, decode(args.file.read_bytes()), now)
        request = saved_request(store, args.request_id)
        if command == "export-evidence":
            return export_evidence(store, request, args.file)
        return review_receipt(store, request)
    if args.ledger_dir is None:
        parser.error("--ledger-dir must point to the local communication state directory")
    if command in ("status", "receipt", "pause", "resume"):
        ledger = Ledger(args.ledger_dir, args.project_id)
        if command in ("pause", "resume"):
            ledger.pause(command == "pause")
            return {"project_id": args.project_id, "paused": command == "pause"}
        if command == "receipt":
            ledger.record(args.request_id, args.state, now, args.source, args.reference,
                          retry_base=bundled("communication_policy.json")["retry_base_seconds"])
        return ledger.state(args.request_id)
    message = validate_message(decode(args.file.read_bytes()))
    project, request = message["project_id"], message["request_id"]
    registry = bundled("agent_registry.json")
    target = resolve(registry, message)
    ledger = Ledger(args.ledger_dir, project)
    state = ledger.queue(message)
    if command == "queue":
        return {"state": state, "request_id": request, "target": target["conversation_id"]}
    store = Snapshot("origin", target["branch"])
    updated = store.read(f"{ROOT}/agent_registry.json") or registry
    if resolve(updated, message) != target:
        raise ValueError("the GitHub route changed; refresh the local registry before sending")
    policy = store.read(f"{ROOT}/communication_policy.json") or bundled("communication_policy.json")
    result = check_formal(store, message)
    expected = message["expected_response"]
    pending_consumption = expected == "consumption" and result["request_status"] == "SCHEMA_VALIDATED"
    formal_state = None if pending_consumption else sync(ledger, request, result, now)
    if command == "reconcile" or formal_state:
        return {"state": formal_state or state, "formal": result}
    if expected == "consumption" and not pending_consumption:
        return {"state": "AWAITING_ARTIFACT", "formal": result}
    if message["message_type"] == "NEXT_TASK_REQUEST":
        predecessor = saved_request(store, message["correlation_id"])
        if predecessor["request_id"] in policy["blocked_next_task_requests"]:
            raise ValueError("follow-up is outside the authorized recovery scope")
        prior = review_receipt(store, predecessor)
        next_identity = {k: message[k] for k in ("project_id", "task_id", "task_version")}
        if (prior["request_status"] != "CONSUMED" or prior["state"]["status"] != "ACCEPTED"
                or prior["state"]["next_task"] != next_identity):
            raise ValueError("next task requires a matching, formally consumed Review")
    if expected in ("task", "review"):
        reserved = saved_request(store, request)
        identity = {"kind": expected, "project_id": project, "task_id": message["task_id"],
                    "task_version": message["task_version"], "run_id": message["run_id"],
                    "artifact": message["expected_artifact_path"], "thread_id": target["conversation_id"],
                    "actor": message["receiver_agent_id"]}
        if any(reserved.get(key) != value for key, value in identity.items()):
            raise ValueError("message conflicts with the existing Research Hub reservation")
        if store.read(f"research_hub/requests/{request}/retry.json"):
            raise ValueError("legacy retry already reserved; inspect or use a separately authorized recovery")
    if message["authorization_scope"] != "diagnostics":
        guard(store, project)
    permit = ledger.begin_send(request, int(time.time()), args.target_status, args.capability, policy)
    return {"state": permit, "request_id": request, "target": target["conversation_id"],
            "platform": target["platform"], "transport_id": target["transport_id"]}


if __name__ == "__main__":
    try:
        print(document(main()).decode(), end="")
    except (ValueError, OSError, subprocess.TimeoutExpired) as error:
        raise SystemExit(str(error))
