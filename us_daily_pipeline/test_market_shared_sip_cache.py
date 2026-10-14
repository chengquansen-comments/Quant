"""Integration tests for 64-shard cache reuse without mixing adjusted/raw providers."""
import csv
import datetime as dt
import hashlib
import json
import os
import pathlib
import sys
import tempfile
import unittest
import urllib.parse
from unittest import mock
import exchange_calendars as xc

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import history_shard_batch as history
import market_shared_sip_cache as cache

UTC=dt.timezone.utc
SESSION=dt.date(2026,10,12)
START=dt.datetime(2026,9,1,0,tzinfo=UTC)
END=dt.datetime(2026,10,13,3,tzinfo=UTC)

def fixture(p,omit=None):
    p.mkdir(parents=True,exist_ok=True)
    dates=[x.date().isoformat() for x in xc.get_calendar("XNYS").sessions_in_range("2026-08-01",SESSION.isoformat())]
    hashes={}
    for sym in ("SPY","QQQ"):
        file=p/(sym+".csv")
        with file.open("w",encoding="utf-8",newline="") as f:
            w=csv.writer(f)
            w.writerow(cache.COLUMNS)
            for date in dates:
                if omit==date:continue
                w.writerow((date,100,103,99,101,123456))
        hashes[sym]=hashlib.sha256(file.read_bytes()).hexdigest()
    x={"status":"PASS","feed":"sip","adjustment":"split",
       "provider":"alpaca","source_market_session":SESSION.isoformat(),
       "shared_source_version":cache.VERSION,"orders_enabled":False,"failures":[],
       "symbols":[{"symbol":s,"date":SESSION.isoformat(),"bars":len(dates),"close":101}
                  for s in ("SPY","QQQ")],
       "shared_symbol_sha256":hashes}
    (p/"alpaca_audit.json").write_text(json.dumps(x),encoding="utf-8")

class SharedCacheTests(unittest.TestCase):
    def test_one_source_reuses_qqq_and_network_only_other_stock(self):
        with tempfile.TemporaryDirectory() as folder:
            root=pathlib.Path(folder)
            fixture(root)
            calls=[]
            def fetch(url,key,secret):
                symbols=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["symbols"][0]
                calls.append(symbols)
                self.assertEqual(symbols,"AAPL")
                return {"bars":{"AAPL":[{"t":"2026-10-12T04:00:00Z",
                         "o":20,"h":22,"l":19,"c":21,"v":1000}]},
                        "next_page_token":None}
            with mock.patch.dict(os.environ,{"US_SHARED_SIP_DIR":str(root)}):
                output,count=history.historical_group(
                    ["AAPL","QQQ"],"key","secret",START,END,SESSION,fetcher=fetch)
            self.assertEqual(calls,["AAPL"])
            self.assertEqual(count,1)
            self.assertIn("2026-10-12",output["QQQ"])
            self.assertIn("2026-10-12",output["AAPL"])
            self.assertEqual(output["QQQ"]["2026-10-12"][4],101)
    def test_qqq_only_requires_zero_api_requests(self):
        with tempfile.TemporaryDirectory() as folder:
            root=pathlib.Path(folder);fixture(root)
            def never(*args):
                self.fail("duplicated Alpaca SPY/QQQ API request")
            with mock.patch.dict(os.environ,{"US_SHARED_SIP_DIR":str(root)}):
                out,n=history.historical_group(
                    ["SPY","QQQ"],"key","secret",START,END,SESSION,fetcher=never)
            self.assertEqual(n,0)
            self.assertGreater(len(out["SPY"]),25)
    def test_cache_gap_requires_normal_network_fetch(self):
        with tempfile.TemporaryDirectory() as folder:
            root=pathlib.Path(folder);fixture(root,omit="2026-09-14")
            self.assertEqual(cache.audited_cache(
                root,START,END,SESSION,["QQQ"]),{})
    def test_cache_altered_bytes_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=pathlib.Path(folder);fixture(root)
            with (root/"QQQ.csv").open("a",encoding="utf-8") as f:
                f.write("2026-10-13,100,103,99,101,123456\n")
            with self.assertRaisesRegex(ValueError,"SHA changed"):
                cache.audited_cache(root,START,END,SESSION,["QQQ"])
    def test_wrong_adjustment_or_snapshot_session_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=pathlib.Path(folder);fixture(root)
            path=root/"alpaca_audit.json"
            x=json.loads(path.read_text())
            x["adjustment"]="raw"
            path.write_text(json.dumps(x))
            with self.assertRaisesRegex(ValueError,"verified same-session"):
                cache.audited_cache(root,START,END,SESSION,["QQQ"])
            x["adjustment"]="split"
            x["source_market_session"]="2026-10-09"
            path.write_text(json.dumps(x))
            with self.assertRaisesRegex(ValueError,"verified same-session"):
                cache.audited_cache(root,START,END,SESSION,["QQQ"])

if __name__=="__main__":unittest.main()
