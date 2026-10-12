"""Full-market SIP 1Day batch parser and no-fabricated-bar checks."""
import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import full_market_daily as m

def fixture_root(root,n=4):
    dest=root/"output"/"universe"
    dest.mkdir(parents=True)
    assets=[{"asset_id":str(i),"symbol":"X"+str(i),"status":"active","exchange":"NYSE","tradable":True}
           for i in range(n)]
    now="2026-10-12T22:30:00+00:00"
    (dest/"universe_snapshot.json").write_text(json.dumps({
       "asof_observed_utc":now,"statistics":{"eligible_current_assets":n}}))
    (dest/"current_eligible_assets.json").write_text(json.dumps(assets))
    return assets

def mock_fetch(url,key,secret):
    import urllib.parse
    q=urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    assert q["feed"]==["sip"] and q["adjustment"]==["raw"]
    symbols=q["symbols"][0].split(",")
    return {"bars":{s:[{"t":"2026-10-12T04:00:00Z","o":100,"h":102,"l":99,"c":101,"v":2000}]
                     for s in symbols},"next_page_token":None}

class FullMarketTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,10,12,22,30,tzinfo=dt.timezone.utc)
    def test_group_parser_paginates_without_inventing_bars(self):
        calls=[]
        def fetch(url,key,secret):
            calls.append(url)
            if len(calls)==1:
                return {"bars":{"AAPL":[{"t":"2026-10-12T04:00:00Z","o":100,
                          "h":102,"l":99,"c":101,"v":1000}]},"next_page_token":"PAGE2"}
            return {"bars":{"MSFT":[{"t":"2026-10-12T04:00:00Z","o":200,
                          "h":203,"l":199,"c":201,"v":5000}]},"next_page_token":None}
        target,end=m.raw_market_day(self.now)
        bars,requests=m.request_group(["AAPL","MSFT"],"a","b",target,end,fetcher=fetch)
        self.assertEqual(requests,2)
        self.assertEqual(set(bars),{"AAPL","MSFT"})
        self.assertIn("page_token=PAGE2",calls[1])
    def test_unrequested_symbol_rejected(self):
        target,end=m.raw_market_day(self.now)
        def fetch(*args):
            return {"bars":{"WRONG":[{"t":"2026-10-12T04:00:00Z","o":100,
                    "h":102,"l":99,"c":101,"v":5000}]},"next_page_token":None}
        with self.assertRaisesRegex(ValueError,"unrequested symbol"):
            m.request_group(["AAPL"],"a","b",target,end,fetcher=fetch)
    def test_wrong_day_removed_not_future_assumed(self):
        target,end=m.raw_market_day(self.now)
        def fetch(*args):
            return {"bars":{"AAPL":[{"t":"2026-10-09T04:00:00Z","o":100,
                    "h":102,"l":99,"c":101,"v":1000}]},"next_page_token":None}
        bars,_=m.request_group(["AAPL"],"a","b",target,end,fetcher=fetch)
        self.assertEqual(bars,{})
    def test_capped_probe_honestly_labeled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            fixture_root(root,4)
            out=m.run(root,env={
                "APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture",
                "US_FULL_MARKET_SYMBOL_CAP":"2","US_FULL_MARKET_BATCH_SIZE":"1"
            },fetcher=mock_fetch,now=self.now)
            self.assertEqual(out["eligible_asset_count"],4)
            self.assertEqual(out["requested_symbols"],2)
            self.assertEqual(out["observed_daily_bars"],2)
            self.assertTrue(out["cap_applied"])
            self.assertEqual(out["status"],"CAPPED_PROBE")
    def test_full_snapshot_requires_all_request_symbols(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            fixture_root(root,4)
            out=m.run(root,env={
                "APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture",
                "US_FULL_MARKET_SYMBOL_CAP":"0","US_FULL_MARKET_BATCH_SIZE":"2"
            },fetcher=mock_fetch,now=self.now)
            self.assertEqual(out["requested_symbols"],4)
            self.assertEqual(out["observed_daily_bars"],4)
            self.assertEqual(out["status"],"FULL_CURRENT_ASSET_SNAPSHOT_SCANNED")
            self.assertFalse(out["historical_survivorship_free"])
    def test_missing_symbol_kept_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            fixture_root(root,4)
            def partial(url,key,secret):
                return {"bars":{},"next_page_token":None}
            out=m.run(root,env={
                "APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture",
                "US_FULL_MARKET_SYMBOL_CAP":"0","US_FULL_MARKET_BATCH_SIZE":"4"
            },fetcher=partial,now=self.now)
            self.assertEqual(out["missing_bars_count"],4)
            self.assertEqual(out["status"],"NO_SESSION_BARS")
            self.assertEqual(out["observed_daily_bars"],0)
    def test_snapshot_staleness_blocks_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            fixture_root(root,4)
            with self.assertRaisesRegex(ValueError,"stale asset snapshot"):
                m.run(root,env={
                    "APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture"
                },fetcher=mock_fetch,now=self.now+dt.timedelta(hours=5))
    def test_bad_batch_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            fixture_root(root,4)
            def err(*a):
                raise PermissionError("HTTP403")
            with self.assertRaisesRegex(RuntimeError,"FULL_MARKET_DAILY_BATCH_FAILURES"):
                m.run(root,env={
                    "APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture",
                    "US_FULL_MARKET_BATCH_SIZE":"3"
                },fetcher=err,now=self.now)

if __name__=="__main__":
    unittest.main()
