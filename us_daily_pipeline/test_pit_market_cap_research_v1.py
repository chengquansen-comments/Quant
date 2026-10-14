"""PIT market cap is based on historical publication, not current quote."""
import copy
import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import pit_market_cap_research_v1 as pit

def event(date="2026-10-05",entry="2026-10-06",week=11,asset="stock-id"):
    return {"asset_id":asset,"symbol":"ABC","strategy_id":"01_sepa",
            "signal":date,"entry":entry,"exit":"2026-10-12","week":week,
            "direction":"LONG","price":22.,"adv20_proxy":30_000_000.,
            "net":.013,"gross":.016}

def record(e=None,cap=1_500_000_000,known="2026-10-05T21:00:00+00:00"):
    e=e or event()
    return {"asset_id":e["asset_id"],"symbol":e["symbol"],"signal_date":e["signal"],
        "asof_market_date":e["signal"],"security_type":"COMMON_STOCK",
        "market_cap_usd":cap,"known_at_utc":known,"vendor_vintage_id":"audited-vintage-20261005",
        "identity_history_verified":True,"corporate_actions_verified":True}

def study():
    return {"market_session":"2026-10-12","cohort_sha256":"frozen_cohort",
        "source_partition_sha256":{"events_%02d.json.gz"%i:str(i) for i in range(16)},
        "strategies":{"01_sepa":{}}, "status":"PASS_PURGED_CHRONOLOGICAL_PRICE_ADV_RESEARCH"}

def manifest(rows):
    return {"schema_version":pit.SCHEMA,"market_session":"2026-10-12",
      "cohort_sha256":"frozen_cohort",
      "source":{"source_type":"VENDOR_AS_PUBLISHED_DAILY_MARKET_CAP",
                "historical_point_in_time_vintages_attested":True,
                "corporate_actions_data_licensed_and_verified":True,
                "security_identity_mapping_verified":True,
                "dataset_id":"provider-test-archived-records"},
      "records":rows}

class HistoricalPITGuardTests(unittest.TestCase):
    def test_missing_provider_is_blocked_with_no_fake_returns(self):
        with tempfile.TemporaryDirectory() as path:
            root=pathlib.Path(path)
            folder=root/"output"/"threshold_study"
            folder.mkdir(parents=True)
            (folder/"threshold_walkforward.json").write_text(json.dumps(study()))
            out=pit.run(root)
            self.assertEqual(out["status"],"BLOCKED_NO_HISTORICAL_PIT_CAP_SOURCE")
            self.assertEqual(out["candidate_parameter_promotions"],0)
            self.assertFalse(out["orders_enabled"])

    def test_true_historical_publication_must_precede_entry(self):
        e=event()
        self.assertTrue(pit._verified_for_event(record(e),e))
        for stamp in ("2026-10-06T13:30:00+00:00",
                      "2026-10-12T17:00:00+00:00"):
            with self.subTest(timestamp=stamp),self.assertRaisesRegex(ValueError,"lookahead"):
                pit._verified_for_event(record(e,known=stamp),e)
        # October EDT 9:30 ET is 13:30 UTC.
        self.assertTrue(pit._verified_for_event(record(e,known="2026-10-06T13:29:59+00:00"),e))

    def test_day_of_share_count_is_not_same_as_signal(self):
        e=event()
        bad=record(e)
        bad["asof_market_date"]="2026-10-12"
        with self.assertRaisesRegex(ValueError,"as-of"):
            pit._verified_for_event(bad,e)

    def test_split_and_identity_are_mandatory(self):
        for key in ("corporate_actions_verified","identity_history_verified"):
            with self.subTest(key=key):
                e=record()
                e[key]=False
                with self.assertRaisesRegex(ValueError,"mapping or action"):
                    pit._valid_record(e)

    def test_bad_provider_or_coverage_fails_closed(self):
        e=event()
        m=manifest([record(e)])
        m["source"]["historical_point_in_time_vintages_attested"]=False
        with self.assertRaisesRegex(ValueError,"authoritative"):
            pit.evaluate(m,[e],study(),study()["source_partition_sha256"])
        m["source"]["historical_point_in_time_vintages_attested"]=True
        other=event(asset="other")
        out=pit.evaluate(m,[e,other],study(),study()["source_partition_sha256"])
        self.assertEqual(out["status"],"BLOCKED_HISTORICAL_PIT_CAP_EVENT_COVERAGE")
        self.assertEqual(out["candidate_parameter_promotions"],0)

    def test_valid_cap_threshold_and_etf_not_common(self):
        e=event()
        x=pit.evaluate(manifest([record(e)]),[e],study(),study()["source_partition_sha256"])
        self.assertEqual(x["status"],"PASS_CONDITIONAL_FROZEN_COHORT_PIT_B_C_RESEARCH")
        self.assertEqual(x["per_strategy"]["01_sepa"]["B_1B"]["holdout"]["n"],1)
        self.assertEqual(x["per_strategy"]["01_sepa"]["C_2B"]["holdout"]["n"],0)
        self.assertFalse(x["alpha_verified"])
        fund=record(e,cap=None)
        fund["security_type"]="NON_COMMON"
        x=pit.evaluate(manifest([fund]),[e],study(),study()["source_partition_sha256"])
        self.assertEqual(x["per_strategy"]["01_sepa"]["B_1B"]["holdout"]["n"],0)
        self.assertFalse(x["historical_non_survivors_included"])

    def test_reject_bad_source_partition(self):
        e=event()
        with self.assertRaisesRegex(ValueError,"cryptographically"):
            pit.evaluate(manifest([record(e)]),[e],study(),{})

if __name__=="__main__":unittest.main()
