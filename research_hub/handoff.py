"""Validate a specific Planning artifact and optionally reconcile it exactly once."""
from types import SimpleNamespace

from .contracts import document, identifier, validate
from .gitstore import ROOT, git
from .evidence import sha
from .state import TERMINAL, move, read_run, submit, task_path


def reconcile(store, kind, project, task, version, artifact, actor, run=None, consume=False):
    root = task_path(project, task)
    identifier(version)
    identifier(actor)
    if not artifact.startswith(f"{ROOT}/inbox/") or not artifact.endswith(".json"):
        raise ValueError("expected artifact must be a named inbox JSON")
    if kind == "review" and not run:
        raise ValueError("review requires a run")
    if run:
        identifier(run)
    existing = store.read(f"{root}/task.json")
    state = store.read(f"{root}/state.json")
    if existing and existing["task_version"] != version:
        raise ValueError("frozen task version differs from handoff")
    if kind == "review" and (not state or state.get("run_id") != run or
                             state["status"] not in ("UNDER_REVIEW", *TERMINAL)):
        raise ValueError("review handoff does not match an active or closed run")

    value = store.read(artifact)
    if value is None:
        if existing and (kind == "task" or state["status"] in TERMINAL):
            raise ValueError("inbox artifact is missing for an already consumed handoff")
        return {"head": store.head, "request_status": "WAITING_FOR_ARTIFACT"}
    validate(kind, value)
    identity = {"project_id": project, "task_id": task, "task_version": version}
    if run:
        identity["run_id"] = run
    author = "author" if kind == "task" else "reviewer"
    if any(value[key] != wanted for key, wanted in identity.items()) or value[author] != actor:
        raise ValueError("inbox artifact identity differs from handoff")
    origin = git("log", "-1", "--format=%H", store.head, "--", artifact).decode().strip()
    source = {"commit": origin, "path": artifact}

    if kind == "review" and state["status"] in TERMINAL:
        path = f"{root}/reviews/{identifier(value['review_id'])}.json"
        if store.read(path) != value:
            raise ValueError("closed run has a different review")
        return {"head": store.head, "source": source, "request_status": "CONSUMED", "state": state}
    if kind == "task" and existing:
        if existing != value:
            raise ValueError("inbox task differs from accepted task")
        return {"head": store.head, "source": source, "request_status": "CONSUMED", "state": state}
    if not consume:
        return {"head": store.head, "source": source, "request_status": "SCHEMA_VALIDATED"}
    if kind == "task":
        head = submit(store, value, "codex-receiver", source)
        return {"head": head, "source": source, "request_status": "CONSUMED"}
    read_run(store, existing, run)
    args = SimpleNamespace(project=project, task=task, version=version, actor=actor,
                           action="review", rev=state["revision"], op=f"handoff-{sha(document(value))[:24]}",
                           lease=None)
    return {**move(store, args, value, source=source), "source": source, "request_status": "CONSUMED"}
