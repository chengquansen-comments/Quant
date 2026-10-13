"""Check genuine research notification identity, deltas and GitHub idempotency."""
import copy
import datetime as dt
import json
import pathlib
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import phase7_signal_broadcast as broadcast
import phase7_publish_github_signal as notify
import phase5_mixed_research_digest as digest
import phase5_research_archive as archive
import test_phase5_mixed_research_digest as sample

ROOT=pathlib.Path(__file__).resolve().parent
NOW=dt.datetime(2026,10,13,1,tzinfo=dt.timezone.utc)

def fixture(root):
    folder,audit,candidates,excluded=sample.fixture(root)
    sample.store(folder,audit,candidates,excluded)
    digest.build(root,check_reference=False)
    archive.archive(root)
    return folder,audit,candidates,excluded

def update(root,folder,audit,candidates,excluded):
    sample.store(folder,audit,candidates,excluded)
    digest.build(root,check_reference=False)
    archive.archive(root)

class FakeGithub:
    def __init__(self):
        self.issues=[]
        self.comments={}
        self.writes=[]
    def __call__(self,path,method="GET",body=None,token=None):
        if not token:raise ValueError("missing mocked token")
        if method=="GET" and "/issues?" in path:
            return self.issues.copy()
        if method=="GET" and "/comments?" in path:
            number=int(path.split("/issues/")[1].split("/")[0])
            return self.comments.get(number,[]).copy()
        if method=="POST" and path.endswith("/issues"):
            number=len(self.issues)+1
            issue={"number":number,"title":body["title"],"body":body["body"],
                   "html_url":"https://github.com/example/Quant/issues/"+str(number)}
            self.issues.append(issue)
            self.writes.append(("create",number))
            return issue
        if method=="POST" and "/comments" in path:
            number=int(path.split("/issues/")[1].split("/")[0])
            self.comments.setdefault(number,[]).append({"body":body["body"]})
            self.writes.append(("comment",number))
            return {"id":len(self.comments[number])}
        raise AssertionError("unrecognized fake GitHub action "+method+" "+path)

class BroadcastTests(unittest.TestCase):
    def test_strategy_specific_trigger_evidence_precedes_generic_atr(self):
        turtle={"strategy_id":"03_turtle","direction":"LONG","evidence":{
            "atr20":1.23,"research_stop_2atr":40,
            "turtle20_touch":True,"turtle55_touch":False,
            "turtle20_entry_level":45.5,"turtle55_entry_level":51.25}}
        label=broadcast.safe_evidence(turtle)
        self.assertIn("20日突破触及:是",label)
        self.assertIn("55日突破触及:否",label)
        self.assertIn("20日入场参考:45.5",label)
        self.assertNotIn("atr20",label.lower())
        boll={"strategy_id":"07_bollinger_squeeze","direction":"SHORT","evidence":{
            "squeezed":True,"lower_breakout":True,"upper_breakout":False,
            "volume_ratio_prev20":4.093388,"prior_lower_band":3.33762}}
        reason=broadcast.safe_evidence(boll)
        self.assertIn("下轨跌破:是",reason)
        self.assertIn("20日量比:4.09339",reason)
        self.assertNotIn("上轨突破",reason)
        macd={"strategy_id":"06_macd_divergence","direction":"SHORT","evidence":{
            "bearish_divergence_confirmed_pivot":True,
            "bearish_double_cross":True,"bullish_double_cross":False,
            "near_zero":True}}
        self.assertIn("顶背离枢轴确认:是",broadcast.safe_evidence(macd))
        self.assertIn("MACD空头双交叉:是",broadcast.safe_evidence(macd))

    def test_first_same_session_signal_bulletin_explains_research_status(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            fixture(root)
            info=broadcast.prepare(root,now=NOW)
            self.assertEqual(info["status"],"NEW_CANDIDATE_NOTIFICATION_READY")
            self.assertTrue(info["publish_issue"])
            self.assertEqual(info["total_candidates"],1)
            self.assertEqual(info["added"],1)
            report=(root/"output/broadcast/broadcast_message.md").read_text()
            self.assertIn("看多研究",report)
            self.assertIn("自动交易关闭",report)
            self.assertIn("尚未补采历史的资产",report)
            self.assertNotIn("买入建议",report)
    def test_same_candidates_repeated_run_not_duplicated(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            fixture(root)
            first=broadcast.prepare(root,now=NOW)
            second=broadcast.prepare(root,now=NOW)
            self.assertEqual(second["status"],"UNMODIFIED_CANDIDATES_ALREADY_ARCHIVED")
            self.assertEqual(second["revision_sha256"],first["revision_sha256"])
            self.assertEqual(len(list((root/"signal_broadcasts").rglob("*.json.gz"))),1)
    def test_added_symbol_only_reported_as_incremental_delta(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            folder,audit,candidates,excluded=fixture(root)
            broadcast.prepare(root,now=NOW)
            added=copy.deepcopy(candidates[0])
            added["asset_id"]="new-asset"
            added["symbol"]="MSFT"
            candidates.append(added)
            audit["selected_assets"]+=1
            audit["current_session_screened_assets"]+=1
            audit["research_candidate_count"]+=1
            audit["per_strategy"][added["strategy_id"]]+=1
            update(root,folder,audit,candidates,excluded)
            result=broadcast.prepare(root,now=NOW)
            self.assertEqual(result["added"],1)
            self.assertEqual(result["withdrawn"],0)
            self.assertEqual(result["total_candidates"],2)
            self.assertIn("MSFT",(root/"output/broadcast/broadcast_message.md").read_text())
    def test_canceled_candidate_broadcasts_withdrawal_not_false_buy(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            folder,audit,candidates,excluded=fixture(root)
            broadcast.prepare(root,now=NOW)
            audit["research_candidate_count"]=0
            audit["per_strategy"][candidates[0]["strategy_id"]]=0
            update(root,folder,audit,[],excluded)
            result=broadcast.prepare(root,now=NOW)
            self.assertEqual(result["added"],0)
            self.assertEqual(result["withdrawn"],1)
            self.assertEqual(result["total_candidates"],0)
    def test_old_backfilled_signal_never_pushed_as_new_day(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            fixture(root)
            later=dt.datetime(2026,10,20,3,tzinfo=dt.timezone.utc)
            result=broadcast.prepare(root,now=later)
            self.assertFalse(result["publish_issue"])
            self.assertEqual(result["status"],"HISTORICAL_OR_NO_SIGNALS_ARCHIVED_ONLY")
    def test_change_direction_counts_new_and_withdrawn(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            folder,audit,candidates,excluded=fixture(root)
            broadcast.prepare(root,now=NOW)
            candidates[0]["direction"]="SHORT"
            update(root,folder,audit,candidates,excluded)
            result=broadcast.prepare(root,now=NOW)
            self.assertEqual(result["added"],1)
            self.assertEqual(result["withdrawn"],1)
            self.assertIn("看空研究",(root/"output/broadcast/broadcast_message.md").read_text())
    def test_fake_order_signal_not_silently_announced(self):
        with self.assertRaisesRegex(ValueError,"research-only"):
            broadcast.candidate_map([{
                "symbol":"AAPL","asset_id":"1","strategy_id":"03_turtle",
                "direction":"LONG","orders_enabled":True,
                "confirmed_trade_signal":True,"research_candidate":True}])
    def test_fabricated_duplicate_asset_strategy_rejected(self):
        sample_candidate={"symbol":"AAPL","asset_id":"1","strategy_id":"03_turtle",
             "direction":"LONG","research_candidate":True,"orders_enabled":False,
             "confirmed_trade_signal":False,"independent_oos":False,
             "historical_pit_unbiased":False}
        with self.assertRaisesRegex(ValueError,"duplicate"):
            broadcast.candidate_map([sample_candidate,sample_candidate])
    def test_github_issue_created_once_with_owner_assignment(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            fixture(root)
            broadcast.prepare(root,now=NOW)
            github=FakeGithub()
            env={"GITHUB_REPOSITORY":"example/Quant","GITHUB_TOKEN":"fixture"}
            first=notify.publish(root,env,transport=github,now=NOW)
            self.assertEqual(first["status"],"NEW_DAILY_RESEARCH_ISSUE_PUBLISHED")
            self.assertEqual(len(github.issues),1)
            self.assertIn("研究候选",github.issues[0]["title"])
            second=notify.publish(root,env,transport=github,now=NOW)
            self.assertEqual(second["status"],"SAME_RESEARCH_UPDATE_ALREADY_PUBLISHED")
            self.assertEqual(len(github.writes),1)
    def test_same_date_new_signal_becomes_comment_not_new_issue(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            folder,audit,candidates,excluded=fixture(root)
            github=FakeGithub()
            env={"GITHUB_REPOSITORY":"example/Quant","GITHUB_TOKEN":"fixture"}
            broadcast.prepare(root,now=NOW)
            notify.publish(root,env,transport=github,now=NOW)
            audit["research_candidate_count"]=0
            audit["per_strategy"][candidates[0]["strategy_id"]]=0
            update(root,folder,audit,[],excluded)
            broadcast.prepare(root,now=NOW)
            result=notify.publish(root,env,transport=github,now=NOW)
            self.assertEqual(result["status"],"NEW_RESEARCH_DELTA_COMMENT_PUBLISHED")
            self.assertEqual(len(github.issues),1)
            self.assertEqual(len(github.comments[1]),1)
            notify.publish(root,env,transport=github,now=NOW)
            self.assertEqual(len(github.comments[1]),1)
    def test_stale_market_and_missing_github_token_never_published(self):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp)
            fixture(root)
            broadcast.prepare(root,now=NOW)
            old=dt.datetime(2026,10,20,5,tzinfo=dt.timezone.utc)
            github=FakeGithub()
            result=notify.publish(root,{"GITHUB_REPOSITORY":"example/Quant"},transport=github,now=old)
            self.assertEqual(result["status"],"STALE_MARKET_DATE_NOT_PUSHED")
            with self.assertRaisesRegex(RuntimeError,"repository/token unavailable"):
                notify.publish(root,{"GITHUB_REPOSITORY":"example/Quant"},transport=github,now=NOW)
            self.assertFalse(github.issues)

if __name__=="__main__":
    unittest.main()
