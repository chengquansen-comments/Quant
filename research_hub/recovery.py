"""Reconstruct one study from the Git evidence and its state machine."""
from .contracts import document
from .evidence import sha
from .state import project_path, read_run, task_path

ACTIONS = {
    "PENDING": "claim if dependencies accepted",
    "CLAIMED": "start or reconcile the current lease",
    "RUNNING": "verify checkpoint hash and continue unfinished experiments",
    "RESULT_READY": "verify bundle and open review",
    "UNDER_REVIEW": "reconcile Planning review inbox",
}


def recover(store, project, task):
    project_root = project_path(project)
    root = task_path(project, task)
    protocol = store.read(f"{root}/task.json")
    state = store.read(f"{root}/state.json")
    if protocol is None or state is None:
        raise ValueError("recovery requires a registered task")
    objective = store.read(f"{project_root}/objectives/{protocol['objective_version']}.json")
    prior = []
    for dep in protocol["dependency"]:
        ref = task_path(dep["project_id"], dep["task_id"])
        dep_state = store.read(f"{ref}/state.json")
        review_id = dep_state.get("review_id")
        prior.append({**dep, "status": dep_state["status"], "review":
                      store.read(f"{ref}/reviews/{review_id}.json") if review_id else None})
    run = state.get("run_id")
    result = read_run(store, protocol, run) if run else None
    review = state.get("review_id")
    return {
        "head": store.head, "project_id": project,
        "project_handoff": store.read(f"{project_root}/coordination.json"),
        "objective": objective, "protocol": protocol, "protocol_sha256": sha(document(protocol)),
        "state": state, "dependencies": prior,
        "accepted_review": store.read(f"{root}/reviews/{review}.json") if review and state["status"] == "ACCEPTED" else None,
        "evidence_path": f"{root}/runs/{run}" if run else None,
        "code_commit": result["code_commit"] if result else None,
        "published_experiments": result["experiment_results"] if result else [],
        "pending_experiments": [] if result else protocol["experiments"],
        "pending_scope": "Unpublished. Inspect the matching local checkpoint to determine completed stages."
        if not result and state.get("checkpoint") else None,
        "knowledge": [store.read(path) for path in sorted(store.paths)
                      if path.startswith(f"{project_root}/knowledge/") and path.endswith(".json")],
        "next_action": ACTIONS.get(state["status"], "review next_task; preserve the closed run"),
        "next_task": state.get("next_task"),
    }
