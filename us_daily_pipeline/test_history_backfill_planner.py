"""Phase5 recoverable missed-history-shard selection and fatal source gates."""
import datetime as dt
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import history_backfill_planner as planner
import history_batch_coordinator as coordinator
import history_shard_batch as history

def members():
    return {i:{"id-%02d"%i:"SYM%02d"%i} for i in range(64)}

def emit(root,sid,capped=False,alien=False,sha="fixture",date="2026-10-12T22:00:00+00:00"):
    data=members()
    member=list(data[sid].items())[0]
    symbol="ALIEN" if alien else member[1]
    obj={"observed_at_utc":date,"shard_id":sid,"shard_count":64,
         "asset_universe_sha256":sha,"capped":capped,
         "eligible_in_shard":1,"eligible_all":64,
         "selection":[{"asset_id":member[0],"symbol":symbol}],
         "outcomes":{symbol:{"status":"PASS"}},
         "data":{symbol:[]},"historic_constituent_PIT_verified":False,
         "orders_enabled":False,"collection_trace":{"adjustment":"split",
             "feed":"sip","latest_complete_ny":"2026-10-12"}}
    zipped,digest=history.pack(obj)
    folder=root/"history_shards"/("shard_%03d"%sid)
    folder.mkdir(parents=True,exist_ok=True)
    filename="history_%03d_of_064_20261012T220000Z_%s.json.gz"%(sid,digest[:16])
    (folder/filename).write_bytes(zipped)

class PlannerTests(unittest.TestCase):
    def test_missing_priority_excludes_completed_and_retries_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            for sid in (0,1,2,61):emit(root,sid)
            report=planner.plan(root,count=8,eligible=members(),cohort_sha="fixture")
            self.assertEqual(report["complete_shards"],4)
            self.assertEqual(report["remaining_before_run"],60)
            self.assertEqual(report["planned_shards"],[3,4,5,6,7,8,9,10])
            self.assertFalse(report["historically_survivorship_free"])
    def test_repair_incomplete_capped_archive_priority(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            emit(root,5,capped=True)
            emit(root,0)
            report=planner.plan(root,count=4,eligible=members(),cohort_sha="fixture")
            self.assertEqual(report["repair_priority_shards"],[5])
            self.assertEqual(report["planned_shards"],[5,1,2,3])
    def test_wrong_cohort_archive_does_not_become_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            emit(root,8,sha="not-the-original")
            report=planner.plan(root,count=8,eligible=members(),cohort_sha="fixture")
            self.assertEqual(report["complete_shards"],0)
            self.assertIn(8,report["missing_shard_ids"])
    def test_wrong_ticker_for_same_asset_id_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            emit(root,0,alien=True)
            with self.assertRaisesRegex(ValueError,"alien asset"):
                planner.plan(root,count=8,eligible=members(),cohort_sha="fixture")
    def test_complete_cohort_is_true_no_op(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            for sid in range(64):emit(root,sid)
            report=planner.plan(root,count=8,eligible=members(),cohort_sha="fixture")
            self.assertEqual(report["status"],"FROZEN_COHORT_ARCHIVED_ALL")
            self.assertEqual(report["planned_shards"],[])
            self.assertEqual(report["complete_shards"],64)
            self.assertFalse(report["daily_full_market_screen_ready"])
    def test_corrupted_compressed_archive_never_silent_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            emit(root,0)
            file=next((root/"history_shards").rglob("*.gz"))
            file.write_bytes(file.read_bytes()[:-20]+b"BAD!")
            with self.assertRaises(Exception):
                planner.plan(root,count=8,eligible=members(),cohort_sha="fixture")
    def test_explicit_gap_set_and_safe_empty_requires_verification(self):
        self.assertEqual(coordinator.resolve_shards({
            "US_HISTORY_SHARD_IDS":"61,4,7","US_HISTORY_SHARDS_PER_RUN":"4"}),
            [61,4,7])
        for bad in ("1,1","64","nope","1,,3"):
            with self.assertRaisesRegex(ValueError,"HISTORY_BATCH_GATE"):
                coordinator.resolve_shards({"US_HISTORY_SHARD_IDS":bad})
        with self.assertRaisesRegex(ValueError,"planner evidence"):
            coordinator.resolve_shards({"US_HISTORY_SHARD_IDS":""})
        self.assertEqual(coordinator.resolve_shards({
            "US_HISTORY_SHARD_IDS":"","US_HISTORY_PLANNER_VERIFIED":"1"}),[])
    def test_run_emits_ci_outputs_and_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            output=root/"ci_output.txt"
            # synthetic frozen reference not needed in fixture
            import unittest.mock
            with unittest.mock.patch.object(planner,"reference_shards",
                return_value=(members(),"fixture")):
                result=planner.run(root,env={"US_HISTORY_SHARDS_PER_RUN":"8",
                                            "GITHUB_OUTPUT":str(output)})
            self.assertEqual(result["planned_shards"],list(range(8)))
            self.assertIn("shard_ids=0,1,2,3,4,5,6,7",output.read_text())
            self.assertTrue((root/"output"/"history_batch"/"phase5_backfill_plan.json").is_file())

if __name__=="__main__":
    unittest.main()
