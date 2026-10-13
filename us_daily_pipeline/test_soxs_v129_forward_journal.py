"""SOXS v12.9 source-locked prospective journal negative tests (no network)."""
import base64
import datetime as dt
import json
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

import soxs_v129_forward_journal as m

NY=ZoneInfo("America/New_York")
class ForwardJournalTests(unittest.TestCase):
    def fake(self,day="2026-10-12"):
        rows=[{"date":day,"SOXS_open":34,"SOXS_close":35,
               "SOXX_open":500,"SOXX_close":505,"QQQ_open":700,"QQQ_close":702}]
        audit={"last":day,"sessions":46,"in_memory_snapshot_sha256":"a",
               "raw_sha256":{"SOXS":"a","SOXX":"b","QQQ":"c"}}
        source={"run_id":123,"run_url":"https://github.com/example",
                "run_commit":"abc","run_created_at":day+"T23:40:00Z",
                "run_completed_at":day+"T23:50:00Z",
                "artifact_id":123,"artifact_digest":"sha256:xxx"}
        return rows,audit,source
    def test_historical_lock(self):
        self.assertEqual(m.FREEZE,dt.date(2026,10,12))
    def test_last_completed_same_day_after_cut(self):
        self.assertEqual(m.last_completed(dt.datetime(2026,10,12,18,tzinfo=NY)),dt.date(2026,10,12))
    def test_before_eod_prev_session(self):
        self.assertEqual(m.last_completed(dt.datetime(2026,10,13,15,tzinfo=NY)),dt.date(2026,10,12))
    def test_weekend_reuses_last_friday(self):
        self.assertEqual(m.last_completed(dt.datetime(2026,10,17,18,tzinfo=NY)),dt.date(2026,10,16))
    def test_two_complete_nyse_sessions(self):
        self.assertEqual(m.vintage_for(dt.date(2026,10,13)),dt.date(2026,10,9))
        self.assertEqual(m.vintage_for(dt.date(2026,10,12)),dt.date(2026,10,8))
    def test_three_finance_rules_null_on_missing(self):
        a=m.calc_signals({})
        self.assertIsNone(a["NFCI_4W_TIGHTEN"])
        self.assertIsNone(a["ANFCI_4W_TIGHTEN"])
        self.assertIsNone(a["CREDIT_4W_TIGHTEN"])
        self.assertIsNone(a["CREDIT_EARLY_SEMI_DIVERGENCE"])
    def test_thresholds_exact(self):
        macros={
            "NFCI":{"status":"DATE_VINTAGE_PASS","delta4_status":"PASS","delta4":.15},
            "ANFCI":{"status":"DATE_VINTAGE_PASS","delta4_status":"PASS","delta4":.20},
            "NFCICREDIT":{"status":"DATE_VINTAGE_PASS","delta4_status":"PASS","delta4":.15}
        }
        s=m.calc_signals(macros)
        self.assertTrue(all(s[k] for k in ("NFCI_4W_TIGHTEN","ANFCI_4W_TIGHTEN","CREDIT_4W_TIGHTEN")))
        self.assertIsNone(s["CREDIT_EARLY_SEMI_DIVERGENCE"])
    def test_unverified_numeric_disallowed(self):
        s=m.calc_signals({"NFCI":{"status":"STALE_ASOF","delta4":99,"delta4_status":"PASS"}})
        self.assertIsNone(s["NFCI_4W_TIGHTEN"])
    def test_future_missing_market_fails(self):
        rows,audit,source=self.fake()
        with patch.object(m,"verified_bars",return_value=(rows,audit)):
            with self.assertRaisesRegex(ValueError,"STALE_OR_MISSING_CURRENT_SESSION"):
                m.make_record(dt.datetime(2026,10,13,18,tzinfo=NY),b"fixture",source,"")
    def test_existing_market_baseline_not_oos(self):
        rows,audit,source=self.fake()
        with patch.object(m,"verified_bars",return_value=(rows,audit)):
            record=m.make_record(dt.datetime(2026,10,12,20,tzinfo=NY),b"fixture",source,"")
        self.assertEqual(record["classification"],"BASELINE_ONLY")
        self.assertFalse(record["independent_market_forward"])
        self.assertFalse(record["independent_macro_forward"])
        self.assertFalse(record["auto_orders"])
        self.assertEqual(record["H20_label"],"PENDING_NOT_MATURE")
    def test_future_provenance_rejected(self):
        rows,audit,source=self.fake("2026-10-13")
        source["run_created_at"]="2026-10-14T23:40:00Z"
        with patch.object(m,"verified_bars",return_value=(rows,audit)):
            with self.assertRaisesRegex(ValueError,"UPSTREAM_RUN_FROM_FUTURE"):
                m.make_record(dt.datetime(2026,10,13,20,tzinfo=NY),b"fixture",source,"")
    def test_future_never_uses_old_run(self):
        rows,audit,source=self.fake("2026-10-13")
        source["run_created_at"]="2026-10-13T12:00:00Z"
        with patch.object(m,"verified_bars",return_value=(rows,audit)):
            with self.assertRaisesRegex(ValueError,"UPSTREAM_RUN_PRECEDES_COMPLETE_EOD"):
                m.make_record(dt.datetime(2026,10,13,19,tzinfo=NY),b"fixture",source,"")
    def test_market_future_after_close_without_account_alpha(self):
        rows,audit,source=self.fake("2026-10-13")
        with patch.object(m,"verified_bars",return_value=(rows,audit)):
            record=m.make_record(dt.datetime(2026,10,13,20,tzinfo=NY),b"fixture",source,"")
        self.assertEqual(record["classification"],"FUTURE_PROSPECTIVE")
        self.assertTrue(record["independent_market_forward"])
        self.assertFalse(record["independent_macro_forward"])
        self.assertIn("BLOCKED_",record["frozen_v19_account_L3"])
    def test_immutable_archive_idempotent(self):
        record={"session":"2026-10-13","a":"b"}
        packed=(json.dumps(record,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
        old=json.dumps({"content":base64.b64encode(packed).decode()}).encode()
        with patch.object(m,"gh",return_value=old) as method:
            self.assertEqual(m.archive(record,"token"),"ALREADY_ARCHIVED_IDENTICAL")
        self.assertEqual(method.call_count,1)
    def test_immutable_archive_conflict(self):
        old=json.dumps({"content":base64.b64encode(b"not equal").decode()}).encode()
        with patch.object(m,"gh",return_value=old) as method:
            with self.assertRaisesRegex(ValueError,"IMMUTABLE_JOURNAL_CONFLICT"):
                m.archive({"session":"2026-10-13"},"token")
        self.assertEqual(method.call_count,1)
    def test_no_implicit_trade(self):
        self.assertEqual(m.JOURNAL_BRANCH,"research/soxs-v129-journal")
        self.assertEqual(m.SERIES,("VIXCLS","DGS2","DGS10","BAMLH0A0HYM2","NFCI","ANFCI","NFCICREDIT"))

if __name__=="__main__":
    unittest.main()
