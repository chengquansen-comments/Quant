"""Persistent, read-only GitHub observer and native notification outbox."""

import argparse
import os
import re
import sqlite3
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID

from ..contracts import decode, document, epoch, identifier
from ..evidence import sha
from ..gitstore import Snapshot, git
from ..handoff import reconcile
from ..operations import reservation_deadline
from ..state import validate_new_task
from .core import published_run
from .ledger import Ledger

INBOX = "research_hub/inbox/"
INFLIGHT = ("SENDING", "ACCEPTED", "DELIVERED")
TERMINAL = ("CONSUMED", "EXPIRED", "EXHAUSTED")


def routes(config):
    if config.get("version") != "1.0" or type(config.get("enabled")) is not bool:
        raise ValueError("invalid watcher version or global switch")
    targets = set()
    for project, route in config["projects"].items():
        identifier(project)
        if not re.fullmatch(r"[A-Za-z0-9][\w.-]*/[A-Za-z0-9][\w.-]*", route["repository"], re.ASCII):
            raise ValueError("repository must be a GitHub owner/name")
        if not re.fullmatch(r"research/[a-z0-9][a-z0-9-]{0,79}", route["branch"]):
            raise ValueError("use a registered research branch")
        planning, execution = (route[key] for key in ("planning_conversation", "execution_conversation"))
        if (str(UUID(planning)) != planning or str(UUID(execution)) != execution
                or planning == execution or execution in targets):
            raise ValueError("conversation IDs must be canonical and Execution routes unique")
        targets.add(execution)
        if route.get("planning_platform", "chatgpt") not in ("chatgpt", "codex"):
            raise ValueError("invalid Planning platform")
        identifier(route.get("planning_author", "chatgpt-planning"))
        if type(route.get("enabled", False)) is not bool:
            raise ValueError("project enabled must be boolean")
        for key, default, min_value, max_value in (
            ("max_tasks", 0, 0, 10000), ("max_notifications", 0, 0, 10000),
            ("max_attempts", 2, 1, 5), ("retry_seconds", 300, 30, 3600),
            ("ack_timeout_seconds", 1800, 60, 86400),
        ):
            value = route.get(key, default)
            if type(value) is not int or not min_value <= value <= max_value:
                raise ValueError(f"invalid {key}")
    return config


def route_key(route):
    return sha(document({
        "repository": route["repository"].lower(), "branch": route["branch"],
        "planning": route["planning_conversation"], "execution": route["execution_conversation"],
        "planning_platform": route.get("planning_platform", "chatgpt"),
        "planning_author": route.get("planning_author", "chatgpt-planning"),
    }))


@contextmanager
def remote_snapshot(ledger, route):
    url = f"https://github.com/{route['repository']}.git"
    try:
        checkout_url = git("remote", "get-url", "origin").decode().strip()
    except ValueError:
        checkout_url = None
    if checkout_url in (url, url.removesuffix(".git")):
        yield Snapshot("origin", route["branch"])
        return
    directory = ledger.path.parent / "github.git"
    directory.mkdir(exist_ok=True)
    previous = Path.cwd()
    os.chdir(directory)
    try:
        # Serialize first-time cache setup across desktop runs. Snapshot reads are independent.
        with ledger.lock():
            if not Path("HEAD").is_file():
                git("init", "--bare", ".")
            remote_names = git("remote").decode().splitlines()
            if "origin" not in remote_names:
                git("remote", "add", "origin", url)
                git("config", "remote.origin.promisor", "true")
                git("config", "remote.origin.partialclonefilter", "blob:none")
            if git("remote", "get-url", "origin").decode().strip() != url:
                raise ValueError("GitHub cache belongs to a different repository")
        yield Snapshot("origin", route["branch"])
    finally:
        os.chdir(previous)


def formal(store, project, route, path, artifact):
    author = route.get("planning_author", "chatgpt-planning")
    actor_field = "reviewer" if "review_id" in artifact else "author"
    kind = "review" if actor_field == "reviewer" else "task"
    if artifact[actor_field] != author:
        raise ValueError(f"{path} has an unregistered Planning author")
    run = artifact.get("run_id") if kind == "review" else None
    task, version = artifact["task_id"], artifact["task_version"]
    evidence = published_run(store, project, task, run)[0] if run else None
    result = reconcile(store, kind, project, task, version, path, author, run, evidence_commit=evidence)
    return kind, task, version, run, evidence, result


def planning_reservations(store, project, paths):
    reservations = {}
    for request_path in sorted(store.paths):
        if not re.fullmatch(r"research_hub/requests/[a-z0-9][a-z0-9._-]*/request\.json", request_path):
            continue
        request = store.read(request_path)
        if request.get("project_id") != project or request.get("artifact") not in paths:
            continue
        if request["request_id"] != request_path.split("/")[-2]:
            raise ValueError("Planning request ID differs from its reservation path")
        path = request["artifact"]
        if path in reservations:
            raise ValueError("multiple Planning reservations match one GitHub artifact")
        reservations[path] = request
    return reservations


def matching_reservation(project, route, path, artifact, kind, reservation):
    foreground = {
        "project_id": project, "kind": kind, "task_id": artifact["task_id"],
        "task_version": artifact["task_version"], "run_id": artifact.get("run_id") if kind == "review" else None,
        "actor": route.get("planning_author", "chatgpt-planning"),
        "thread_id": route["planning_conversation"], "artifact": path,
    }
    return reservation and all(reservation.get(key) == value for key, value in foreground.items())


def notice(store, project, route, path, artifact, now, reservation=None):
    kind, task, version, run, evidence, result = formal(store, project, route, path, artifact)
    if result["request_status"] == "CONSUMED" or (kind == "task" and epoch(artifact["expires_at"]) <= now):
        return None
    if kind == "task":
        validate_new_task(store, artifact, now)
    commit = result["source"]["commit"]
    identity = [project, route["repository"].lower(), route["branch"], path, commit]
    if matching_reservation(project, route, path, artifact, kind, reservation):
        request = identifier(reservation["request_id"])
        foreground_until = reservation_deadline(store, reservation)
    else:
        request = f"qcl-{sha(document(identity))}"
        foreground_until = None
    url = f"https://github.com/{route['repository']}/blob/{commit}/{path}"
    prefix = (f"Quant Communication Layer v1.0\nrequest_id={request}\n"
              f"project_id={project}\nrepository={route['repository']}\nbranch={route['branch']}\n"
              f"task_id={task}\ntask_version={version}\nartifact_commit={commit}\nartifact={url}")
    if kind == "review":
        details = (f"run_id={run}\nevidence_commit_sha={evidence}\n"
                   "核对原始 Review 后按此项目既有 Research Hub 流程幂等入账。"
                   "后续只按已授权的项目流程处理，next_task 为 null 时结束。")
    else:
        details = ("按此项目既有 Research Hub 流程核对、幂等登记和领取 Task。"
                   "只执行 Task 及当前项目授权范围内的工作，审阅交接沿用现有 Planning 通路。")
    return {
        "request_id": request, "kind": kind, "path": path, "commit": commit,
        "foreground_until": foreground_until,
        "expires": epoch(artifact["expires_at"]) if kind == "task" else None,
        "prompt": f"{prefix}\n{details}\n核对后请在回复中单独给出一行 ACK {request}。",
    }


class Watch:
    def __init__(self, ledger, route):
        self.ledger, self.route = ledger, route
        self.key = route_key(route)
        with ledger.lock() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS watch_cursor (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1), route TEXT NOT NULL, head TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS watch_outbox (
                request TEXT PRIMARY KEY, path TEXT NOT NULL UNIQUE, envelope BLOB NOT NULL,
                state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, allowed_at INTEGER NOT NULL DEFAULT 0,
                sender TEXT, sent_at INTEGER, accepted_at INTEGER, accepted_target TEXT,
                delivered_turn TEXT, delivered_at INTEGER,
                ack_id TEXT, ack_at INTEGER,
                consumption_commit TEXT, consumed_at INTEGER, last_error TEXT)""")
            db.execute("""CREATE TABLE IF NOT EXISTS watch_capability (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1), status TEXT NOT NULL, observed_at INTEGER NOT NULL)""")

    def cursor(self, db):
        row = db.execute("SELECT route, head FROM watch_cursor WHERE singleton=1").fetchone()
        if row and row[0] != self.key:
            raise ValueError("route differs from the persisted project binding")
        return row[1] if row else None

    @staticmethod
    def paused(db):
        return bool(db.execute("SELECT 1 FROM control WHERE key='paused' AND value=1").fetchone())

    def report(self, now, request=None):
        with self.ledger.lock() as db:
            db.row_factory = sqlite3.Row
            capability = db.execute("SELECT status, observed_at FROM watch_capability").fetchone()
            if request:
                rows = [dict(row) for row in db.execute("SELECT * FROM watch_outbox WHERE request=?", (request,))]
            else:
                rows = [dict(row) for row in db.execute("""
                    SELECT * FROM watch_outbox WHERE
                        state IN ('SENDING','ACCEPTED','DELIVERED','QUEUED','RETRY_WAIT')
                        OR (state='CONSUMED' AND sender IS NOT NULL AND ack_id IS NULL AND consumed_at>?)
                    ORDER BY CASE WHEN state IN ('SENDING','ACCEPTED','DELIVERED') THEN 0
                                  WHEN state='CONSUMED' THEN 1
                                  WHEN json_extract(CAST(envelope AS TEXT), '$.kind')='review' THEN 2
                                  ELSE 3 END, allowed_at, rowid LIMIT 50""",
                    (now - 86400,))]
            counts = dict(db.execute("SELECT state, count(*) FROM watch_outbox GROUP BY state"))
            paused, head = self.paused(db), self.cursor(db)
        for row in rows:
            row["envelope"] = decode(row["envelope"])
            row["overdue"] = bool(row["sent_at"] and row["state"] in INFLIGHT and
                                  now - row["sent_at"] >= self.route.get("ack_timeout_seconds", 1800))
        return {"head": head, "paused": paused, "capability": dict(capability) if capability else None,
                "counts": counts, "outbox": rows}

    def scan(self, store, now):
        with self.ledger.lock() as db:
            head = self.cursor(db)
            if head is None:
                db.execute("INSERT INTO watch_cursor VALUES (1, ?, ?)", (self.key, store.head))
                return "BASELINED"
            if head == store.head:
                return "SCANNED"
            pending = db.execute("SELECT request, path, envelope FROM watch_outbox WHERE state != 'CONSUMED'").fetchall()
        git("merge-base", "--is-ancestor", head, store.head)
        changed = git("diff", "--name-only", "--diff-filter=A", head, store.head, "--", INBOX).decode().splitlines()
        project = self.ledger.project
        items = []
        reservations = planning_reservations(store, project, set(changed)) if changed else {}
        for path in changed:
            if not re.fullmatch(r"research_hub/inbox/[a-z0-9][a-z0-9._-]*\.json", path):
                continue
            artifact = store.read(path)
            if artifact.get("project_id") == project:
                item = notice(store, project, self.route, path, artifact, now, reservations.get(path))
                if item:
                    items.append(item)
        consumed = []
        for request, path, raw in pending:
            artifact = store.read(path)
            if not artifact or artifact["project_id"] != project:
                raise ValueError("a queued GitHub artifact disappeared or changed projects")
            _, _, _, _, _, result = formal(store, project, self.route, path, artifact)
            if result["source"]["commit"] != decode(raw)["commit"]:
                raise ValueError("queued artifact differs from the original commit")
            if result["request_status"] == "CONSUMED":
                consumed.append((result["consumption_commit"], now, request))
        with self.ledger.lock() as db:
            if self.cursor(db) != head:
                return "CURSOR_ADVANCED"
            db.executemany("""INSERT OR IGNORE INTO watch_outbox (request, path, envelope, state)
                              VALUES (?, ?, ?, 'QUEUED')""",
                           [(item["request_id"], item["path"], document(item)) for item in items])
            db.executemany("""UPDATE watch_outbox SET state='CONSUMED', consumption_commit=?, consumed_at=?
                              WHERE request=? AND state!='CONSUMED'""", consumed)
            db.execute("UPDATE watch_cursor SET head=? WHERE singleton=1", (store.head,))
        return "SCANNED"

    def reserve(self, request, sender, now, expected_head=None, *, store=None):
        if str(UUID(sender)) != sender or sender in (self.route["planning_conversation"],
                                                      self.route["execution_conversation"]):
            raise ValueError("a separate native scheduling thread must send the notice")
        with self.ledger.lock() as db:
            head = self.cursor(db)
            if expected_head is not None and head != expected_head:
                return "CURSOR_ADVANCED"
            if self.paused(db):
                return "PAUSED"
            cap = db.execute("SELECT status, observed_at FROM watch_capability").fetchone()
            if not cap or cap[0] != "AVAILABLE" or not 0 <= now - cap[1] <= 120:
                return "CAPABILITY_REQUIRED"
            row = db.execute("SELECT state, attempts, allowed_at, envelope FROM watch_outbox WHERE request=?",
                             (request,)).fetchone()
            if not row:
                return "UNKNOWN_REQUEST"
            state, attempts, allowed_at, raw = row
            if state not in ("QUEUED", "RETRY_WAIT"):
                return state
            envelope = decode(raw)
            foreground_until = envelope.get("foreground_until")
            if "foreground_until" not in envelope and store is not None:
                # Preserve the ID of a queued notice created before foreground ownership existed.
                path, project = envelope["path"], self.ledger.project
                reservation = planning_reservations(store, project, {path}).get(path)
                if matching_reservation(project, self.route, path, store.read(path), envelope["kind"], reservation):
                    foreground_until = reservation_deadline(store, reservation)
            if foreground_until is not None and now < foreground_until:
                return "FOREGROUND_WAIT"
            if now < allowed_at:
                return "RETRY_WAIT"
            if db.execute("SELECT 1 FROM watch_outbox WHERE state IN ('SENDING','ACCEPTED','DELIVERED')").fetchone():
                return "INFLIGHT"
            expires = envelope["expires"]
            if expires is not None and now >= expires:
                db.execute("UPDATE watch_outbox SET state='EXPIRED' WHERE request=?", (request,))
                return "EXPIRED"
            budget_used, task_count = db.execute("""
                SELECT count(*), coalesce(sum(json_extract(CAST(envelope AS TEXT), '$.kind')='task'), 0)
                FROM watch_outbox WHERE attempts>0""").fetchone()
            if attempts >= self.route.get("max_attempts", 2):
                db.execute("UPDATE watch_outbox SET state='EXHAUSTED' WHERE request=?", (request,))
                return "EXHAUSTED"
            if not attempts and (budget_used >= self.route.get("max_notifications", 0)
                                 or envelope["kind"] == "task" and task_count >= self.route.get("max_tasks", 0)):
                return "BUDGET_EXHAUSTED"
            db.execute("""UPDATE watch_outbox SET state='SENDING', attempts=attempts+1, sender=?,
                          sent_at=?, last_error=NULL WHERE request=?""", (sender, now, request))
            return "SEND_ONCE"

    def capability(self, status, now):
        with self.ledger.lock() as db:
            self.cursor(db)
            db.execute("INSERT OR REPLACE INTO watch_capability VALUES (1, ?, ?)", (status, now))

    def event(self, event, now):
        request, sender, kind = (event[k] for k in ("request", "sender", "event"))
        with self.ledger.lock() as db:
            self.cursor(db)
            row = db.execute("""SELECT state, sender, attempts, delivered_turn FROM watch_outbox
                                WHERE request=?""", (request,)).fetchone()
            if not row or row[1] != sender:
                raise ValueError("receipt sender differs from the reserved native thread")
            state, _, attempts, turn = row
            if kind == "accepted":
                if event["target"] != self.route["execution_conversation"]:
                    raise ValueError("native acceptance targets a different conversation")
                db.execute("""UPDATE watch_outbox SET state=CASE WHEN state='SENDING' THEN 'ACCEPTED' ELSE state END,
                              accepted_at=coalesce(accepted_at, ?), accepted_target=? WHERE request=?""",
                           (now, event["target"], request))
            elif kind in ("delivery", "ack"):
                reference = identifier(event["turn"])
                if turn and turn != reference:
                    raise ValueError("receipt turn differs from persisted delivery")
                if kind == "delivery":
                    db.execute("""UPDATE watch_outbox SET
                                  state=CASE WHEN state IN ('SENDING','ACCEPTED') THEN 'DELIVERED' ELSE state END,
                                  delivered_turn=?, delivered_at=coalesce(delivered_at, ?) WHERE request=?""",
                               (reference, now, request))
                elif turn == reference:
                    db.execute("""UPDATE watch_outbox SET state=CASE WHEN state='DELIVERED' THEN 'ACKNOWLEDGED' ELSE state END,
                                  ack_id=coalesce(ack_id, ?), ack_at=coalesce(ack_at, ?) WHERE request=?""",
                               (identifier(event["reply"]), now, request))
                else:
                    raise ValueError("ACK requires the verified delivery turn")
            elif kind == "unsent" and state == "SENDING":
                delay = self.route.get("retry_seconds", 300) * 2 ** (attempts - 1)
                db.execute("""UPDATE watch_outbox SET state='RETRY_WAIT', allowed_at=?, last_error='PRE_SEND_BUSY'
                              WHERE request=?""", (now + delay, request))
            elif kind == "uncertain" and state == "SENDING":
                db.execute("UPDATE watch_outbox SET last_error='SEND_UNCERTAIN' WHERE request=?", (request,))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("watch_routes.json"))
    parser.add_argument("--state-dir", type=Path, required=True)
    parser.add_argument("command", choices=("scan", "reserve", "event", "capability", "pause", "resume", "status"))
    parser.add_argument("payload", nargs="?", default="7b7d")
    args = parser.parse_args()
    data = decode(bytes.fromhex(args.payload))
    config = routes(decode(args.config.read_bytes()))
    now = int(time.time())
    state_dir = args.state_dir.resolve()
    output = {}
    for project, route in config["projects"].items():
        if data.get("project") not in (None, project):
            continue
        enabled = config["enabled"] and route.get("enabled", False)
        if args.command in ("scan", "reserve") and not enabled:
            output[project] = {"status": "DISABLED"}
            continue
        try:
            ledger = Ledger(state_dir, project)
            watch = Watch(ledger, route)
            if args.command in ("pause", "resume"):
                ledger.pause(args.command == "pause")
            elif args.command == "event":
                watch.event(data, now)
            elif args.command == "capability":
                if data["status"] not in ("AVAILABLE", "UNAVAILABLE"):
                    raise ValueError("invalid native capability")
                watch.capability(data["status"], now)
            if args.command in ("scan", "reserve"):
                with remote_snapshot(ledger, route) as store:
                    status = watch.scan(store, now)
                    if args.command == "reserve" and status == "SCANNED":
                        status = watch.reserve(data["request"], data["sender"], int(time.time()), store.head, store=store)
                if args.command == "reserve":
                    output[project] = {"status": status}
                    continue
            else:
                status = "OK"
            output[project] = {"status": status, "route": route,
                               **watch.report(now, data.get("request") if args.command == "status" else None)}
        except (KeyError, ValueError, OSError, subprocess.TimeoutExpired, sqlite3.Error) as error:
            output[project] = {"status": "BLOCKED", "error": str(error)}
    if not output:
        raise ValueError("unknown project")
    return output


if __name__ == "__main__":
    print(document(main()).decode(), end="")
