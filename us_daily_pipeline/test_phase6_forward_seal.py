"""Phase6 immutably pre-registered first-publication prospective gate tests."""
import datetime as dt
import gzip
import hashlib
import json
import pathlib
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import phase6_forward_seal as p6
import phase5_research_archive as p5arc
import phase5_mixed_research_digest as p5dig
import test_phase5_mixed_research_digest as sample

SRC=pathlib.Path(__file__).resolve().parent
UTC=dt.timezone.utc
START=dt.datetime(2026,10,14,22,0,tzinfo=UTC)

def create(root,day="2026-10-14"):
    folder,audit,candidates,excluded=sample.fixture(root)
    (root/"source").mkdir(exist_ok=True)
    for f in ["supplemental_research.py","supplemental_assumptions_v1.json",
              "phase6_forward_protocol_v1.json"]:
        shutil.copyfile(SRC/f,root/f)
    shutil.copyfile(SRC/"source"/"top_10_trading_systems.md",
                    root/"source"/"top_10_trading_systems.md")
    audit["market_session"]=day
    audit["model_engine_sha256"]=hashlib.sha256((root/"supplemental_research.py").read_bytes()).hexdigest()
    candidates[0]["market_session"]=day
    sample.store(folder,audit,candidates,excluded)
    p5dig.build(root,check_reference=False)
    p5arc.archive(root)
    return folder

def seal(root,now=START):
    with patch.object(p6.history,"load_frozen_cohort",
          return_value=([None]*33571,"snapshot","frozenfixture")):
        return p6.seal(root,now=now)

class ForwardSealTests(unittest.TestCase):
    def test_lock_matches_precommitted_protocol_and_original_4_model_blobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            create(root)
            lock=p6.load_lock(root)
            self.assertEqual(lock["first_eligible_signal_session"],"2026-10-14")
            self.assertFalse(lock["trades_enabled"])
            self.assertEqual(lock["primary_horizon"],20)
    def test_real_old_2026_oct12_candidate_never_retrospectively_rebranded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            create(root,day="2026-10-12")
            report=seal(root,dt.datetime(2026,10,13,1,tzinfo=UTC))
            self.assertEqual(report["status"],"WAIT_FIRST_ELIGIBLE_PROSPECTIVE_SESSION")
            self.assertEqual(report["matured_future_outcomes"],0)
            self.assertFalse(list((root/"forward_signals").rglob("*.gz")))
    def test_oct14_after_close_first_snapshot_sealed_pre_open_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            create(root)
            report=seal(root)
            self.assertEqual(report["status"],"FIRST_VALID_PROSPECTIVE_SNAPSHOT_LOCKED")
            self.assertTrue(report["actual_first_signal_eligibility_met"])
            archive=json.loads(gzip.decompress((root/report["sealed_event_archive"]).read_bytes()))
            self.assertEqual(archive["signal_session"],"2026-10-14")
            self.assertEqual(archive["next_entry_session"],"2026-10-15")
            self.assertEqual(len(archive["candidate_events"]),1)
            self.assertFalse(archive["orders_enabled"])
            self.assertFalse(archive["alpha_verified"])
    def test_duplicate_observation_cannot_create_new_independent_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            create(root)
            first=seal(root)
            second=seal(root,dt.datetime(2026,10,14,23,tzinfo=UTC))
            self.assertEqual(second["status"],"ALREADY_LOCKED_FIRST_VALID_SNAPSHOT")
            self.assertEqual(second["sealed_event_archive"],first["sealed_event_archive"])
            self.assertEqual(len(list((root/"forward_signals").rglob("*.gz"))),1)
    def test_signal_after_next_trading_day_pre_open_cutoff_never_backdated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            create(root)
            late=seal(root,dt.datetime(2026,10,15,14,tzinfo=UTC))
            self.assertEqual(late["status"],"MISSED_PREOPEN_LOCK_DEADLINE_NO_BACKFILL")
            self.assertFalse(late["actual_first_signal_eligibility_met"])
            self.assertFalse(list((root/"forward_signals").rglob("*.gz")))
    def test_signal_before_session_close_is_not_admitted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            create(root)
            result=seal(root,dt.datetime(2026,10,14,19,tzinfo=UTC))
            self.assertEqual(result["status"],"TOO_EARLY_NOT_EOD")
            self.assertFalse(list((root/"forward_signals").rglob("*.gz")))
    def test_model_fingerprint_change_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            create(root)
            path=root/"supplemental_research.py"
            path.write_text(path.read_text()+"\n# tampering\n")
            with self.assertRaisesRegex(ValueError,"research model source edited"):
                seal(root)
    def test_calendar_weekend_and_cutoff_strict(self):
        with self.assertRaises(Exception):
            p6.session_windows("2026-10-17")
        earliest,deadline,next_session=p6.session_windows("2026-10-14")
        self.assertEqual(next_session,"2026-10-15")
        self.assertLess(earliest,deadline)
        self.assertEqual(deadline.astimezone(p6.NY_TZ).strftime("%H:%M"),"09:20")
    def test_research_evidence_and_event_id_are_identical_for_same_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            create(root)
            r=seal(root)
            raw=gzip.decompress((root/r["sealed_event_archive"]).read_bytes())
            obj=json.loads(raw)
            expected=hashlib.sha256("|".join((
                p6.LOCKED_PROTOCOL_ID,"2026-10-14","a1",
                obj["candidate_events"][0]["strategy_id"],"LONG")).encode()).hexdigest()
            self.assertEqual(obj["candidate_events"][0]["event_id"],expected)

if __name__=="__main__":
    unittest.main()
