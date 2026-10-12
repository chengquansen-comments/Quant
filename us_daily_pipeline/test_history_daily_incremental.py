"""Phase4 daily split-adjustment reconciliation, stale-input and no-trade tests."""
import copy
import hashlib
import datetime as dt
import gzip
import hashlib
import json
import pathlib
import shutil
import sys
import tempfile
import unittest
import urllib.parse
from unittest.mock import patch

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import history_daily_incremental as inc
import history_shard_batch as history

ROOT=pathlib.Path(__file__).resolve().parent
NOW=dt.datetime(2026,10,13,22,0,tzinfo=dt.timezone.utc)
BASE=dt.date(2026,10,12)
DAY=dt.date(2026,10,13)

def rows(final=BASE):
    count=261 if final==DAY else 260
    start=BASE-dt.timedelta(days=259)
    return [[(start+dt.timedelta(days=i)).isoformat(),100.,101.,99.,100.,1000.]
            for i in range(count)]

def fixture_root(root,shards=(0,)):
    for item in ("strategy_registry.json","supplemental_assumptions_v1.json","supplemental_research.py","prospective_oos_protocol_v1.json"):
        shutil.copyfile(ROOT/item,root/item)
    (root/"source").mkdir(parents=True,exist_ok=True)
    shutil.copyfile(ROOT/"source"/"top_10_trading_systems.md",
                    root/"source"/"top_10_trading_systems.md")
    for sid in shards:
        sym="TST"+str(sid)
        bundle={"observed_at_utc":"2026-10-12T22:30:00+00:00",
                "shard_id":sid,"shard_count":64,
                "asset_universe_sha256":"frozen_fake_sha",
                "eligible_in_shard":1,
                "historic_constituent_PIT_verified":False,
                "capped":False,"orders_enabled":False,
                "selection":[{"symbol":sym,"asset_id":"id"+str(sid)}],
                "data":{sym:rows()},
                "collection_trace":{"latest_complete_ny":"2026-10-12",
                                    "adjustment":"split","feed":"sip"}}
        compressed,sha=history.pack(bundle)
        dest=root/"history_shards"/("shard_%03d"%sid)
        dest.mkdir(parents=True,exist_ok=True)
        (dest/("history_%03d_of_064_20261012T223000Z_%s.json.gz"%(sid,sha[:16]))).write_bytes(compressed)

def fake_api(url,key,secret,adjusted=False):
    parts=urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    self_symbols=parts["symbols"][0].split(",")
    start=dt.datetime.fromisoformat(parts["start"][0].replace("Z","+00:00"))
    end=dt.datetime.fromisoformat(parts["end"][0].replace("Z","+00:00"))
    bars={}
    for sym in self_symbols:
        bars[sym]=[]
        for entry in rows(final=DAY):
            date=dt.date.fromisoformat(entry[0])
            stamp=dt.datetime.combine(date,dt.time(5),tzinfo=dt.timezone.utc)
            if start<=stamp<end:
                close=50 if adjusted and date<DAY else 100
                bars[sym].append({"t":stamp.isoformat().replace("+00:00","Z"),
                    "o":close,"h":close+1,"l":close-1,"c":close,"v":1000})
    return {"bars":bars,"next_page_token":None}

class IncrementalTests(unittest.TestCase):
    def test_exchange_calendar_prevents_weekend_and_holiday_fake_signals(self):
        saturday=dt.datetime(2026,10,17,22,tzinfo=dt.timezone.utc)
        self.assertEqual(inc.latest_completed_session(saturday),"2026-10-16")
        holiday=dt.datetime(2026,12,25,22,tzinfo=dt.timezone.utc)
        self.assertEqual(inc.latest_completed_session(holiday),"2026-12-24")
        self.assertEqual(inc.latest_completed_session(NOW),"2026-10-13")
    def test_split_adjusted_overlap_preserves_unchanged_bars(self):
        old=rows()
        fresh=rows(final=DAY)[-65:]
        self.assertFalse(inc.check_overlap(old,fresh,fresh[0][0],DAY.isoformat()))
        self.assertEqual(inc.apply_change(old,{"appended":[fresh[-1]]},
                                          DAY.isoformat())[-1][0],DAY.isoformat())
    def test_prior_adjusted_bars_changed_trigger_full_rebase(self):
        old=rows()
        fresh=copy.deepcopy(rows(final=DAY)[-65:])
        for r in fresh:
            if r[0]<DAY.isoformat():
                r[1:5]=[50,51,49,50]
        self.assertTrue(inc.check_overlap(old,fresh,fresh[0][0],DAY.isoformat()))
    def test_same_window_missing_past_row_triggers_full_rebase(self):
        old=rows()
        fresh=rows(final=DAY)[-65:]
        self.assertTrue(inc.check_overlap(old,fresh[1:],fresh[0][0],DAY.isoformat()))
    def test_nonmonotonic_delta_and_future_rejected(self):
        with self.assertRaisesRegex(ValueError,"non-monotonic"):
            inc.apply_change(rows(),{"appended":[rows()[-1]]},DAY.isoformat())
        with self.assertRaisesRegex(ValueError,"future"):
            inc.apply_change(rows(),{"appended":[["2026-10-14",100,101,99,100,1000]]},
                             DAY.isoformat())
    def test_canonical_zipped_delta_hash(self):
        value={"market_session":"2026-10-13","changes":{}}
        b1,s1=inc.bytes_pack(value)
        b2,s2=inc.bytes_pack(value)
        self.assertEqual(b1,b2)
        self.assertEqual(s1,s2)
        self.assertEqual(json.loads(gzip.decompress(b1)),value)
    def test_replay_older_delta_skipped_after_newer_baseline(self):
        state={0:{"selection":[],"data":{"TST0":rows(final=DAY)}}}
        updates={DAY.isoformat():{"changes":{"0":{"TST0":{"appended":[rows(final=DAY)[-1]]}}}}}
        inc.replay(state,{0:DAY.isoformat()},updates)
        self.assertEqual(len(state[0]["data"]["TST0"]),261)
    def test_different_asset_id_cohorts_not_silently_joined(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            fixture_root(root,shards=(0,))
            with patch.object(history,"load_frozen_cohort",return_value=([],"","different_digest")):
                with self.assertRaisesRegex(ValueError,"no frozen aligned baseline"):
                    inc.load_bases(root)
    def test_same_market_date_late_sip_patch_survives_future_replay(self):
        original=rows()
        state={0:{"selection":[],"data":{"TST0":copy.deepcopy(original)},
                  "baseline_observed_utc":"2026-10-12T22:00:00+00:00"}}
        patches={"0":{"TST0":{"patched":[
            ["2026-10-12",100,101,99,100,1009]],"appended":[]}}}
        updates={BASE.isoformat():{
            "observed_at_utc":"2026-10-12T23:25:00+00:00",
            "changes":patches}}
        inc.replay(state,{0:BASE.isoformat()},updates)
        self.assertEqual(state[0]["data"]["TST0"][-1][5],1009)
    def test_older_same_session_observation_does_not_overwrite_new_baseline(self):
        state={0:{"selection":[],"data":{"TST0":rows()},
                  "baseline_observed_utc":"2026-10-12T23:40:00+00:00"}}
        updates={BASE.isoformat():{
            "observed_at_utc":"2026-10-12T23:25:00+00:00",
            "changes":{"0":{"TST0":{"patched":[
                ["2026-10-12",100,101,99,100,1009]]}}}}}
        inc.replay(state,{0:BASE.isoformat()},updates)
        self.assertEqual(state[0]["data"]["TST0"][-1][5],1000)
    def test_late_sip_volume_only_revision_patched_not_full_rebased(self):
        old=rows()
        fresh=copy.deepcopy(rows(final=DAY)[-65:])
        fresh[-2][5]=1002.0
        plan=inc.incremental_change_plan(old,fresh,fresh[0][0],DAY.isoformat())
        self.assertFalse(plan["requires_full"])
        self.assertEqual(len(plan["patched"]),1)
        self.assertEqual(plan["volume_edits"],1)
        new=inc.apply_change(old,{"patched":plan["patched"],
                                  "appended":plan["appended"]},DAY.isoformat())
        self.assertEqual(new[-2][5],1002.0)
        self.assertEqual(new[-1][0],DAY.isoformat())
        self.assertEqual(len(new),261)
    def test_recent_price_edit_patched_but_older_price_change_full(self):
        old=rows()
        fresh=copy.deepcopy(rows(final=DAY)[-65:])
        fresh[-2][1:5]=[101,102,100,101]
        plan=inc.incremental_change_plan(old,fresh,fresh[0][0],DAY.isoformat())
        self.assertFalse(plan["requires_full"])
        self.assertEqual(plan["recent_price_edits"],1)
        older=copy.deepcopy(fresh)
        older[1][1:5]=[50,51,49,50]
        full=inc.incremental_change_plan(old,older,older[0][0],DAY.isoformat())
        self.assertTrue(full["requires_full"])
        self.assertEqual(full["reason"],"OLDER_SPLIT_ADJUSTED_PRICE_REVISION")
    def test_patch_never_inserts_preexisting_missing_history(self):
        old=rows()
        with self.assertRaisesRegex(ValueError,"patch cannot insert"):
            inc.apply_change(old,{"patched":[["2020-01-01",100,101,99,100,1000]]},
                             DAY.isoformat())
    def test_historical_revision_replay_preserves_patch_and_append(self):
        state={0:{"selection":[],"data":{"TST0":rows()}}}
        updates={DAY.isoformat():{"changes":{"0":{"TST0":{
            "patched":[["2026-10-12",100,101,99,100,1002]],
            "appended":[["2026-10-13",100,101,99,100,1000]]}}}}}
        inc.replay(state,{0:BASE.isoformat()},updates)
        self.assertEqual(state[0]["data"]["TST0"][-2][5],1002)
        self.assertEqual(state[0]["data"]["TST0"][-1][0],DAY.isoformat())
    def test_history_full_rebase_for_changed_adjustment(self):
        old=rows()
        state={0:{"data":{"TST0":old},"selection":[{"symbol":"TST0","asset_id":"id0"}]}}
        def full_refresh(symbols,key,secret,now,lookback,group_size,fetcher):
            replacement=copy.deepcopy(rows(final=DAY))
            for item in replacement:
                if item[0]<DAY.isoformat():
                    item[1:5]=[50,51,49,50]
            return {"TST0":replacement},{"requests":27}
        updates,stats=inc.refresh_shard(state,0,DAY.isoformat(),NOW,"K","S",
            fetcher=lambda url,key,secret:fake_api(url,key,secret,adjusted=True),
            full_refresh_fn=full_refresh)
        self.assertEqual(stats["full_history_rebases"],["TST0"])
        self.assertEqual(updates["TST0"]["rebased"][0][4],50)
        self.assertEqual(state[0]["data"]["TST0"][-1][0],DAY.isoformat())
    def test_realistic_incremental_replay_integration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            fixture_root(root,shards=(0,1))
            env={"APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture"}
            with patch.object(history,"load_frozen_cohort",return_value=([],"","frozen_fake_sha")):
                a=inc.run(root=root,env=env,now=NOW,fetcher=fake_api)
                self.assertEqual(a["observed_shard_count"],2)
                self.assertEqual(a["selected_assets"],2)
                self.assertEqual(a["current_session_screened_assets"],2)
                self.assertEqual(a["revised_symbols_total"],0)
                self.assertFalse(a["orders_enabled"])
                self.assertFalse(a["complete_asset_universe"])
                self.assertTrue((root/a["durable_delta_archive"]).is_file())
                b=inc.run(root=root,env=env,now=NOW,fetcher=fake_api)
                self.assertEqual(b["status"],"ALREADY_SEALED")
                self.assertEqual(b["request_count"],0)
                self.assertEqual(b["current_session_screened_assets"],2)
    def test_missing_market_day_sip_bars_blocks_false_zero_signal_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            fixture_root(root,shards=(0,1))
            env={"APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture"}
            empty=lambda *args:{"bars":{},"next_page_token":None}
            with patch.object(history,"load_frozen_cohort",return_value=([],"","frozen_fake_sha")):
                with self.assertRaisesRegex(RuntimeError,"possible SIP outage"):
                    inc.run(root=root,env=env,now=NOW,fetcher=empty)
            self.assertFalse(list((root/"history_updates").glob("**/*.json.gz")))
    def test_rebase_limit_stops_excessive_revision_cost(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            fixture_root(root,shards=(0,1))
            env={"APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture",
                 "US_INCREMENTAL_MAX_FULL_REBASES":"0"}
            def refresh_factory(symbols,key,secret,now,lookback,group_size,fetcher):
                return {symbols[0]:rows(final=DAY)},{"requests":1}
            def changed(url,key,secret):
                return fake_api(url,key,secret,adjusted=True)
            with patch.object(history,"load_frozen_cohort",return_value=([],"","frozen_fake_sha")):
                with patch.object(history,"gather_history",side_effect=refresh_factory):
                    with self.assertRaisesRegex(RuntimeError,"revision budget exhausted|over budget"):
                        inc.run(root=root,env=env,now=NOW,fetcher=changed)
            self.assertFalse(list((root/"history_updates").glob("**/*.json.gz")))
    def test_nonpersistent_real_sip_probe_one_shard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            fixture_root(root,shards=(0,1))
            env={"APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture",
                 "US_INCREMENTAL_PROBE_ONLY":"1","US_INCREMENTAL_MAX_SHARDS":"1"}
            with patch.object(history,"load_frozen_cohort",return_value=([],"","frozen_fake_sha")):
                result=inc.run(root=root,env=env,now=NOW,fetcher=fake_api)
            self.assertEqual(result["status"],"PASS_PROBE_ONLY")
            self.assertTrue(result["probe_only"])
            self.assertEqual(result["observed_shard_count"],1)
            self.assertEqual(result["current_session_screened_assets"],1)
            self.assertFalse(result["complete_asset_universe"])
            self.assertFalse(list((root/"history_updates").glob("**/*.json.gz")))
    def test_partial_persistent_daily_output_never_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            fixture_root(root,shards=(0,1))
            env={"APCA_API_KEY_ID":"fixture","APCA_API_SECRET_KEY":"fixture",
                 "US_INCREMENTAL_MAX_SHARDS":"1"}
            with patch.object(history,"load_frozen_cohort",return_value=([],"","frozen_fake_sha")):
                with self.assertRaisesRegex(ValueError,"partial shard mode"):
                    inc.run(root=root,env=env,now=NOW,fetcher=fake_api)
    def test_source_delta_cross_cohort_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            shutil.copyfile(ROOT/"supplemental_research.py",root/"supplemental_research.py")
            folder=root/"history_updates"/"2026"/"10"/"13"
            folder.mkdir(parents=True)
            body={"market_session":"2026-10-13","cohort_sha256":"wrong",
                  "orders_enabled":False,"changes":{}}
            data,sha=inc.bytes_pack(body)
            (folder/("market_2026-10-13_"+sha[:16]+".json.gz")).write_bytes(data)
            with self.assertRaisesRegex(ValueError,"provenance mismatch"):
                inc.load_delta_archives(root,"expected")
    def test_legacy_oct12_delta_sha_bound_asof_attestation_restores_late_volume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            fixture_root(root,shards=(0,))
            session=BASE.isoformat()
            body={"schema_version":"1.0","market_session":session,
                  "cohort_sha256":"frozen_fake_sha",
                  "model_engine_sha256":hashlib.sha256(
                      (root/"supplemental_research.py").read_bytes()).hexdigest(),
                  "not_historical_pit_or_prospective_oos":True,
                  "orders_enabled":False,
                  "changes":{"0":{"TST0":{"patched":[
                      [session,100,101,99,100,1007]],"appended":[]}}}}
            zipped,sha=inc.bytes_pack(body)
            folder=root/"history_updates"/"2026"/"10"/"12"
            folder.mkdir(parents=True)
            (folder/("market_"+session+"_"+sha[:16]+".json.gz")).write_bytes(zipped)
            attest={"schema_version":"1.0","records":{sha:{
                "market_session":session,"observed_at_utc":"2026-10-12T23:20:02+00:00"}}}
            (root/"history_updates"/"legacy_observation_attestations_v1.json").write_text(json.dumps(attest))
            updates=inc.load_delta_archives(root,"frozen_fake_sha")
            self.assertIn("legacy_observation_attestation_sha256",updates[session])
            state={0:{"selection":[],"data":{"TST0":rows()},
                     "baseline_observed_utc":"2026-10-12T22:30:00+00:00"}}
            inc.replay(state,{0:session},updates)
            self.assertEqual(state[0]["data"]["TST0"][-1][5],1007)
    def test_previously_archived_delta_from_another_engine_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            fixture_root(root,shards=(0,))
            folder=root/"history_updates"/"2026"/"10"/"13"
            folder.mkdir(parents=True)
            body={"schema_version":"1.0","market_session":"2026-10-13",
                  "cohort_sha256":"frozen_fake_sha",
                  "model_engine_sha256":"not_the_frozen_engine",
                  "not_historical_pit_or_prospective_oos":True,
                  "orders_enabled":False,"changes":{}}
            blob,sha=inc.bytes_pack(body)
            (folder/("market_2026-10-13_"+sha[:16]+".json.gz")).write_bytes(blob)
            with self.assertRaisesRegex(ValueError,"provenance mismatch"):
                inc.load_delta_archives(root,"frozen_fake_sha")
    def test_future_bar_suppressed_during_replay(self):
        with self.assertRaisesRegex(ValueError,"future append"):
            inc.apply_change([],{"appended":[["2026-10-14",100,101,99,100,1000]]},
                             "2026-10-13")

if __name__=="__main__":
    unittest.main()
