"""Durable current-universe history shard archive coverage tests."""
import datetime as dt
import pathlib
import sys
import tempfile
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import history_shard_batch as h
import history_shard_coverage as c

def emit(root,shard,total,symbols,digest="univ01",capped=False,stamp="2026-10-13T00:00:00+00:00",session="2026-10-12"):
    payload={"observed_at_utc":stamp,"shard_id":shard,"shard_count":total,
        "eligible_all":sum(len(symbols) for _ in range(total)),
        "eligible_in_shard":len(symbols)+(1 if capped else 0),
        "asset_universe_sha256":digest,"collection_trace":{"latest_complete_ny":session},
        "selection":[{"asset_id":x,"symbol":x} for x in symbols],
        "outcomes":{x:{"bars":240,"status":"PASS"} for x in symbols},
        "orders_enabled":False,"capped":capped,
        "historic_constituent_PIT_verified":False}
    blob,sha=h.pack(payload)
    d=root/"history_shards"/("shard_%03d"%shard)
    d.mkdir(parents=True,exist_ok=True)
    file=d/("history_%03d_of_%03d_20261013T000000Z_%s.json.gz"%(shard,total,sha[:16]))
    file.write_bytes(blob)
    return file

class CoverageTests(unittest.TestCase):
    def test_partial_coverage_not_misrepresented(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            emit(root,0,2,["AAA"])
            out=c.audit(root=root,output=root/"evidence",shard_count=2)
            self.assertEqual(out["distinct_shards_present"],1)
            self.assertEqual(out["status"],"PARTIAL_OR_MUTATING_CURRENT_COHORT")
            self.assertFalse(out["current_cohort_coverage_complete"])
            self.assertFalse(out["historical_pit_or_survivorship_free"])
            self.assertEqual(out["missing_shards"],[1])
    def test_two_aligned_uncapped_current_shards_complete_but_not_pit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            emit(root,0,2,["AAA"])
            emit(root,1,2,["BBB"])
            out=c.audit(root=root,output=root/"evidence",shard_count=2)
            self.assertTrue(out["current_cohort_coverage_complete"])
            self.assertFalse(out["historical_pit_or_survivorship_free"])
            self.assertEqual(out["history_220bar_currently_usable"],2)
    def test_mixed_membership_digest_blocks_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            emit(root,0,2,["AAA"],digest="older")
            emit(root,1,2,["BBB"],digest="newer")
            out=c.audit(root=root,output=root/"evidence",shard_count=2)
            self.assertEqual(out["distinct_current_universe_snapshots"],2)
            self.assertFalse(out["current_cohort_coverage_complete"])
            self.assertTrue(out["active_universe_changes_since_first_shard"])
    def test_different_session_dates_never_claim_all_market_current_screen(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            emit(root,0,2,["AAA"],session="2026-10-11")
            emit(root,1,2,["BBB"],session="2026-10-12")
            result=c.audit(root=root,output=root/"evidence",shard_count=2,
                           now=dt.datetime(2026,10,13,tzinfo=dt.timezone.utc))
            self.assertTrue(result["current_cohort_coverage_complete"])
            self.assertEqual(result["distinct_last_completed_market_sessions"],2)
            self.assertFalse(result["current_session_screen_coverage_ready"])
    def test_same_recent_session_is_needed_for_full_daily_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            emit(root,0,2,["AAA"])
            emit(root,1,2,["BBB"])
            result=c.audit(root=root,output=root/"evidence",shard_count=2,
                           now=dt.datetime(2026,10,13,tzinfo=dt.timezone.utc))
            self.assertTrue(result["current_cohort_coverage_complete"])
            self.assertTrue(result["current_session_screen_coverage_ready"])
    def test_capped_shard_cannot_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            emit(root,0,2,["AAA"],capped=True)
            emit(root,1,2,["BBB"])
            out=c.audit(root=root,output=root/"evidence",shard_count=2)
            self.assertFalse(out["current_cohort_coverage_complete"])
            self.assertEqual(out["capped_shards"],[0])
    def test_duplicate_asset_ids_across_shards_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            emit(root,0,2,["SAME"])
            emit(root,1,2,["SAME"])
            with self.assertRaisesRegex(ValueError,"asset occurs in different shards"):
                c.audit(root=root,output=root/"evidence",shard_count=2)
    def test_hash_tamper_fails_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            f=emit(root,0,2,["AAA"])
            f.write_bytes(f.read_bytes()+b"not gzip")
            # appended bytes could be ignored by some gzip readers; replace a real compressed byte
            original=bytearray(f.read_bytes())
            original[12]=(original[12]+1)%256
            f.write_bytes(original)
            with self.assertRaises(ValueError):
                c.audit(root=root,output=root/"evidence",shard_count=2)
    def test_empty_census_yields_no_false_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            out=c.audit(root=root,output=root/"evidence",shard_count=64)
            self.assertFalse(out["current_cohort_coverage_complete"])
            self.assertEqual(out["distinct_shards_present"],0)

if __name__=="__main__":
    unittest.main()
