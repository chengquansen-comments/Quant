"""Durable observed-asset snapshot is immutable and cannot be backdated."""
import datetime as dt
import gzip
import json
import pathlib
import sys
import tempfile
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import asset_snapshot_archive as a

def fixture(root):
    path=root/"us_daily_pipeline"/"output"/"universe"
    path.mkdir(parents=True)
    observed={"asof_observed_utc":"2026-10-12T22:30:00+00:00",
        "universe_kind":"CURRENT_ACTIVE_ASSETS_SNAPSHOT_NOT_HISTORICAL_PIT",
        "eligible_sha256":"0"*64,
        "statistics":{"input_asset_records":2,"active_records":1,"inactive_records":1}}
    assets=[
      {"asset_id":"asset1","symbol":"AAPL","status":"active","exchange":"NASDAQ","tradable":True},
      {"asset_id":"asset2","symbol":"OLD","status":"inactive","exchange":"NYSE","tradable":False}]
    (path/"universe_snapshot.json").write_text(json.dumps(observed))
    (path/"full_observed_assets.json").write_text(json.dumps(assets))
    return path

class ArchiveTests(unittest.TestCase):
    def test_gzip_pit_archival_preserves_active_and_inactive_ids(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            fixture(root)
            result=a.archive(root)
            saved=root/result["archive_relative_path"]
            self.assertTrue(saved.is_file())
            body=json.loads(gzip.decompress(saved.read_bytes()))
            self.assertEqual(body["source_record_count"],2)
            self.assertFalse(body["status_effective_dates_available"])
            self.assertEqual(body["observation_market_date_ny"],"2026-10-12")
            self.assertIn("OLD",[v["symbol"] for v in body["asset_records"]])
            self.assertTrue(body["not_survivorship_free_retrospective"])
    def test_repeated_archive_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            fixture(root)
            first=a.archive(root)
            second=a.archive(root)
            self.assertEqual(first["payload_sha256"],second["payload_sha256"])
            self.assertEqual(first["archive_relative_path"],second["archive_relative_path"])
    def test_partial_records_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            path=fixture(root)
            (path/"full_observed_assets.json").write_text(json.dumps([
                {"asset_id":"asset1","symbol":"AAPL","status":"active"}]))
            with self.assertRaisesRegex(ValueError,"asset list is incomplete"):
                a.archive(root)
    def test_duplicate_asset_ids_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            path=fixture(root)
            (path/"full_observed_assets.json").write_text(json.dumps([
                {"asset_id":"asset1","status":"active"},
                {"asset_id":"asset1","status":"inactive"}]))
            with self.assertRaisesRegex(ValueError,"duplicate asset IDs"):
                a.archive(root)
    def test_false_historical_pit_flag_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            path=fixture(root)
            census=json.loads((path/"universe_snapshot.json").read_text())
            census["universe_kind"]="HISTORICAL_POINT_IN_TIME"
            (path/"universe_snapshot.json").write_text(json.dumps(census))
            with self.assertRaisesRegex(ValueError,"marked as historical PIT"):
                a.archive(root)

    def test_raw_daily_market_bars_are_in_same_pit_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            directory=fixture(root)
            audit={"observed_snapshot_utc":"2026-10-12T22:30:00+00:00",
                   "target_market_session":"2026-10-12","observed_daily_bars":1,
                   "adjustment":"raw","provider":"Alpaca SIP","cap_applied":True,
                   "batch_errors":[]}
            daily={"target_market_session":"2026-10-12","bars":{
                "AAPL":{"open":100,"high":101,"low":99,"close":100,"volume":2000}}}
            (directory/"full_market_daily_audit.json").write_text(json.dumps(audit))
            (directory/"full_market_daily_bars.json").write_text(json.dumps(daily))
            result=a.archive(root)
            saved=json.loads(gzip.decompress((root/result["archive_relative_path"]).read_bytes()))
            self.assertEqual(saved["raw_market_daily_bars"]["bars"]["AAPL"]["volume"],2000)
            self.assertFalse(result["full_daily_coverage"])
            self.assertEqual(result["market_daily_bar_count"],1)
    def test_failed_bars_do_not_erase_complete_member_snapshot(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            directory=fixture(root)
            audit={"observed_snapshot_utc":"2026-10-12T22:30:00+00:00",
                   "target_market_session":"2026-10-12","observed_daily_bars":0,
                   "adjustment":"raw","provider":"Alpaca SIP","cap_applied":False,
                   "batch_errors":[{"batch_first":"AAPL","error":"HTTP429"}]}
            (directory/"full_market_daily_audit.json").write_text(json.dumps(audit))
            result=a.archive(root)
            saved=json.loads(gzip.decompress((root/result["archive_relative_path"]).read_bytes()))
            self.assertIsNone(saved["raw_market_daily_bars"])
            self.assertEqual(saved["market_daily_audit"]["batch_errors"][0]["error"],"HTTP429")
            self.assertEqual(result["observed_asset_count"],2)
    def test_daily_data_count_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            directory=fixture(root)
            audit={"observed_snapshot_utc":"2026-10-12T22:30:00+00:00",
                   "target_market_session":"2026-10-12","observed_daily_bars":2,
                   "adjustment":"raw","provider":"Alpaca SIP","cap_applied":False,
                   "batch_errors":[]}
            (directory/"full_market_daily_audit.json").write_text(json.dumps(audit))
            (directory/"full_market_daily_bars.json").write_text(json.dumps({
                "target_market_session":"2026-10-12","bars":{}}))
            with self.assertRaisesRegex(ValueError,"bar count mismatch"):
                a.archive(root)

if __name__=="__main__":
    unittest.main()
