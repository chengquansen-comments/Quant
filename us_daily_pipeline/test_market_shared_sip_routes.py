"""Route one SIP split-adjusted source into SOXS and US indexes without duplicating QQQ."""
import csv
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import market_shared_sip_routes as shared

def fixture(src,missing=None):
    src.mkdir(parents=True,exist_ok=True)
    items=[]
    for symbol in shared.SHARED:
        if symbol==missing:continue
        path=src/(symbol+".csv")
        with path.open("w",newline="",encoding="utf-8") as fp:
            w=csv.writer(fp)
            w.writerow(shared.SCHEMA)
            w.writerow(("2026-10-12",100,104,99,102,9000))
        items.append({"symbol":symbol,"date":"2026-10-12","bars":1,
                      "close":102,"volume":9000})
    audit={"status":"PASS","provider":"alpaca","feed":"sip",
           "adjustment":"split","failures":[],"symbols":items,
           "windows":1,"latest_complete_ny":"2026-10-12"}
    (src/"alpaca_audit.json").write_text(json.dumps(audit),encoding="utf-8")

class SharedSIPTests(unittest.TestCase):
    def test_shared_qqq_identical_bytes_both_routes(self):
        with tempfile.TemporaryDirectory() as root:
            base=pathlib.Path(root)
            fixture(base/"shared")
            result=shared.route(base/"shared",base/"out")
            self.assertEqual(result["status"],"PASS_SAME_SIP_SOURCE_ROUTED")
            self.assertEqual(result["market_session"],"2026-10-12")
            self.assertTrue(result["qqq_reused_identical_bytes"])
            self.assertFalse(result["us_13203_asset_collection_complete"])
            self.assertFalse(result["orders_enabled"])
            self.assertEqual((base/"out"/"soxs"/"QQQ.csv").read_bytes(),
                             (base/"out"/"us_market"/"QQQ.csv").read_bytes())
            soxs=json.loads((base/"out"/"soxs"/"alpaca_audit.json").read_text())
            indexes=json.loads((base/"out"/"us_market"/"alpaca_audit.json").read_text())
            self.assertEqual({x["symbol"] for x in soxs["symbols"]},
                             {"SOXS","SOXX","QQQ"})
            self.assertEqual({x["symbol"] for x in indexes["symbols"]},
                             {"SPY","QQQ"})
            self.assertEqual(soxs["shared_source_audit_sha256"],
                             indexes["shared_source_audit_sha256"])
    def test_missing_shared_symbol_fails_closed(self):
        with tempfile.TemporaryDirectory() as root:
            base=pathlib.Path(root)
            fixture(base/"src",missing="SPY")
            with self.assertRaisesRegex(ValueError,"membership"):
                shared.route(base/"src",base/"out")
    def test_raw_data_corruption_fails_closed(self):
        with tempfile.TemporaryDirectory() as root:
            base=pathlib.Path(root)
            fixture(base/"src")
            with (base/"src"/"QQQ.csv").open("a",encoding="utf-8") as fp:
                fp.write("2026-10-12,100,104,99,102,9000\n")
            with self.assertRaisesRegex(ValueError,"duplicate"):
                shared.route(base/"src",base/"out")
    def test_wrong_feed_and_future_date_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            base=pathlib.Path(root)
            fixture(base/"src")
            src=base/"src"/"alpaca_audit.json"
            obj=json.loads(src.read_text())
            obj["feed"]="iex"
            src.write_text(json.dumps(obj))
            with self.assertRaisesRegex(ValueError,"PASS Alpaca SIP"):
                shared.route(base/"src",base/"out")
            obj["feed"]="sip"
            obj["latest_complete_ny"]="2026-10-09"
            src.write_text(json.dumps(obj))
            with self.assertRaisesRegex(ValueError,"future"):
                shared.route(base/"src",base/"out")

if __name__=="__main__":unittest.main()
