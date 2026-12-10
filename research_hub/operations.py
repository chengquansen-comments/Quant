"""Reserve a single Planning handoff, then consume its verified receipt."""
import argparse
import time
from uuid import UUID

from .contracts import document, identifier
from .gitstore import ROOT, Snapshot
from .handoff import reconcile
from .m2a import BRANCH

POLICY = f"{ROOT}/dispatch-policy.json"


def policy(store):
    result = store.read(POLICY)
    if not result:
        # Cooperative dispatch requires an explicit project in the runtime policy.
        raise ValueError("dispatch policy is absent")
    return result


def probe(store, request, consume=False):
    return reconcile(store, request["kind"], request["project_id"], request["task_id"],
                     request["task_version"], request["artifact"], request["actor"],
                     request.get("run_id"), consume)


def guard(store, project):
    limits = policy(store)
    settings = limits["projects"].get(project)
    if limits["paused"] or not settings or settings["paused"]:
        raise ValueError("dispatch paused or project not enabled")
    return limits, settings


def reserve(store, payload):
    request_id = identifier(payload["request_id"])
    if str(UUID(payload["thread_id"])) != payload["thread_id"]:
        raise ValueError("stable Planning conversation UUID required")
    frozen_path = f"{ROOT}/requests/{request_id}/request.json"
    found = store.read(frozen_path)
    if found:
        identity = {key: value for key, value in payload.items() if key not in ("requested_at", "deadline")}
        if any(found[key] != value for key, value in identity.items()):
            raise ValueError("request ID already bound to another handoff")
        return {"head": store.head, "request_status": "EXISTING_RESERVATION", "request": found}
    limits, settings = guard(store, payload["project_id"])
    if payload["deadline"] - payload["requested_at"] > limits["max_wait_seconds"]:
        raise ValueError("wait exceeds operating limit")
    current = probe(store, payload)
    if current["request_status"] != "WAITING_FOR_ARTIFACT":
        return current
    active = 0
    project_count = 0
    for path in store.paths:
        if path.startswith(f"{ROOT}/requests/") and path.endswith("/request.json"):
            prior = store.read(path)
            if prior["artifact"] == payload["artifact"]:
                raise ValueError("artifact already has a reserved request; reconcile the existing ID")
            if prior["project_id"] == payload["project_id"]:
                project_count += 1
            if prior["deadline"] > payload["requested_at"] and prior["artifact"] not in store.paths:
                active += 1
    if active >= limits["max_inflight"] or project_count >= settings["request_budget"]:
        raise ValueError("dispatch concurrency or request budget exhausted")
    head = store.publish({frozen_path: document(payload)}, f"research hub: reserve Planning handoff {request_id}")
    return {"head": head, "request_status": "RESERVED_SEND_ONCE", "request": payload}


def await_receipt(request_id, interval, checks):
    started = time.time()
    path = f"{ROOT}/requests/{identifier(request_id)}/request.json"
    probes = []
    for attempt in range(checks):
        store = Snapshot("origin", BRANCH)
        request = store.read(path)
        if not request:
            raise ValueError("request has no persisted reservation")
        limits, _ = guard(store, request["project_id"])
        if interval < limits["min_check_interval_seconds"] or checks > limits["max_checks_per_wait"]:
            raise ValueError("wait cadence exceeds operating limit")
        now = int(time.time())
        if now > request["deadline"]:
            break
        result = probe(store, request, consume=True)
        probes.append({"at": now, "state": result["request_status"]})
        if result["request_status"] == "CONSUMED":
            return {**result, "probes": probes, "consumer_started_at": started}
        if attempt + 1 < checks:
            wait = min(interval, request["deadline"] - time.time())
            if wait <= 0:
                break
            time.sleep(wait)
    return {"request_status": "AWAITING_MANUAL_OR_LATE_RECEIPT",
            "request_id": request_id, "probes": probes, "consumer_started_at": started}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    plan = sub.add_parser("reserve")
    for arg in ("request_id", "kind", "project_id", "task_id", "task_version", "artifact", "thread_id"):
        plan.add_argument(arg)
    plan.add_argument("--run-id")
    plan.add_argument("--actor", default="chatgpt-planning")
    plan.add_argument("--wait", type=int, default=180)
    wait = sub.add_parser("await")
    wait.add_argument("request_id")
    wait.add_argument("--interval", type=int, default=35)
    wait.add_argument("--checks", type=int, default=4)
    args = vars(parser.parse_args())
    command = args.pop("command")
    if command == "reserve":
        duration = args.pop("wait")
        if args["kind"] not in ("task", "review") or duration <= 0:
            raise ValueError("request requires a Task/Review and positive deadline")
        args["requested_at"] = int(time.time())
        args["deadline"] = args["requested_at"] + duration
        result = reserve(Snapshot("origin", BRANCH), args)
    else:
        if args["checks"] < 1:
            raise ValueError("positive check budget required")
        result = await_receipt(**args)
    print(document(result).decode(), end="")


if __name__ == "__main__":
    main()
