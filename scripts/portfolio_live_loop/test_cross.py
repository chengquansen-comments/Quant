"""The release gate must never mistake rehearsal success for production."""
import json
import unittest
from . import run, cross
from .test_checks import sample


class CrossStage(unittest.TestCase):
    def setUp(self):
        self.c = run.contract()
        self.cases = [n for g in self.c["gates"] for n in g["cases"]]
        self.data, self.identity, self.now = sample(self.c)
        self.pass_map = dict.fromkeys(self.cases, "pass")
        self.meta = dict(
            postgres=True,
            recorded=True,
            exit=0,
            browser=dict(desktop=1360, mobile=390, scope="simulated_loopback"),
        )

    def rows(self, exclude=None):
        def line(name, action, message=""):
            return json.dumps(dict(Package=cross.API, Test=name, Action=action, Output=message))

        result = []
        for name in self.cases:
            if name == exclude:
                continue
            result.append(line(name, "output", "RB_ENGINEERING_OK"))
            if name in cross.PG_CASES:
                result.append(line(name, "output", "RB_POSTGRES_OK"))
            if name == "TestPortfolioLiveReadOnlySource":
                result.append(line(name, "output", "VERIFIED_RECORDED_OBSERVATION"))
            result.append(line(name, "pass"))
        result.append(line("", "pass"))
        return "\n".join(result)

    def test_no_starvation_or_approval(self):
        self.data["observations"][0]["ordinary"] = False
        self.data["approval"]["source"] = "CRON"
        evaluated = run.evaluate(
            self.c, self.data, self.pass_map, self.identity, self.now, independent=True
        )
        self.assertEqual(evaluated[1]["reason"], "INCOMPLETE")
        self.assertEqual(evaluated[4]["reason"], "AUTH_SCOPE")
        self.assertEqual(evaluated[3]["status"], "pass")
        self.assertNotEqual(evaluated[6]["status"], "blocked")
        release = run.evaluate(self.c, self.data, self.pass_map, self.identity, self.now)
        self.assertEqual(release[6]["status"], "blocked")
        self.assertFalse(run.make(self.c, release, "test", "source", 1)["final_pass"])

    def test_zero_authority_at_sixteen(self):
        e = cross.summary(self.c, self.rows(), self.meta)
        self.assertTrue(e["preflight_pass"])
        prod = run.evaluate(self.c, None, {}, self.identity, self.now)
        result = run.make(self.c, prod, "test", "source", 1, development=e)
        self.assertTrue(result["preflight_pass"])
        self.assertFalse(
            result["final_pass"] or result["runner_orders_enabled"] or result["production_switch"]
        )
        self.assertEqual(result["work_queue"], [])
        self.assertEqual(len(result["external_queue"]), 6)

    def test_missing_test_does_not_erase_l6(self):
        e = cross.summary(self.c, self.rows(self.cases[0]), self.meta)
        self.assertEqual(e["passed"], 15)
        self.assertFalse(e["preflight_pass"])
        self.assertEqual(e["stages"][-1]["passed"], 2)
        self.assertEqual(e["work_queue"][0]["stage"], "L1")

    def test_missing_external_engineering_controls(self):
        for k in ("postgres", "recorded", "browser"):
            meta = dict(self.meta)
            meta[k] = False
            e = cross.summary(self.c, self.rows(), meta)
            self.assertFalse(e["preflight_pass"], k)

    def test_skipped_child_and_duplicate(self):
        for name, action in [(self.cases[2] + "/missing", "skip"), (self.cases[2], "pass")]:
            raw = self.rows() + "\n" + json.dumps(dict(Package=cross.API, Test=name, Action=action))
            self.assertEqual(cross.summary(self.c, raw, self.meta)["passed"], 15)

    def test_missing_production_proof(self):
        data = self.data
        data.pop("approval")
        checks = run.evaluate(self.c, data, self.pass_map, self.identity, self.now, independent=True)
        self.assertEqual(checks[4]["status"], "pending")
        self.assertFalse(any(r["status"] == "pass" for r in checks[4:]))
