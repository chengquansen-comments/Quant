import os
import tempfile
import time
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from research_hub.contracts import FILES, VERSION, document
from research_hub.gitstore import Snapshot, git
from research_hub.state import register, submit, move

BRANCH = "research/test-hub"
REF = "refs/heads/" + BRANCH
PROJECT = "pilot"
SOURCE = "https://github.com/chengquansen-comments/Quant/blob/" + "a" * 40 + "/evidence.md"


class GitCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(temp.name)
        git("init", "--quiet")
        git("config", "user.name", "Hub Test")
        git("config", "user.email", "hub@example.invalid")
        git("init", "--bare", "remote")
        git("remote", "add", "origin", "./remote")
        git("commit", "--allow-empty", "--message", "base")
        git("push", "origin", f"HEAD:{REF}")
        self.task = {
            "protocol_version": VERSION, "project_id": PROJECT, "task_id": "task",
            "task_version": "v1", "objective_version": "v1", "dependency": [],
            "source_refs": [SOURCE], "author": "planning", "hypothesis": "H",
            "experiments": [{"experiment_id": "e1", "method": "Compare"}],
            "primary_metric": "Difference", "baseline": "Baseline",
            "acceptance_criteria": ["Reproduce"], "stop_condition": "Mismatch",
            "deliverables": list(FILES), "lease_seconds": 30, "max_attempts": 2,
            "expires_at": datetime.fromtimestamp(time.time() + 3600, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        self.objective = {
            "protocol_version": VERSION, "project_id": PROJECT, "objective_version": "v1",
            "objective_id": "o1", "title": "Pilot", "goal": "G", "hypotheses": ["H"],
            "roadmap": ["First"], "dependency": [], "evidence_refs": [SOURCE], "author": "planning",
        }
        register(self.snapshot(), "objective", self.objective)
        submit(self.snapshot(), self.task, "receiver")

    def snapshot(self):
        return Snapshot("origin", BRANCH)

    def action(self, action, rev, *, store=None, op=None, actor="worker", lease=None,
               payload=None, files=None, task="task", version="v1"):
        args = SimpleNamespace(project=PROJECT, task=task, version=version, rev=rev,
                               actor=actor, action=action, op=op or f"{action}-{rev}", lease=lease)
        return move(store or self.snapshot(), args, payload, files)

    def running(self):
        first = self.action("claim", 0)
        lease = first["state"]["lease"]
        return self.action("start", 1, lease=lease), lease

    def files(self):
        manifest = {
            "sources": [{"ref": SOURCE, "sha256": "a" * 64, "scope": "frozen"}],
            "data_window": "year", "assets": ["BTC"], "visibility": "archive",
        }
        result = {
            "protocol_version": VERSION, "project_id": PROJECT, "task_id": "task",
            "task_version": "v1", "run_id": "r1", "code_commit": self.snapshot().head,
            "data_manifest": manifest, "experiment_results": [
                {"experiment_id": "e1", "outcome": "checked", "metrics": {"g": 1}},
            ],
            "baseline_results": ["zero"], "failed_experiments": [],
            "robustness_results": [], "limitations": ["archived"],
            "evidence_refs": [SOURCE], "reproduction_command": "python -m report",
        }
        files = {name: b"Evidence document\n" for name in FILES}
        files.update({"protocol.json": document(self.task), "data_manifest.json": document(manifest),
                      "results.json": document(result), "evidence.csv": b"stat,value\nchange,-0.12\n"})
        return files

    def review(self, head):
        return {
            "protocol_version": VERSION, "project_id": PROJECT, "review_id": "independent-1",
            "reviewer": "planner", "task_id": "task", "task_version": "v1", "run_id": "r1",
            "evidence_refs": ["https://github.com/chengquansen-comments/Quant/blob/"
                              f"{head}/research_hub/projects/pilot/tasks/task/runs/r1/results.json"],
            "verdict": "ACCEPTED", "findings": ["Reproduced"], "blockers": [], "next_task": None,
        }
