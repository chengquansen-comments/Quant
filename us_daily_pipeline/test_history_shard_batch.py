"""Batch historical mixed-asset SIP sharding and research-only guard tests."""
import copy
import datetime as dt
import gzip
import json
import pathlib
import shutil
import sys
import tempfile
import unittest
import urllib.parse

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import history_shard_batch as h
import research_screen_shard as rs
import daily_report

ROOT=pathlib.Path(__file__).resolve().parent
NOW=dt.datetime(2026,10,12,22,0,tzinfo=dt.timezone.utc)

def assets(n=4):
    return [{"id":"uid-"+str(i),"symbol":"TST"+str(i),"class":"us_equity",
             "status":"active","tradable":True,"exchange":"NASDAQ","name":"Test"}
            for i in range(n)]

def fake_api(url,key,secret):
    params=urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    symbols=params["symbols"][0].split(",")
    start=dt.datetime.fromisoformat(params["start"][0].replace("Z","+00:00"))
    end=dt.datetime.fromisoformat(params["end"][0].replace("Z","+00:00"))
    # 450 past calendar days with a final breakout on 2026-10-12.
    bars={}
    for sym in symbols:
        series=[]
        for n in range(451):
            day=dt.date(2025,7,19)+dt.timedelta(days=n)
            if day>dt.date(2026,10,12):continue
            timestamp=dt.datetime.combine(day,dt.time(5),dt.timezone.utc)
            if not start<=timestamp<end:continue
            close=100.0 if day!=dt.date(2026,10,12) else 145.0
            price={"t":timestamp.isoformat().replace("+00:00","Z"),
                    "o":close-1,"h":close+2,"l":close-2,
                    "c":close,"v":20000.0}
            series.append(price)
        bars[sym]=series
    return {"bars":bars,"next_page_token":None}

class ShardTests(unittest.TestCase):
    def test_complete_history_batched_windows_split_feed(self):
        data,trace=h.gather_history(["TST0","TST1"],"K","S",NOW,
                                     lookback=650,group_size=2,fetcher=fake_api)
        self.assertEqual(trace["batch_groups"],1)
        self.assertEqual(trace["requests"],trace["calendar_windows"])
        self.assertEqual(trace["adjustment"],"split")
        self.assertGreater(len(data["TST0"]),220)
        self.assertEqual(data["TST0"][-1][0],"2026-10-12")
    def test_group_pagination_is_complete(self):
        calls=[]
        def pager(url,*args):
            calls.append(url)
            stamp="2026-10-12T05:00:00Z"
            entry={"t":stamp,"o":100,"h":101,"l":99,"c":100,"v":20}
            if len(calls)==1:
                return {"bars":{"TST0":[entry]},"next_page_token":"x"}
            return {"bars":{"TST1":[entry]},"next_page_token":None}
        end=dt.datetime(2026,10,13,tzinfo=dt.timezone.utc)
        start=dt.datetime(2026,10,12,tzinfo=dt.timezone.utc)
        rows,n=h.historical_group(["TST0","TST1"],"K","S",start,end,
                                  dt.date(2026,10,12),fetcher=pager)
        self.assertEqual(n,2)
        self.assertEqual(len(rows["TST0"]),1)
        self.assertEqual(len(rows["TST1"]),1)
        self.assertIn("page_token=x",calls[-1])
    def test_extraneous_symbol_fails_closed(self):
        def bad(url,*args):
            return {"bars":{"WRONG":[]},"next_page_token":None}
        with self.assertRaisesRegex(ValueError,"unrequested symbol"):
            h.historical_group(["TST0"],"K","S",NOW-dt.timedelta(days=3),
                               NOW,dt.date(2026,10,12),fetcher=bad)
    def test_conflicting_duplicate_fails_closed(self):
        seq=0
        def conflicting(url,*args):
            nonlocal seq
            seq+=1
            item={"t":"2026-10-12T05:00:00Z","o":100,"h":101,
                  "l":99,"c":100 if seq==1 else 100.5,"v":20}
            return {"bars":{"TST0":[item]},
                    "next_page_token":"second" if seq==1 else None}
        with self.assertRaisesRegex(ValueError,"conflicting duplicate"):
            h.historical_group(["TST0"],"K","S",NOW-dt.timedelta(days=1),
                               NOW,dt.date(2026,10,12),fetcher=conflicting)
    def test_quota_and_invalid_symbols(self):
        with self.assertRaisesRegex(ValueError,"duplicate cohort"):
            h.gather_history(["TST0","TST0"],"K","S",NOW)
        with self.assertRaisesRegex(ValueError,"invalid symbol"):
            h.historical_group(["BAD/SYM"],"K","S",NOW-dt.timedelta(days=1),
                               NOW,dt.date(2026,10,12),fetcher=fake_api)
    def test_deterministic_compressed_snapshot(self):
        payload={"a":[1,2],"b":False}
        zipped,sha=h.pack(payload)
        zipped2,sha2=h.pack(payload)
        self.assertEqual(zipped,zipped2)
        self.assertEqual(sha,sha2)
        self.assertEqual(json.loads(gzip.decompress(zipped)),payload)
    def test_end_to_end_shard_history_screen_no_orders(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            (root/"source").mkdir()
            for name in ["strategy_registry.json","supplemental_assumptions_v1.json"]:
                shutil.copyfile(ROOT/name,root/name)
            shutil.copyfile(ROOT/"source"/"top_10_trading_systems.md",
                            root/"source"/"top_10_trading_systems.md")
            audit=h.run(root=root,env={
                "APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture",
                "US_HISTORY_SHARD_COUNT":"1","US_HISTORY_SHARD_ID":"0",
                "US_HISTORY_SYMBOL_CAP":"0","US_HISTORY_BATCH_SIZE":"2"
            },now=NOW,assets_fn=lambda *args:(assets(),"fixture"),
              fetcher=fake_api)
            self.assertEqual(audit["selected"],4)
            self.assertEqual(audit["history_pass"],4)
            self.assertFalse(audit["capped"])
            report=rs.run(root)
            self.assertEqual(report["historically_usable_assets"],4)
            self.assertTrue(report["mixed_asset_pool"])
            self.assertFalse(report["orders_enabled"])
            self.assertFalse(report["oos_verified"])
            self.assertGreater(report["research_candidates"],0)
            candidates=json.loads((root/"output"/"history_shard"/"shard_research_candidates.json").read_text())
            self.assertTrue(all(not x["orders_enabled"] and not x["confirmed_trade_signal"] for x in candidates))
    def test_archive_source_hash_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            audit=h.run(root=root,env={
                "APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture",
                "US_HISTORY_SHARD_COUNT":"1","US_HISTORY_SYMBOL_CAP":"1"
            },now=NOW,assets_fn=lambda *args:(assets(),"fixture"),
               fetcher=fake_api)
            folder=root/"output"/"history_shard"
            f=folder/audit["archive"]
            raw=bytearray(f.read_bytes())
            raw[-2:]=b"ab"
            f.write_bytes(raw)
            with self.assertRaises(Exception):
                rs.load_archive(folder)
    def test_frozen_observed_oct12_cohort_recovers_13203_eligible_assets(self):
        from broad_universe import prepare_universe
        universe,origin,digest=h.load_frozen_cohort(ROOT)
        eligible,selected,audit,verified=prepare_universe(universe,0,1,0)
        self.assertEqual(origin.startswith("git-observed:"),True)
        self.assertEqual(audit["input_asset_records"],33571)
        self.assertEqual(audit["eligible_current_assets"],13203)
        self.assertEqual(digest,verified)
        self.assertEqual(len(eligible),13203)
    def test_tampered_frozen_asset_archive_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            origin=ROOT/h.FROZEN_COHORT_FILE
            target=root/h.FROZEN_COHORT_FILE
            target.parent.mkdir(parents=True,exist_ok=True)
            raw=bytearray(origin.read_bytes())
            raw[-1]=(raw[-1]+1)%256
            target.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"reference snapshot modified"):
                h.load_frozen_cohort(root)
    def test_old_latest_bar_does_not_generate_today_candidate(self):
        specs=daily_report.read_json(ROOT/"strategy_registry.json")
        config=daily_report.read_json(ROOT/"supplemental_assumptions_v1.json")
        base=dt.date(2025,1,1)
        rows=[[(base+dt.timedelta(days=i)).isoformat(),100,101,99,100,100]
              for i in range(240)]
        rows[-1]=["2026-10-09",145,150,140,146,1000]
        pack={"data":{"TST0":rows},
              "selection":[{"symbol":"TST0","asset_id":"1"}],
              "outcomes":{"TST0":{"bars":240,"status":"PASS"}},
              "collection_trace":{"latest_complete_ny":"2026-10-12"}}
        candidates,excluded,counts=rs.evaluate(pack,specs,config)
        self.assertEqual(candidates,[])
        self.assertEqual(excluded[0]["reason"],"NO_BAR_ON_LATEST_COMPLETE_SESSION")
        self.assertEqual(counts.get("screened",0),0)
    def test_20_bar_candidate_has_no_forward_backfill(self):
        specs=daily_report.read_json(ROOT/"strategy_registry.json")
        config=daily_report.read_json(ROOT/"supplemental_assumptions_v1.json")
        record={"data":{"TST0":[["2026-10-12",100,101,99,100,100]]},
                "selection":[{"symbol":"TST0","asset_id":"1"}],
                "outcomes":{"TST0":{"bars":1,"status":"INSUFFICIENT_BARS"}},
                "collection_trace":{"latest_complete_ny":"2026-10-12"}}
        candidates,excluded,counts=rs.evaluate(record,specs,config)
        self.assertFalse(candidates)
        self.assertEqual(excluded[0]["reason"],"INSUFFICIENT_BARS")
if __name__=="__main__":
    unittest.main()
