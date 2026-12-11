"""Reserve a single Planning handoff, then consume its verified receipt."""
import argparse
import subprocess
import time
from uuid import UUID

from .contracts import document, identifier
from .gitstore import ROOT, Snapshot
from .handoff import reconcile

BRANCH = "research/quant-research-hub-v1"

POLICY = f"{ROOT}/dispatch-policy.json"
ACTIVE_WAIT_INTERVAL = 10
ACTIVE_WAIT_CHECKS = 16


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


def reservation_deadline(store, request):
    request_id = identifier(request["request_id"])
    retry = store.read(f"{ROOT}/requests/{request_id}/retry.json")
    recovery = store.read(f"{ROOT}/communication/recoveries/{request_id}.json")
    deadlines = [request["deadline"]]
    deadlines.extend(record["deadline"] for record in (retry, recovery)
                     if record and record["request_id"] == request_id)
    return max(deadlines)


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


def reserve_retry(store, request_id, wait_seconds):
    root = f"{ROOT}/requests/{identifier(request_id)}"
    original = store.read(f"{root}/request.json")
    if not original:
        raise ValueError("request has no persisted reservation")
    limits, _ = guard(store, original["project_id"])
    result = probe(store, original)
    if result["request_status"] != "WAITING_FOR_ARTIFACT":
        return result
    if store.read(f"{root}/retry.json"):
        return {"head": store.head, "request_status": "RETRY_ALREADY_RESERVED"}
    if not 0 < wait_seconds <= limits["max_wait_seconds"]:
        raise ValueError("retry window exceeds operating limit")
    now = int(time.time())
    if now < original["deadline"]:
        raise ValueError("first attempt is still within its reserved deadline")
    record = {"request_id": request_id, "attempt": 2, "reserved_at": now,
              "deadline": now + wait_seconds, "observed_idle": True}
    head = store.publish({f"{root}/retry.json": document(record)},
                         f"research hub: reserve single retry {request_id}")
    return {"head": head, "request_status": "RETRY_RESERVED_SEND_ONCE", "retry": record}


def await_receipt(request_id, interval=ACTIVE_WAIT_INTERVAL, checks=ACTIVE_WAIT_CHECKS):
    if interval < 1 or checks < 1:
        raise ValueError("wait interval and check budget must be positive")
    started = time.time()
    path = f"{ROOT}/requests/{identifier(request_id)}/request.json"
    probes = []
    deadline = None
    for attempt in range(checks):
        check_started = time.time()
        if deadline is not None and check_started >= deadline:
            break
        try:
            store = Snapshot("origin", BRANCH)
        except (ValueError, OSError, subprocess.TimeoutExpired):
            probes.append({"at": int(time.time()), "state": "REMOTE_UNAVAILABLE"})
        else:
            request = store.read(path)
            if not request:
                raise ValueError("request has no persisted reservation")
            limits, _ = guard(store, request["project_id"])
            if interval < limits["min_check_interval_seconds"] or checks > limits["max_checks_per_wait"]:
                raise ValueError("wait cadence exceeds operating limit")
            deadline = reservation_deadline(store, request)
            now = time.time()
            if now >= deadline:
                break
            result = probe(store, request, consume=True)
            probes.append({"at": int(now), "state": result["request_status"]})
            if result["request_status"] == "CONSUMED":
                return {**result, "probes": probes, "consumer_started_at": started}
        if attempt + 1 < checks:
            next_check = check_started + interval
            if deadline is not None and next_check >= deadline:
                break
            wait = next_check - time.time()
            if wait > 0:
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
    retry = sub.add_parser("retry-observed-idle")
    retry.add_argument("request_id")
    retry.add_argument("--wait", type=int, default=180)
    wait = sub.add_parser("await")
    wait.add_argument("request_id")
    wait.add_argument("--interval", type=int, default=ACTIVE_WAIT_INTERVAL)
    wait.add_argument("--checks", type=int, default=ACTIVE_WAIT_CHECKS)
    args = vars(parser.parse_args())
    command = args.pop("command")
    if command == "reserve":
        duration = args.pop("wait")
        if args["kind"] not in ("task", "review") or duration <= 0:
            raise ValueError("request requires a Task/Review and positive deadline")
        args["requested_at"] = int(time.time())
        args["deadline"] = args["requested_at"] + duration
        result = reserve(Snapshot("origin", BRANCH), args)
    elif command == "retry-observed-idle":
        result = reserve_retry(Snapshot("origin", BRANCH), args["request_id"], args["wait"])
    else:
        result = await_receipt(**args)
    print(document(result).decode(), end="")


if __name__ == "__main__":
    main()
