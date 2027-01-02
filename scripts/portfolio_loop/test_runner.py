"""Check that the loop cannot report success on missing or stale evidence."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from . import run


class LoopTests(unittest.TestCase):
    def setUp(self):
        self.c = run.validate(run.read(run.SETTINGS))
        self.dev = {k: "pass" for x in self.c["gates"] for k in x["checks"]}
        self.all = {**self.dev, **{k: "pass" for x in self.c["system"] for k in x["checks"]}}

    def test_no_green_on_missing_or_skipped(self):
        for value in ("skip", "fail", None):
            data = self.all.copy()
            key = "go:TestPolicyReplayAndPartial"
            if value:
                data[key] = value
            else:
                del data[key]
            result = run.inspect_result(self.c, data, True)
            self.assertFalse(result["dev_pass"] or result["system_pass"])
            self.assertEqual(result["next"], "D05")

    def test_system_is_not_unit_tests(self):
        result = run.inspect_result(self.c, self.dev, True)
        self.assertTrue(result["dev_pass"])
        self.assertFalse(result["system_pass"])
        self.assertEqual(result["next"], "S01")
        self.assertFalse(run.inspect_result(self.c, self.all, False)["system_pass"])
        full = run.inspect_result(self.c, self.all, True)
        self.assertTrue(full["system_pass"])
        self.assertFalse(full["orders_enabled"] or full["live_authorized"])

    def test_red_takes_priority(self):
        result = run.inspect_result(self.c, {"go:TestPortfolioWorkbench": "fail"}, False)
        self.assertEqual(result["next"], "D02")
        self.assertEqual(
            run.inspect_result(self.c, {**self.all, "sources:changed": "fail"}, True)["next"], "RUNNER"
        )

    def test_missing_entry_and_wrong_type(self):
        for invalid in ([], ["go:TestPortfolioWorkbench"]):
            c = deepcopy(self.c)
            c["system"][0]["checks"] = invalid
            with self.assertRaises(ValueError):
                run.validate(c)

    def test_stale_sources(self):
        with tempfile.TemporaryDirectory() as d, patch.object(run, "HOME", Path(d)):
            run.write(Path(d) / "latest.json", dict(source="stale", criteria_sha=run.digest(run.SETTINGS)))
            self.assertIsNone(run.fresh(self.c))

    def test_go_evidence_must_be_unique(self):
        with self.assertRaises(ValueError):
            msg = json.dumps(dict(Action="pass", Test="TestPolicyReplayAndPartial"))
            run.consume_go(msg + "\n" + msg, self.dev)
        self.assertEqual(run.consume_go('{"Action":"pass","Package":"p"}', self.all), {})

    def test_skipped_child_invalidates_parent(self):
        name = "TestPortfolioSystemDailyWithoutChat"
        msg = "\n".join(
            json.dumps(dict(Action=action, Test=test))
            for action, test in (("skip", name + "/restart"), ("pass", name))
        )
        self.assertEqual(run.consume_go(msg, self.all)["system:" + name], "skip")

    def test_status_rechecks_evidence(self):
        with tempfile.TemporaryDirectory() as d, patch.object(run, "HOME", Path(d)), patch.object(
            run, "verify_parity", return_value={}
        ):
            sample = dict(
                source=run.fingerprint(),
                criteria_sha=run.digest(run.SETTINGS),
                version=self.c["version"],
                profile="full",
                events=self.dev,
            )
            sample.update(run.inspect_result(self.c, self.dev, True))
            sample["system_pass"] = True
            run.write(Path(d) / "latest.json", sample)
            self.assertIsNone(run.fresh(self.c))

    def test_system_cases_cannot_be_reused(self):
        c = deepcopy(self.c)
        c["system"][1]["checks"][0] = c["system"][0]["checks"][0]
        with self.assertRaises(ValueError):
            run.validate(c)

    def test_detached_install_summary_is_not_proof(self):
        # A success flag and a list of cases cannot replace the fresh archive and event log.
        with tempfile.TemporaryDirectory() as d, patch.object(run, "HOME", Path(d)), patch.object(
            run, "verify_parity", return_value={}
        ):
            events = {**self.all, "install:clean": "pass"}
            sample = dict(
                source=run.fingerprint(),
                criteria_sha=run.digest(run.SETTINGS),
                version=self.c["version"],
                profile="full",
                events=events,
                run="example",
                stats={"install:clean": {"clean": True, "archive": "old"}},
            )
            sample.update(run.inspect_result(self.c, events, True))
            run.write(Path(d) / "latest.json", sample)
            self.assertIsNone(run.fresh(self.c))

    def test_reject_unlisted_zip_members(self):
        from . import install
        import zipfile

        with tempfile.TemporaryDirectory() as d:
            archive = Path(d) / "paper.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr(
                    "MANIFEST.json",
                    json.dumps(dict(schema="quant-portfolio-paper@1", orders_enabled=False, release={})),
                )
                z.writestr("unlisted.txt", "not an artifact")
            archive.with_suffix(".sha256").write_text(run.digest(archive) + "  paper.zip")
            with self.assertRaisesRegex(ValueError, "unknown files"):
                install.inspect_archive(archive)
