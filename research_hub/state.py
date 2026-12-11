"""Task transitions and dependency checks against an immutable Git snapshot."""
import re
import time
from uuid import uuid4

from .contracts import FILES, TERMINAL, epoch, identifier, validate, document
from .evidence import bundle, digest, sha
from .gitstore import ROOT, Conflict

ACTIVE = ("CLAIMED", "RUNNING")


def project_path(project):
    return f"{ROOT}/projects/{identifier(project)}"


def task_path(project, task):
    return f"{project_path(project)}/tasks/{identifier(task)}"


def register(store, kind, value):
    validate(kind, value)
    project = project_path(value["project_id"])
    if kind == "objective":
        name = identifier(value["objective_version"])
        path = f"{project}/objectives/{name}.json"
    elif kind == "knowledge":
        name = identifier(value["knowledge_id"])
        version = identifier(value["knowledge_version"])
        path = f"{project}/knowledge/{name}/{version}.json"
    else:
        raise ValueError("unsupported registry")
    files = store.object(path, value)
    return store.publish(files, f"research hub: register {kind} {name}") if files else store.head


def _dependencies(store, task, require_ready=False):
    own_path = task_path(task["project_id"], task["task_id"])
    pending = list(task["dependency"])
    visited = set()
    while pending:
        dependency = pending.pop()
        path = task_path(dependency["project_id"], dependency["task_id"])
        if path == own_path:
            raise ValueError("cyclic task dependency")
        predecessor = store.read(f"{path}/task.json")
        if not predecessor or predecessor["task_version"] != dependency["task_version"]:
            raise ValueError(f"missing dependency version: {path}")
        if require_ready and store.read(f"{path}/state.json")["status"] != "ACCEPTED":
            raise Conflict(f"dependency awaiting acceptance: {path}")
        if path not in visited:
            visited.add(path)
            pending.extend(predecessor["dependency"])


def submit(store, task, actor, source=None):
    validate("task", task)
    root = task_path(task["project_id"], task["task_id"])
    files = store.object(f"{root}/task.json", task)
    if not files:
        return store.head
    now = int(time.time())
    validate_new_task(store, task, now)
    state = {"status": "PENDING", "revision": 0, "attempt": 0, "checkpoint": None}
    files[f"{root}/state.json"] = document(state)
    files[f"{root}/events/queued.json"] = document(
        {"action": "submit", "actor": actor, "at": now, "state": state,
         "source": source, "task_sha256": sha(document(task))}
    )
    return store.publish(files, f"research hub: submit {task['task_id']}")


def validate_new_task(store, task, now):
    if epoch(task["expires_at"]) <= now:
        raise ValueError("task has expired")
    if not store.read(f"{project_path(task['project_id'])}/objectives/{identifier(task['objective_version'])}.json"):
        raise ValueError("objective version is missing")
    _dependencies(store, task)
    # Task IDs are immutable. Also reject equivalent frozen work registered under a new ID.
    fingerprint = task_fingerprint(task)
    for path in store.paths:
        if path.startswith(ROOT + "/projects/") and path.endswith("/task.json"):
            if task_fingerprint(store.read(path)) == fingerprint:
                raise Conflict(f"duplicate research task: {path}")


def task_fingerprint(task):
    ignored = {"task_id", "task_version", "author", "expires_at", "lease_seconds", "max_attempts", "source_refs"}
    return sha(document({key: value for key, value in task.items() if key not in ignored}))


def lease_live(state, now):
    return state["status"] in ACTIVE and now < state["lease_until"]


def fence(task, state, actor, lease, now):
    if epoch(task["expires_at"]) <= now:
        raise Conflict("task expired")
    if not lease_live(state, now) or state["lease"] != lease or state["owner"] != actor:
        raise Conflict("lease expired or fencing token differs")


def move(store, args, payload=None, attachments=None, source=None):
    root = task_path(args.project, args.task)
    task = store.read(f"{root}/task.json")
    old = store.read(f"{root}/state.json")
    if not task or not old:
        raise ValueError("task is not registered")
    if task["task_version"] != args.version:
        raise Conflict("task version changed")
    op = identifier(args.op)
    if op == "queued":
        raise ValueError("queued is reserved")
    event_path = f"{root}/events/{op}.json"
    bindings = {
        "action": args.action, "actor": args.actor, "lease": args.lease, "expected": args.rev,
        "payload": payload, "attachments": digest(attachments) if attachments else None,
    }
    request_hash = sha(document(bindings))
    previous = store.read(event_path)
    if previous:
        if previous["request_hash"] != request_hash:
            raise Conflict("operation ID was already used with different inputs")
        return {"head": store.head, "state": old, "replayed": True}
    if old["revision"] != args.rev:
        raise Conflict("stale revision; reread status before a new operation")

    action, status = args.action, old["status"]
    state = dict(old, revision=old["revision"] + 1)
    now = int(time.time())
    expired = epoch(task["expires_at"]) <= now
    files = {}

    if status in TERMINAL:
        raise Conflict(f"task is final: {status}")
    if action == "claim":
        if expired or status not in (*ACTIVE, "PENDING") or lease_live(old, now):
            raise Conflict("claim requires an unexpired pending task or an expired lease")
        if state["attempt"] >= task["max_attempts"]:
            raise Conflict("attempt budget exhausted; record expiry")
        _dependencies(store, task, require_ready=True)
        state.pop("reason", None)
        state.update(status="CLAIMED", owner=args.actor, lease=uuid4().hex,
                     lease_until=min(now + task["lease_seconds"], epoch(task["expires_at"])),
                     attempt=state["attempt"] + 1)
    elif action in ("start", "heartbeat", "checkpoint", "fail", "publish"):
        fence(task, old, args.actor, args.lease, now)
        if action == "start" and status == "CLAIMED":
            state["status"] = "RUNNING"
        elif action in ("heartbeat", "checkpoint") and status == "RUNNING":
            if action == "checkpoint":
                if not re.fullmatch(r"[a-f0-9]{64}", payload or ""):
                    raise ValueError("checkpoint requires a SHA-256")
                state["checkpoint"] = payload
            state["lease_until"] = min(now + task["lease_seconds"], epoch(task["expires_at"]))
        elif action == "fail" and payload:
            state["status"] = "PENDING" if state["attempt"] < task["max_attempts"] else "BLOCKED"
            state["reason"] = payload
        elif action == "publish" and status == "RUNNING":
            evidence, result = bundle(task, attachments, seal=True)
            store.fetch(result["code_commit"])
            run = identifier(result["run_id"])
            path = f"{root}/runs/{run}"
            if any(item.startswith(path + "/") for item in store.paths):
                raise Conflict("run already exists")
            files.update({f"{path}/{name}": raw for name, raw in evidence.items()})
            state.update(status="RESULT_READY", run_id=run, executor=args.actor)
        else:
            raise Conflict(f"{action} is invalid from {status}")
    elif action == "open-review" and status == "RESULT_READY":
        read_run(store, task, old["run_id"])
        state["status"] = "UNDER_REVIEW"
    elif action == "review" and status == "UNDER_REVIEW":
        validate("review", payload)
        validate_review(store, task, old, args.actor, payload)
        files.update(store.object(f"{root}/reviews/{identifier(payload['review_id'])}.json", payload))
        state.update(status=payload["verdict"], review_id=payload["review_id"], next_task=payload["next_task"])
    elif action == "cancel" and payload and status in (*ACTIVE, "PENDING"):
        state.update(status="STOPPED", reason=payload)
    elif action == "expire" and status in (*ACTIVE, "PENDING") and (
        expired or (not lease_live(old, now) and old["attempt"] >= task["max_attempts"])
    ):
        state.update(status="STOPPED" if expired else "BLOCKED",
                     reason="task deadline passed" if expired else "attempt budget exhausted")
    else:
        raise Conflict(f"{action} is invalid from {status}")
    if state["status"] not in ACTIVE:
        for key in ("owner", "lease", "lease_until"):
            state.pop(key, None)
    files[f"{root}/state.json"] = document(state)
    files[event_path] = document({
        "action": action, "actor": args.actor, "at": now, "state": state,
        "request_hash": request_hash, "source": source,
    })
    head = store.publish(files, f"research hub: {action} {args.task}")
    return {"head": head, "state": state, "replayed": False}


def read_run(store, task, run, commit=None):
    path = f"{task_path(task['project_id'], task['task_id'])}/runs/{identifier(run)}"
    return bundle(task, {name: store.raw(f"{path}/{name}", commit) for name in FILES})[1]


def validate_review(store, task, state, actor, review):
    if actor != review["reviewer"] or actor == state["executor"]:
        raise ValueError("review requires a reviewer distinct from the executor")
    if any(review[key] != task[key] for key in ("project_id", "task_id", "task_version")):
        raise ValueError("review identity differs from frozen task")
    if review["run_id"] != state["run_id"]:
        raise ValueError("review refers to another run")
    suffix = f"/{task_path(task['project_id'], task['task_id'])}/runs/{state['run_id']}/results.json"
    repo = re.escape(f"https://github.com/{store.repository}/blob/") + r"([a-f0-9]{40})"
    refs = [match[1] for ref in review["evidence_refs"]
            if (match := re.fullmatch(repo + re.escape(suffix), ref, re.IGNORECASE))]
    current = read_run(store, task, state["run_id"])
    if not refs:
        raise ValueError("review evidence_refs must pin the run's results.json")
    for revision in refs:
        store.fetch(revision)
        if read_run(store, task, state["run_id"], revision) != current:
            raise ValueError("reviewed package differs from the published run")
    following = review["next_task"]
    if following and task_path(following["project_id"], following["task_id"]) == task_path(task["project_id"], task["task_id"]):
        raise ValueError("next task needs a new identity")
