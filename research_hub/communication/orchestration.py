"""Observe one research snapshot and identify handoffs without authoring research."""

from ..contracts import identifier
from ..state import TERMINAL, task_path
from .core import published_run, review_receipt


def observe(store, project, policy):
    identifier(project)
    prefix = f"research_hub/projects/{project}/tasks/"
    states = {path: store.read(path) for path in sorted(store.paths)
              if path.startswith(prefix) and path.endswith("/state.json")}
    requests = {}
    for path in sorted(store.paths):
        if path.startswith("research_hub/requests/") and path.endswith("/request.json"):
            request = store.read(path)
            if request["project_id"] == project and request["kind"] == "review":
                requests[(request["task_id"], request["run_id"])] = request
    result = {"head": store.head, "project_id": project, "automatic_runs_enabled": policy["automatic_runs_enabled"],
              "items": []}
    for path, state in states.items():
        task = path[len(prefix):].split("/")[0]
        status = state["status"]
        row = {"task_id": task, "status": status}
        if status == "PENDING":
            row["action"] = "TASK_AVAILABLE"
        elif status == "UNDER_REVIEW":
            run = state["run_id"]
            request = requests.get((task, run))
            if request:
                receipt = review_receipt(store, request)
                row.update(request_id=request["request_id"], **receipt)
                if receipt["request_status"] == "SCHEMA_VALIDATED":
                    row["action"] = "REVIEW_PUBLISHED"
                else:
                    row["action"] = "RECONCILE_EXISTING_REQUEST"
            else:
                row["evidence_commit_sha"], _ = published_run(store, project, task, run)
                row["action"] = "REVIEW_REQUEST"
        elif status in TERMINAL:
            following = state.get("next_task")
            request = requests.get((task, state["run_id"]), {})
            stopped = (not following or status != "ACCEPTED" or
                       request.get("request_id") in policy["blocked_next_task_requests"])
            if not stopped and following["project_id"] == project:
                next_path = task_path(project, following["task_id"])
                next_state = store.read(f"{next_path}/state.json")
                row.update(action="TASK_AVAILABLE" if next_state and next_state["status"] == "PENDING"
                           else "FOLLOW_UP_REGISTERED" if next_state else "NEXT_TASK_REQUEST",
                           next_task=following)
            else:
                row["action"] = "CLOSED" if stopped else "CROSS_PROJECT_AUTHORIZATION_REQUIRED"
        if "action" in row:
            result["items"].append(row)
    return result
