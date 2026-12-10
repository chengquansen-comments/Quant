"""Research Hub CLI. All writes target the isolated Git research branch."""
import argparse
import csv
import subprocess
import sys
import time
from pathlib import Path

from .contracts import FILES, SCHEMAS, decode, document, epoch, identifier, validate
from .evidence import LIMIT, screen
from .gitstore import ROOT, Snapshot, git
from .state import lease_live, move, read_run, register, submit, task_path

ACTIONS = (
    "claim", "start", "heartbeat", "checkpoint", "fail", "expire", "cancel",
    "publish", "open-review", "review",
)


def input_doc(store, name):
    if name.startswith("@"):
        path = name[1:]
        if not path.startswith(f"{ROOT}/inbox/") or path not in store.paths or not path.endswith(".json"):
            raise ValueError("use an existing JSON document under research_hub/inbox")
        raw = store.raw(path)
        commit = git("log", "-1", "--format=%H", store.head, "--", path).decode().strip()
        source = {"commit": commit, "path": path}
    else:
        raw = Path(name).read_bytes()
        source = None
    screen("protocol document", raw)
    return decode(raw), source


def observer(store, since, keyword=None):
    changed = None
    if since:
        if len(since) != 40:
            raise ValueError("briefing cursor must be a full commit SHA")
        from .contracts import SHA
        import re
        if not re.fullmatch(SHA["pattern"], since):
            raise ValueError("invalid briefing cursor")
        store.fetch(since)
        git("merge-base", "--is-ancestor", since, store.head)
        changed = set(git("diff", "--name-only", since, store.head, "--", ROOT).decode().splitlines())
    now = int(time.time())
    tasks, objectives, knowledge = [], [], []
    for path in sorted(store.paths):
        if not path.startswith(f"{ROOT}/projects/"):
            continue
        if path.endswith("/state.json"):
            root = path.removesuffix("/state.json")
            task, state = store.read(f"{root}/task.json"), store.read(path)
            dependency_states = {f"{task_path(item['project_id'], item['task_id'])}/state.json"
                                 for item in task["dependency"]}
            if changed is not None and not changed.intersection(dependency_states) and not any(
                name.startswith(root + "/") for name in changed
            ):
                continue
            dependencies = [
                {**item, "status": store.read(f"{task_path(item['project_id'], item['task_id'])}/state.json")["status"]}
                for item in task["dependency"]
            ]
            tasks.append({
                "project_id": task["project_id"], "task_id": task["task_id"],
                "task_version": task["task_version"], "objective_version": task["objective_version"],
                "status": state["status"], "revision": state["revision"], "reason": state.get("reason"),
                "deadline_passed": epoch(task["expires_at"]) <= now,
                "lease_expired": state["status"] in ("CLAIMED", "RUNNING") and not lease_live(state, now),
                "dependencies": dependencies, "run_id": state.get("run_id"),
                "run_path": f"{root}/runs/{state['run_id']}" if state.get("run_id") else None,
                "review": f"{root}/reviews/{state['review_id']}.json" if state.get("review_id") else None,
                "next_task": state.get("next_task"),
            })
        elif (changed is None or path in changed) and "/objectives/" in path and path.endswith(".json"):
            objectives.append({"path": path, **store.read(path)})
        elif (changed is None or path in changed) and "/knowledge/" in path and path.endswith(".json"):
            item = {"path": path, **store.read(path)}
            if not keyword or keyword.casefold() in document(item).decode().casefold():
                knowledge.append(item)
    inbox = sorted(path for path in store.paths if path.startswith(f"{ROOT}/inbox/") and
                   path.endswith(".json") and (changed is None or path in changed))
    operation_paths = sorted(path for path in store.paths if path.startswith(f"{ROOT}/projects/")
                             and path.endswith("/operations.json"))
    return {
        "head": store.head, "since": since, "projects": store.read(f"{ROOT}/projects.json"),
        "operations": [{"path": path, **store.read(path)} for path in operation_paths
                       if changed is None or path in changed],
        "dispatch_policy": store.read(f"{ROOT}/dispatch-policy.json"),
        "objectives": objectives, "tasks": tasks, "knowledge": knowledge, "inbox_refs": inbox,
        "awaiting_review": [x["task_id"] for x in tasks if x["status"] in ("RESULT_READY", "UNDER_REVIEW")],
        "blockers": [x["task_id"] for x in tasks if x["status"] == "BLOCKED" or
                     any(dep["status"] != "ACCEPTED" for dep in x["dependencies"])],
    }


def local_bundle(directory):
    root = Path(directory).resolve(strict=True)
    files = {}
    for name in FILES:
        path = root / name
        if not path.is_file() or path.is_symlink() or path.stat().st_size > LIMIT:
            raise ValueError(f"missing, linked or oversized evidence: {name}")
        files[name] = path.read_bytes()
    return files


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--remote", default="origin")
    cli.add_argument("--branch", default="research/quant-research-hub-v1")
    commands = cli.add_subparsers(dest="action", required=True)
    for action in ("schema", "validate"):
        sub = commands.add_parser(action)
        sub.add_argument("kind", choices=SCHEMAS)
        if action == "validate":
            sub.add_argument("file")
    for action in ("objective", "knowledge", "submit"):
        sub = commands.add_parser(action)
        sub.add_argument("input")
        if action == "submit":
            sub.add_argument("--actor", required=True)
    for action in (*ACTIONS, "status", "verify"):
        sub = commands.add_parser(action)
        sub.add_argument("project")
        sub.add_argument("task")
        if action in ACTIONS:
            sub.add_argument("--version", required=True)
            sub.add_argument("--actor", required=True, type=identifier)
            sub.add_argument("--rev", required=True, type=int)
            sub.add_argument("--op", required=True, type=identifier)
            sub.add_argument("--lease", required=action in ("start", "heartbeat", "checkpoint", "fail", "publish"))
        if action in ("checkpoint", "fail", "cancel", "publish", "review", "verify"):
            sub.add_argument("input")
    sub = commands.add_parser("recover")
    sub.add_argument("project")
    sub.add_argument("task")
    sub = commands.add_parser("handoff")
    sub.add_argument("kind", choices=("task", "review"))
    sub.add_argument("project")
    sub.add_argument("task")
    sub.add_argument("version")
    sub.add_argument("artifact")
    sub.add_argument("--actor", default="chatgpt-planning")
    sub.add_argument("--run")
    sub.add_argument("--consume", action="store_true")
    sub = commands.add_parser("brief")
    sub.add_argument("--since")
    sub.add_argument("--knowledge")
    return cli


def execute(args):
    action = args.action
    if action == "schema":
        return SCHEMAS[args.kind]
    if action == "validate":
        return validate(args.kind, decode(Path(args.file).read_bytes()))
    store = Snapshot(args.remote, args.branch)
    if action in ("objective", "knowledge", "submit"):
        value, source = input_doc(store, args.input)
        head = (submit(store, value, identifier(args.actor), source) if action == "submit"
                else register(store, action, value))
        return {"head": head}
    if action == "recover":
        from .recovery import recover
        return recover(store, args.project, args.task)
    if action == "handoff":
        from .handoff import reconcile
        return reconcile(store, args.kind, args.project, args.task, args.version,
                         args.artifact, args.actor, args.run, args.consume)
    if action == "brief":
        return observer(store, args.since, args.knowledge)
    root = task_path(args.project, args.task)
    if action == "status":
        state = store.read(f"{root}/state.json")
        if state is None:
            raise ValueError("task is not registered")
        return {"head": store.head, "task": store.read(f"{root}/task.json"), "state": state}
    if action == "verify":
        task = store.read(f"{root}/task.json")
        if task is None:
            raise ValueError("task is not registered")
        return read_run(store, task, args.input)
    if action == "review":
        payload, source = input_doc(store, args.input)
        return move(store, args, payload, source=source)
    if action == "publish":
        return move(store, args, attachments=local_bundle(args.input))
    payload = getattr(args, "input", None)
    if payload:
        screen("transition detail", payload.encode())
    return move(store, args, payload)


def main():
    try:
        sys.stdout.buffer.write(document(execute(parser().parse_args())))
    except (ValueError, OSError, csv.Error, subprocess.TimeoutExpired) as error:
        print(f"research hub: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
