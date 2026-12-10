from common import GitCase, PROJECT, SOURCE
from research_hub.__main__ import observer
from research_hub.contracts import VERSION
from research_hub.gitstore import Conflict
from research_hub.state import register, submit


class ObserverTests(GitCase):
    def test_dependencies_knowledge_and_incremental_briefing(self):
        baseline = self.snapshot().head
        submit(self.snapshot(), {**self.task, "task_id": "follow-up", "hypothesis": "Next",
                                 "dependency": [{"project_id": PROJECT, "task_id": "task", "task_version": "v1"}]},
               "receiver")
        with self.assertRaisesRegex(Conflict, "awaiting acceptance"):
            self.action("claim", 0, task="follow-up")
        register(self.snapshot(), "knowledge", {
            "protocol_version": VERSION, "project_id": PROJECT, "knowledge_id": "counterexample",
            "knowledge_version": "v1", "category": "insufficient_evidence", "claim": "No usable result",
            "sources": [SOURCE], "data_window": "year", "assets": ["BTC"], "experiment_version": "v1",
            "evidence_grade": "E2", "conditions": ["history"], "counterexamples": ["small sample"],
            "dependency": [SOURCE],
        })
        brief = observer(self.snapshot(), baseline, "counterexample")
        self.assertEqual(brief["blockers"], ["follow-up"])
        self.assertEqual(brief["knowledge"][0]["knowledge_id"], "counterexample")
        self.assertEqual(brief["tasks"][0]["dependencies"][0]["status"], "PENDING")
        self.assertEqual(observer(self.snapshot(), brief["head"])["tasks"], [])

    def test_dependency_state_change_is_visible_in_incremental_briefing(self):
        submit(self.snapshot(), {**self.task, "task_id": "follow-up", "hypothesis": "Next",
                                 "dependency": [{"project_id": PROJECT, "task_id": "task", "task_version": "v1"}]},
               "receiver")
        baseline = self.snapshot().head
        self.action("cancel", 0, payload="stop")
        brief = observer(self.snapshot(), baseline)
        dependent = next(task for task in brief["tasks"] if task["task_id"] == "follow-up")
        self.assertEqual(dependent["dependencies"][0]["status"], "STOPPED")
