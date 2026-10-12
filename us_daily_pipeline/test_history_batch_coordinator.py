"""Run 2 mixed history shards serially and refuse false completion."""
import datetime as dt
import json
import pathlib
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import history_batch_coordinator as coordinator
import test_history_shard_batch as fixtures

ROOT=pathlib.Path(__file__).resolve().parent
NOW=dt.datetime(2026,10,12,22,0,tzinfo=dt.timezone.utc)

class BatchTests(unittest.TestCase):
    def test_contiguous_wraparound(self):
        self.assertEqual(coordinator.shard_ids(62,4,64),[62,63,0,1])
        self.assertEqual(coordinator.shard_ids(0,1,64),[0])
        self.assertEqual(coordinator.shard_ids(0,2,2),[0,1])
    def test_invalid_range_fails(self):
        for start,count,total in [(3,1,3),(0,0,64),(0,9,64),(0,3,2)]:
            with self.assertRaisesRegex(ValueError,"invalid shard boundaries"):
                coordinator.shard_ids(start,count,total)
    def test_two_shards_source_locked_candidate_screened_and_archived(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            (root/"source").mkdir()
            for name in ["strategy_registry.json","supplemental_assumptions_v1.json"]:
                shutil.copyfile(ROOT/name,root/name)
            shutil.copyfile(ROOT/"source"/"top_10_trading_systems.md",
                            root/"source"/"top_10_trading_systems.md")
            env={"APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture",
                 "US_HISTORY_SHARD_COUNT":"2","US_HISTORY_SHARD_ID":"0",
                 "US_HISTORY_SHARDS_PER_RUN":"2","US_HISTORY_SYMBOL_CAP":"0",
                 "US_HISTORY_BATCH_SIZE":"5","US_HISTORY_COHORT_MODE":"live_current"}
            result=coordinator.run(root=root,env=env,now=NOW,
               assets_fn=lambda *args:(fixtures.assets(10),"fixture"),
               fetcher=fixtures.fake_api)
            self.assertEqual(result["distinct_shards_archived"],2)
            self.assertEqual(result["current_run_selected"],10)
            self.assertFalse(result["orders_enabled"])
            self.assertFalse(result["independent_oos"])
            self.assertFalse(result["source_population_historically_unbiased"])
            self.assertGreater(result["current_run_history_pass"],0)
            saved=list((root/"history_shards").glob("shard_*/history_*.json.gz"))
            self.assertEqual(len(saved),2)
            audit=json.loads((root/"output"/"history_batch"/"history_archive_coverage.json").read_text())
            self.assertTrue(audit["current_cohort_coverage_complete"])
            self.assertFalse(audit["historical_pit_or_survivorship_free"])
            for shard_id in (0,1):
                folder=root/"output"/"history_batch"/("shard_%03d"%shard_id)
                self.assertTrue((folder/"shard_screen_audit.json").is_file())
                self.assertTrue((folder/"shard_research_candidates.json").is_file())
    def test_failure_does_not_emit_complete_batch_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            with patch.object(coordinator.history,"run",side_effect=RuntimeError("data unavailable")):
                with self.assertRaisesRegex(RuntimeError,"data unavailable"):
                    coordinator.run(root=root,env={
                        "US_HISTORY_SHARD_COUNT":"64","US_HISTORY_SHARD_ID":"1",
                        "US_HISTORY_SHARDS_PER_RUN":"4"
                    })
            self.assertFalse((root/"output"/"history_batch"/"history_batch_audit.json").exists())

if __name__=="__main__":
    unittest.main()
