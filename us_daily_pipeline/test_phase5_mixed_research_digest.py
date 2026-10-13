"""Stage5 fail-closed mixed-market research report evidence tests."""
import copy
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import phase5_mixed_research_digest as dig
import daily_report

ROOT=pathlib.Path(__file__).resolve().parent

def fixture(root):
    shutil.copyfile(ROOT/"strategy_registry.json",root/"strategy_registry.json")
    ids=[x["id"] for x in daily_report.read_json(root/"strategy_registry.json")["strategies"]]
    market="2026-10-12"
    candidate={"symbol":"AAPL","asset_id":"a1","shard_id":0,"market_session":market,
        "strategy_id":ids[0],"direction":"LONG","status":"TECHNICAL_PROXY_ONLY",
        "missing_required_evidence":["institutional holdings not observed"],
        "evidence":{"close":100},"research_candidate":True,
        "orders_enabled":False,"confirmed_trade_signal":False,
        "historical_pit_unbiased":False,"independent_oos":False}
    excluded=[{"symbol":"B","reason":"INSUFFICIENT_BARS"},
              {"symbol":"C","reason":"NO_CURRENT_SESSION_BAR"}]
    audit={"status":"ALREADY_SEALED","market_session":market,
        "cohort_sha256":"frozenfixture",
        "model_engine_sha256":"lock_fixture","observed_shards":[0],
        "observed_shard_count":1,"expected_shards":64,
        "selected_assets":3,"current_session_screened_assets":1,
        "excluded_assets":2,"research_candidate_count":1,
        "per_strategy":{k:int(k==ids[0]) for k in ids},
        "source_bar_adjustment":"split",
        "complete_asset_universe":False,"probe_only":False,
        "registered_independent_oos":False,
        "original_universe_is_historical_PIT":False,"orders_enabled":False}
    folder=root/"output"/"incremental"
    folder.mkdir(parents=True)
    return folder,audit,[candidate],excluded

def store(folder,audit,items,excluded):
    (folder/"mixed_daily_audit.json").write_text(json.dumps(audit))
    (folder/"mixed_daily_candidates.json").write_text(json.dumps(items))
    (folder/"mixed_daily_exclusions.json").write_text(json.dumps(excluded))

class DigestTests(unittest.TestCase):
    def test_partial_reporting_counts_missing_pool_not_no_signals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            folder,audit,items,exclusions=fixture(root)
            store(folder,audit,items,exclusions)
            result=dig.build(root,check_reference=False)
            self.assertEqual(result["not_yet_in_historical_shards"],13200)
            self.assertEqual(result["screened_same_session_assets"],1)
            self.assertEqual(result["excluded_in_existing_shards"],2)
            self.assertEqual(result["research_candidate_rows"],1)
            self.assertEqual(result["distinct_research_candidate_assets"],1)
            self.assertTrue(result["security_types_not_partitioned"])
            self.assertFalse(result["historical_membership_survivorship_free"])
            self.assertIn("尚未进入历史分片资产：13200",
                (folder/"phase5_mixed_research_report.md").read_text())
    def test_no_fake_full_market_label_on_shards_without_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            folder,audit,items,exclusions=fixture(root)
            audit["observed_shards"]=list(range(64))
            audit["observed_shard_count"]=64
            store(folder,audit,items,exclusions)
            result=dig.build(root,check_reference=False)
            self.assertEqual(result["status"],"PASS_PARTIAL_COHORT_DAILY_COVERAGE")
            self.assertEqual(result["not_yet_in_historical_shards"],13200)
    def test_stale_or_future_candidate_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            folder,audit,items,exclusions=fixture(root)
            items[0]["market_session"]="2026-10-09"
            store(folder,audit,items,exclusions)
            with self.assertRaisesRegex(ValueError,"stale-date"):
                dig.build(root,check_reference=False)
    def test_candidate_counts_and_identity_are_not_invented(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            folder,audit,items,exclusions=fixture(root)
            audit["per_strategy"][items[0]["strategy_id"]]=2
            store(folder,audit,items,exclusions)
            with self.assertRaisesRegex(ValueError,"candidate counts disagree"):
                dig.build(root,check_reference=False)
    def test_forbidden_trade_and_oos_claims_stop_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            folder,audit,items,exclusions=fixture(root)
            items[0]["confirmed_trade_signal"]=True
            store(folder,audit,items,exclusions)
            with self.assertRaisesRegex(ValueError,"unsupported trade"):
                dig.build(root,check_reference=False)
    def test_strict_asset_exclusion_accounting(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            folder,audit,items,exclusions=fixture(root)
            exclusions.pop()
            store(folder,audit,items,exclusions)
            with self.assertRaisesRegex(ValueError,"accounting"):
                dig.build(root,check_reference=False)
    def test_duplicate_strategy_per_asset_is_not_two_independent_signals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            folder,audit,items,exclusions=fixture(root)
            items.append(copy.deepcopy(items[0]))
            audit["research_candidate_count"]=2
            store(folder,audit,items,exclusions)
            with self.assertRaisesRegex(ValueError,"duplicate strategy candidate"):
                dig.build(root,check_reference=False)

if __name__=="__main__":
    unittest.main()
