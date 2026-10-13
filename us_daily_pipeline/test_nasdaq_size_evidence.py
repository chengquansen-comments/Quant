"""Validate Nasdaq publication snapshot only and reject historical leakage."""
import datetime as dt
import json
import pathlib
import sys
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import nasdaq_size_evidence as ns
import size_liquidity_filter as flt

class NasdaqSizeTests(unittest.TestCase):
    def test_scraped_cap_parse_and_strict_common_stock_types(self):
        self.assertEqual(ns.parse_cap("$1,200,000,000"),1200000000)
        self.assertEqual(ns.parse_cap("1.5B"),1500000000)
        self.assertIsNone(ns.parse_cap("N/A"))
        self.assertEqual(ns.classify("Example Class A Common Stock"),"COMMON_STOCK")
        for name in ("X ETF", "Y Depositary Shares", "Z Warrants",
                     "A Unit", "S Exchange Traded Fund","unknown"):
            self.assertIsNone(ns.classify(name))
    def test_missing_and_truncated_remote_response_refused(self):
        with self.assertRaisesRegex(ValueError,"partial"):
            ns.extract(json.dumps({"data":{"rows":[{"symbol":"A","marketCap":"1B"}]}}).encode())
    def test_timestamped_late_postclose_is_not_historical_pit(self):
        rows=[[f"2026-09-{day:02d}",50.0,51.0,49.0,50.0,300000.0]
              for day in range(1,21)]
        rows[-1][0]="2026-10-12"
        evidence={"market_cap_usd":1500000000,"asof_date":"2026-10-12",
                  "observed_at_utc":"2026-10-13T04:00:00+00:00",
                  "publication_snapshot_only":True,
                  "source":"Nasdaq public screener"}
        sec={"security_type":"COMMON_STOCK"}
        v=flt.assess("X","2026-10-12",rows,sec,evidence)
        self.assertTrue(v["pass_b"])
        self.assertFalse(v["pass_c"])
        self.assertTrue(v["publication_snapshot_only"])
        invalid=dict(evidence,observed_at_utc="2026-10-13T15:00:00+00:00")
        self.assertFalse(flt.assess("X","2026-10-12",rows,sec,invalid)["pass_b"])
        past=dict(evidence,asof_date="2026-10-10")
        self.assertFalse(flt.assess("X","2026-10-12",rows,sec,past)["pass_b"])

if __name__=="__main__":unittest.main()
