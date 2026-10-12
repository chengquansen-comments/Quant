"""Current-universe snapshot and honest historical membership coverage tests."""
import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest
from zoneinfo import ZoneInfo

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import broad_universe as u

def assets_fixture():
    return [
     {"id":"1","symbol":"AAPL","class":"us_equity","exchange":"NASDAQ","tradable":True,"status":"active","name":"Apple"},
     {"id":"2","symbol":"MSFT","class":"us_equity","exchange":"NASDAQ","tradable":True,"status":"active","name":"Microsoft"},
     {"id":"3","symbol":"GONE","class":"us_equity","exchange":"NYSE","tradable":False,"status":"inactive","name":"Delisted"},
     {"id":"4","symbol":"OTC1","class":"us_equity","exchange":"OTC","tradable":True,"status":"active","name":"OTC"},
     {"id":"5","symbol":"NEW1","class":"us_equity","exchange":"NYSE","tradable":False,"status":"active","name":"No trading"},
     {"id":"6","symbol":"ERR/X","class":"us_equity","exchange":"NYSE","tradable":True,"status":"active","name":"Invalid symbol"},
     {"id":"7","symbol":"QQQ","class":"us_equity","exchange":"ARCA","tradable":True,"status":"active","name":"ETF"},
     {"id":"1","symbol":"AAPL","class":"us_equity","exchange":"NASDAQ","tradable":True,"status":"active","name":"Duplicate"}
    ]

class UniverseTests(unittest.TestCase):
    def test_current_snapshot_never_historical_point_in_time(self):
        all_assets,selected,stats,sha=u.prepare_universe(assets_fixture(),0,1)
        self.assertEqual(len(all_assets),3)
        self.assertEqual({x["symbol"] for x in selected},{"AAPL","MSFT","QQQ"})
        self.assertEqual(stats["inactive_records"],1)
        self.assertEqual(stats["excluded_otc_or_unknown_exchange"],1)
        self.assertEqual(stats["excluded_nontradable"],1)
        self.assertEqual(stats["excluded_invalid_symbol"],1)
        self.assertEqual(stats["excluded_duplicate"],1)
        self.assertEqual(len(sha),64)
    def test_sharding_is_disjoint_and_complete_without_cap(self):
        complete,_,_,sha=u.prepare_universe(assets_fixture(),0,1)
        ids=set()
        for shard in range(7):
            universe,subset,stats,digest=u.prepare_universe(assets_fixture(),shard,7)
            self.assertEqual(digest,sha)
            for record in subset:
                self.assertNotIn(record["asset_id"],ids)
                ids.add(record["asset_id"])
        self.assertEqual(ids,{x["asset_id"] for x in complete})
    def test_symbol_cap_reports_noncoverage(self):
        universe,subset,stats,_=u.prepare_universe(assets_fixture(),0,1,1)
        self.assertTrue(stats["shard_truncated_due_to_cap"])
        self.assertEqual(len(subset),1)
        self.assertEqual(stats["eligible_in_shard_before_cap"],3)
    def test_invalid_shard_bounds(self):
        for ident,count in [(8,8),(-1,4),(0,0),(0,2049)]:
            with self.assertRaises(ValueError):
                u.prepare_universe(assets_fixture(),ident,count)
    def test_api_bar_parsing_and_data_overlap(self):
        now=dt.datetime(2026,10,12,22,0,tzinfo=dt.timezone.utc)
        stamps=[("2026-10-09T04:00:00Z",10.0),("2026-10-12T04:00:00Z",11.0)]
        calls=[]
        def fetch(url,key,secret):
            calls.append(url)
            if len(calls)==1:
                return {"bars":{"AAPL":[{"t":s,"o":c,"h":c+1,"l":c-1,"c":c,"v":123} for s,c in stamps]},"next_page_token":None}
            return {"bars":{"AAPL":[]},"next_page_token":None}
        rows,requests,completed=u.fetch_bars("AAPL","K","S",now=now,lookback_days=30,fetcher=fetch)
        self.assertEqual([x[0] for x in rows],["2026-10-09","2026-10-12"])
        self.assertEqual(completed.isoformat(),"2026-10-12")
        self.assertGreaterEqual(requests,1)
        self.assertTrue(all("feed=sip" in x for x in calls))
        self.assertTrue(all("adjustment=split" in x for x in calls))
    def test_current_day_not_complete_before_five_et(self):
        now=dt.datetime(2026,10,12,19,30,tzinfo=dt.timezone.utc)
        _,complete,_=u._time_window(now,650)
        self.assertEqual(complete.isoformat(),"2026-10-11")
    def test_live_collection_audit_marks_pit_unavailable(self):
        now=dt.datetime(2026,10,12,22,0,tzinfo=dt.timezone.utc)
        def source(key,secret):
            return assets_fixture(),"https://paper-api.alpaca.markets"
        def bars(symbol,key,secret,now=None,lookback_days=650):
            rows=[]
            for n in range(240):
                date=(dt.date(2025,9,1)+dt.timedelta(days=n)).isoformat()
                rows.append([date,10,11,9,10,100])
            rows[-1][0]="2026-10-09"
            return rows,1,dt.date(2026,10,12)
        with tempfile.TemporaryDirectory() as temp:
            output=u.run(root=pathlib.Path(temp),env={
                "APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture",
                "US_UNIVERSE_SHARD_COUNT":"1","US_UNIVERSE_SHARD_ID":"0",
                "US_UNIVERSE_SYMBOL_CAP":"1"
            },fetch_assets_fn=source,bars_fn=bars,now=now)
            self.assertFalse(output["historical_constituent_pit_verified"])
            self.assertEqual(output["requested_symbols"],1)
            self.assertTrue(output["snapshot"]["statistics"]["shard_truncated_due_to_cap"])
            self.assertEqual(output["data_passed"],1)
            self.assertTrue((pathlib.Path(temp)/"output"/"universe"/"universe_audit.json").is_file())
    def test_invalid_data_shard_rejected(self):
        now=dt.datetime(2026,10,12,22,0,tzinfo=dt.timezone.utc)
        def source(key,secret):
            return assets_fixture(),"https://paper-api.alpaca.markets"
        def bars(symbol,key,secret,now=None,lookback_days=650):
            return [],1,dt.date(2026,10,12)
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(RuntimeError,"UNIVERSE_SHARD_ALL_DATA_UNUSABLE"):
                u.run(root=pathlib.Path(temp),env={
                    "APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture",
                    "US_UNIVERSE_SHARD_COUNT":"1","US_UNIVERSE_SYMBOL_CAP":"1"
                },fetch_assets_fn=source,bars_fn=bars,now=now)

if __name__=="__main__":
    unittest.main()
