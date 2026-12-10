"""Validate a conversation handoff against the Research Hub and fence its delivery."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from jsonschema import Draft202012Validator, FormatChecker

from ..contracts import FILES, ID, SHA, URI, array, decode, document, envelope, epoch, identifier
from ..evidence import sha
from ..gitstore import git
from ..handoff import reconcile
from ..operations import guard
from ..state import read_run, task_path

ROOT = "research_hub/communication"
REPO = "chengquansen-comments/Quant"
HANDOFFS = ("TASK_AVAILABLE", "TASK_CLAIMED", "EVIDENCE_READY", "REVIEW_REQUEST",
            "REVIEW_PUBLISHED", "REVIEW_CONSUMED", "NEXT_TASK_REQUEST", "TASK_PUBLISHED")
SCHEMA = envelope("communication message", {
    "message_id": ID, "request_id": ID, "correlation_id": ID,
    "message_type": {"enum": [*HANDOFFS, "ACK_TEST", "CAPABILITY_PROBE",
                               "BLOCKER_REPORT", "PAUSE", "RESUME", "CANCEL"]},
    "task_id": {"oneOf": [ID, {"type": "null"}]},
    "task_version": {"oneOf": [ID, {"type": "null"}]},
    "run_id": {"oneOf": [ID, {"type": "null"}]},
    "sender_agent_id": ID, "receiver_agent_id": ID,
    "target_conversation_id": {"type": "string", "format": "uuid"},
    "evidence_commit_sha": {"oneOf": [SHA, {"type": "null"}]},
    "source_refs": array(URI),
    "expected_artifact_path": {"type": ["string", "null"],
                               "pattern": r"^research_hub/inbox/[a-z0-9][a-z0-9._-]*\.json$"},
    "expected_response": {"enum": ["ack", "task", "review", "consumption", "capability"]},
    "created_at": {"type": "string", "format": "date-time"},
    "expires_at": {"type": "string", "format": "date-time"},
    "authorization_scope": ID,
})
SCHEMA["allOf"] = [{
    "if": {"properties": {"message_type": {"enum": list(HANDOFFS)}}},
    "then": {"properties": {"evidence_commit_sha": SHA, "task_id": ID, "task_version": ID,
                             "source_refs": array(URI, 1)}},
}, {
    "if": {"properties": {"message_type": {"enum": ["REVIEW_REQUEST", "REVIEW_PUBLISHED"]}}},
    "then": {"properties": {"run_id": ID, "expected_artifact_path": {"type": "string"}}},
}, {
    "if": {"properties": {"message_type": {"const": "REVIEW_REQUEST"}}},
    "then": {"properties": {"expected_response": {"const": "review"}}},
}, {
    "if": {"properties": {"message_type": {"const": "REVIEW_PUBLISHED"}}},
    "then": {"properties": {"expected_response": {"const": "consumption"}}},
}, {
    "if": {"properties": {"message_type": {"const": "NEXT_TASK_REQUEST"}}},
    "then": {"properties": {"expected_response": {"const": "task"},
                             "expected_artifact_path": {"type": "string"}}},
}]


def validate_message(value):
    error = next(Draft202012Validator(SCHEMA, format_checker=FormatChecker()).iter_errors(value), None)
    if error:
        raise ValueError(f"communication schema violation at {error.json_path} ({error.validator})")
    if epoch(value["expires_at"]) <= epoch(value["created_at"]):
        raise ValueError("message expiry must follow creation")
    return value


def resolve(registry, message):
    project = message["project_id"]
    agents = registry["projects"].get(project, {}).get("agents", {})
    receiver = agents.get(message["receiver_agent_id"])
    if (not receiver or receiver["conversation_id"] != message["target_conversation_id"]
            or message["sender_agent_id"] not in agents
            or message["authorization_scope"] not in receiver["authorization_scope"]):
        raise ValueError("message does not match a registered and authorized project route")
    if message["message_type"] in HANDOFFS and message["authorization_scope"] == "diagnostics":
        raise ValueError("diagnostic authorization cannot dispatch a research handoff")
    if not receiver["enabled"] or receiver["pause_state"] != "active":
        raise ValueError("receiver is disabled or paused")
    return receiver


def published_run(store, project, task, run):
    root = task_path(project, task)
    path = f"{root}/runs/{identifier(run)}"
    commits = git("log", "--diff-filter=A", "--format=%H", store.head, "--",
                  f"{path}/results.json").decode().splitlines()
    if len(commits) != 1:
        raise ValueError("run needs one immutable evidence publication")
    commit = commits[0]
    frozen = store.read(f"{root}/task.json")
    read_run(store, frozen, run, commit)
    files = {f"{path}/{name}": store.raw(f"{path}/{name}", commit) for name in FILES}
    if any(store.raw(path) != raw for path, raw in files.items()):
        raise ValueError("current run differs from original evidence")
    return commit, files


def review_receipt(store, request):
    commit, _ = published_run(store, request["project_id"], request["task_id"], request["run_id"])
    if request.get("evidence_commit_sha", commit) != commit:
        raise ValueError("request conflicts with published evidence commit")
    result = reconcile(store, "review", request["project_id"], request["task_id"],
                       request["task_version"], request["artifact"], request["actor"],
                       request["run_id"], evidence_commit=commit)
    return {**result, "evidence_commit_sha": commit}


def reserve_recovery(store, request_id, probe, now):
    """One explicitly scoped recovery after a verified capability change."""
    folder = f"research_hub/requests/{identifier(request_id)}"
    request = store.read(f"{folder}/request.json")
    retry = store.read(f"{folder}/retry.json")
    if not request or not retry or request["kind"] != "review":
        raise ValueError("recovery requires a previously retried review request")
    guard(store, request["project_id"])
    receipt = review_receipt(store, request)
    if receipt["request_status"] != "WAITING_FOR_ARTIFACT":
        return receipt
    path = f"{ROOT}/recoveries/{request_id}.json"
    if store.read(path):
        return {"request_status": "RECOVERY_ALREADY_RESERVED", "head": store.head}
    registry = store.read(f"{ROOT}/agent_registry.json") or decode(
        Path(__file__).with_name("agent_registry.json").read_bytes())
    target = registry["projects"][request["project_id"]]["agents"][request["actor"]]
    if (not target["enabled"] or target["pause_state"] != "active"
            or target["conversation_id"] != request["thread_id"]
            or "review-recovery" not in target["authorization_scope"]):
        raise ValueError("recovery route is unavailable")
    policy = store.read(f"{ROOT}/communication_policy.json") or decode(
        Path(__file__).with_name("communication_policy.json").read_bytes())
    if request_id not in policy["authorized_recovery_requests"]:
        raise ValueError("this request is outside the one-time recovery authorization")
    schema_path = "research_hub/schemas/review.schema.json"
    commit = receipt["evidence_commit_sha"]
    blob = git("rev-parse", f"{commit}:{schema_path}").decode().strip()
    content = decode(store.raw(schema_path, commit))
    if (probe["thread_id"] != target["conversation_id"] or probe["request_id"] != request_id
            or probe["evidence_commit_sha"] != commit or probe["blob_sha"] != blob
            or probe["required"] != content["required"] or probe["target_status"] != "idle"
            or not 0 <= now - epoch(probe["observed_at"]) <= 1800
            or epoch(probe["observed_at"]) <= retry["deadline"]):
        raise ValueError("recovery requires a fresh matching read probe and an idle registered target")
    record = {"request_id": request_id, "attempt": 3, "reserved_at": now,
              "deadline": now + 240, "artifact": request["artifact"],
              "evidence_commit_sha": commit, "probe": probe}
    head = store.publish({path: document(record)}, f"research hub: reserve capability recovery {request_id}")
    return {**receipt, "head": head, "request_status": "RECOVERY_RESERVED_SEND_ONCE",
            "recovery": record}


def export_evidence(store, request, destination):
    receipt = review_receipt(store, request)
    commit, files = published_run(store, request["project_id"], request["task_id"], request["run_id"])
    sources = {path: {"sha256": sha(raw), "bytes": len(raw)} for path, raw in files.items()}
    results = decode(next(raw for path, raw in files.items() if path.endswith("/results.json")))
    manifest = {"repository": REPO, "source_commit": commit, "request_id": request["request_id"],
                "source_paths": sources, "delivery": "original Git blobs",
                "input_hash": results["input_hash"], "output_hash": results["output_hash"],
                "data_manifest": results["data_manifest"]}
    with ZipFile(destination, "x", compression=ZIP_DEFLATED) as output:
        for path, raw in files.items():
            output.writestr(path, raw)
        output.writestr("evidence_manifest.json", document(manifest))
    return {**receipt, "archive_sha256": sha(Path(destination).read_bytes()), "manifest": manifest}
