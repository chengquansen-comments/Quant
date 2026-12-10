"""Validate a specific Planning artifact and optionally reconcile it exactly once."""
from types import SimpleNamespace

from .contracts import document, identifier, validate
from .gitstore import ROOT, git
from .evidence import sha
from .state import TERMINAL, move, submit, task_path, validate_review


def reconcile(store, kind, project, task, version, artifact, actor, run=None, consume=False,
              evidence_commit=None):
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
    additions = git("log", "--diff-filter=A", "--format=%H", store.head, "--", artifact).decode().splitlines()
    if additions != [origin]:
        raise ValueError("inbox artifact has been replaced since publication")
    if kind == "review":
        validate_review(store, existing, state, actor, value)
        if evidence_commit:
            ref = f"https://github.com/chengquansen-comments/Quant/blob/{evidence_commit}/{root}/runs/{run}/results.json"
            if ref not in value["evidence_refs"]:
                raise ValueError("review does not bind the request's exact evidence commit")
    source = {"commit": origin, "path": artifact}

    if kind == "review" and state["status"] in TERMINAL:
        path = f"{root}/reviews/{identifier(value['review_id'])}.json"
        if store.read(path) != value:
            raise ValueError("closed run has a different review")
        consumed = git("log", "-1", "--format=%H", store.head, "--", f"{root}/state.json").decode().strip()
        return {"head": store.head, "source": source, "consumption_commit": consumed,
                "request_status": "CONSUMED", "state": state}
    if kind == "task" and existing:
        if existing != value:
            raise ValueError("inbox task differs from accepted task")
        consumed = git("log", "-1", "--format=%H", store.head, "--", f"{root}/task.json").decode().strip()
        return {"head": store.head, "source": source, "consumption_commit": consumed,
                "request_status": "CONSUMED", "state": state}
    if not consume:
        return {"head": store.head, "source": source, "request_status": "SCHEMA_VALIDATED"}
    if kind == "task":
        head = submit(store, value, "codex-receiver", source)
        return {"head": head, "source": source, "consumption_commit": head, "request_status": "CONSUMED"}
    args = SimpleNamespace(project=project, task=task, version=version, actor=actor,
                           action="review", rev=state["revision"], op=f"handoff-{sha(document(value))[:24]}",
                           lease=None)
    consumed = move(store, args, value, source=source)
    return {**consumed, "source": source, "consumption_commit": consumed["head"], "request_status": "CONSUMED"}
