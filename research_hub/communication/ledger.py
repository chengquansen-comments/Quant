"""Store private, project-scoped communication receipts outside the Git worktree."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from ..contracts import decode, document, epoch, identifier
from ..evidence import sha

TRANSITIONS = {
    "SENDING": {"QUEUED", "RETRY_WAIT"},
    "DELIVERED": {"SENDING"},
    "ACKNOWLEDGED": {"DELIVERED"},
    "PROCESSING": {"ACKNOWLEDGED"},
    "ARTIFACT_COMMITTED": {"SENDING", "DELIVERED", "ACKNOWLEDGED", "PROCESSING",
                           "RETRY_WAIT", "BLOCKED", "EXPIRED", "CANCELLED", "DEAD_LETTER", "QUEUED"},
    "ARTIFACT_VERIFIED": {"ARTIFACT_COMMITTED"},
    "CONSUMED": {"ARTIFACT_VERIFIED"},
    "RETRY_WAIT": {"SENDING"},
    "BLOCKED": {"QUEUED", "SENDING", "DELIVERED", "ACKNOWLEDGED", "PROCESSING", "RETRY_WAIT"},
    "EXPIRED": {"QUEUED", "RETRY_WAIT"},
    "CANCELLED": {"QUEUED", "RETRY_WAIT", "BLOCKED"},
    "DEAD_LETTER": {"RETRY_WAIT", "BLOCKED"},
}


class Ledger:
    def __init__(self, root, project):
        self.project = identifier(project)
        path = Path(root) / self.project
        path.mkdir(parents=True, exist_ok=True)
        self.path = path / "communication.sqlite3"
        with self.lock() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS messages (
                request TEXT PRIMARY KEY, hash TEXT NOT NULL, envelope BLOB NOT NULL,
                artifact TEXT UNIQUE, state TEXT NOT NULL, attempts INTEGER NOT NULL,
                retry_after INTEGER NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS receipts (
                sequence INTEGER PRIMARY KEY, request TEXT NOT NULL, state TEXT NOT NULL,
                time INTEGER NOT NULL, source TEXT NOT NULL, reference TEXT NOT NULL,
                UNIQUE (request, state, source, reference))""")
            db.execute("""CREATE TABLE IF NOT EXISTS control (
                key TEXT PRIMARY KEY, value INTEGER NOT NULL)""")

    @contextmanager
    def lock(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def queue(self, message):
        if message["project_id"] != self.project:
            raise ValueError("message belongs to another project ledger")
        request = message["request_id"]
        raw = document(message)
        identity = {key: value for key, value in message.items()
                    if key not in ("message_id", "created_at", "expires_at")}
        fingerprint = sha(document(identity))
        artifact = message["expected_artifact_path"] if message["expected_response"] in ("review", "task") else None
        with self.lock() as db:
            found = db.execute("SELECT hash, state FROM messages WHERE request=?", (request,)).fetchone()
            if found:
                if found[0] != fingerprint:
                    raise ValueError("request ID conflicts with the persisted envelope")
                return found[1]
            if artifact and db.execute("SELECT 1 FROM messages WHERE artifact=?", (artifact,)).fetchone():
                raise ValueError("artifact already belongs to a different request ID")
            db.execute("INSERT INTO messages VALUES (?, ?, ?, ?, 'QUEUED', 0, 0)",
                       (request, fingerprint, raw, artifact))
            return "QUEUED"

    def pause(self, paused):
        with self.lock() as db:
            db.execute("INSERT OR REPLACE INTO control VALUES ('paused', ?)", (int(paused),))

    def state(self, request):
        with self.lock() as db:
            row = self._row(db, request)
            records = db.execute("""SELECT state, time, source, reference FROM receipts
                                  WHERE request=? ORDER BY sequence""", (request,)).fetchall()
        return {"request_id": request, "state": row[0], "attempts": row[1],
                "retry_after": row[2], "message": decode(row[3]),
                "receipts": [dict(zip(("state", "time", "source", "reference"), record))
                             for record in records]}

    @staticmethod
    def _row(db, request):
        row = db.execute("SELECT state, attempts, retry_after, envelope FROM messages WHERE request=?",
                         (request,)).fetchone()
        if not row:
            raise ValueError("request has no local ledger entry")
        return row

    def begin_send(self, request, now, target_state, capability_state, policy):
        with self.lock() as db:
            current, attempts, retry_after, raw = self._row(db, request)
            if db.execute("SELECT 1 FROM control WHERE key='paused' AND value=1").fetchone():
                return "PAUSED"
            if current not in TRANSITIONS["SENDING"]:
                return current
            if now >= epoch(decode(raw)["expires_at"]):
                db.execute("UPDATE messages SET state='EXPIRED' WHERE request=?", (request,))
                return "EXPIRED"
            if target_state != "idle":
                return "TARGET_BUSY_OR_UNVERIFIED"
            if capability_state == "PERMISSION_PENDING":
                return "PERMISSION_PENDING"
            if capability_state != "VERIFIED":
                return "CAPABILITY_BLOCKED"
            if attempts >= policy["max_send_attempts"]:
                db.execute("UPDATE messages SET state='DEAD_LETTER' WHERE request=?", (request,))
                return "DEAD_LETTER"
            if now < retry_after:
                return "RETRY_WAIT"
            db.execute("UPDATE messages SET state='SENDING', attempts=attempts+1 WHERE request=?", (request,))
            return "SEND_ONCE"

    def record(self, request, state, now, source, reference, *, retry_base=60):
        # Receipts carry identifiers only. Transcripts and credentials stay in their source systems.
        identifier(source)
        identifier(reference)
        with self.lock() as db:
            previous, attempts, _, _ = self._row(db, request)
            duplicate = db.execute("""SELECT 1 FROM receipts WHERE request=? AND state=? AND
                                    source=? AND reference=?""", (request, state, source, reference)).fetchone()
            if duplicate:
                return previous
            if previous not in TRANSITIONS.get(state, set()):
                raise ValueError(f"invalid receipt from {previous} to {state}")
            if state == "RETRY_WAIT" and source != "confirmed-not-delivered":
                raise ValueError("an uncertain send needs reconciliation before retry")
            if state in ("ARTIFACT_COMMITTED", "ARTIFACT_VERIFIED", "CONSUMED") and source != "github":
                raise ValueError("formal receipt requires GitHub verification")
            db.execute("INSERT INTO receipts (request,state,time,source,reference) VALUES (?, ?, ?, ?, ?)",
                       (request, state, now, source, reference))
            delay = retry_base * 2 ** (attempts - 1) if state == "RETRY_WAIT" else 0
            db.execute("UPDATE messages SET state=?, retry_after=? WHERE request=?",
                       (state, now + delay if delay else 0, request))
            return state
