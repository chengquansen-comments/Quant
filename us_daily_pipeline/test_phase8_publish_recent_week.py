"""One-week published research report is source-bound and idempotent."""
import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import phase8_publish_recent_week as publish
import test_phase7_signal_broadcast as broadcast_fakes

DAY="2026-10-12"
NOW=dt.datetime(2026,10,13,4,tzinfo=dt.timezone.utc)


def packet():
    ids=["01_sepa","02_price_action","03_turtle","04_ema","05_wyckoff",
         "06_macd_divergence","07_bollinger_squeeze","08_fibonacci",
         "09_macd_rsi","10_mean_reversion"]
    unit={"strategy_name":"test","sample_count":1,"raw_overlapping_events":1,
          "mean_net_return":0.02,"median_net_return":0.02,
          "win_rate_net_positive":1.0,"worst_net_return":0.02}
    week={"status":"PASS_RETROSPECTIVE_FIVE_SESSION_EVENT_STUDY",
          "market_session":DAY,"input_shards":64,
          "signal_window_first":"2026-09-29",
          "signal_window_last":"2026-10-05",
          "maturity_window_first":"2026-10-06",
          "maturity_window_last":DAY,
          "cost_bps_each_side":15.0,
          "raw_events":10,"nonoverlap_events":10,
          "orders_enabled":False,"alpha_verified":False,
          "portfolio_backtest":False,"independent_forward_oos":False,
          "per_strategy":{sid:dict(unit) for sid in ids}}
    return {"market_session":DAY,"recent_week_event_study":week}


class WeekPublishingTests(unittest.TestCase):
    def test_issue_created_once_then_stable(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td)
            directory=root/"output"/"incremental"
            directory.mkdir(parents=True)
            (directory/"phase5_research_archive_audit.json").write_text(
                json.dumps({"archive_path":"history_research_snapshots/2026/10/12/study.json.gz"}))
            fake=broadcast_fakes.FakeGithub()
            with patch.object(publish.source_lock,"read_research",return_value=(packet(),"abc123")):
                params=dict(root=root,env={"GITHUB_REPOSITORY":"example/Quant",
                                         "GITHUB_TOKEN":"fake"},
                            transport=fake,now=NOW)
                a=publish.publish(**params)
                b=publish.publish(**params)
            self.assertEqual(a["status"],"NEW_DAILY_ISSUE_WITH_WEEKLY_STUDY")
            self.assertEqual(b["status"],"SAME_WEEKLY_STUDY_ALREADY_PUBLISHED")
            self.assertEqual(fake.writes,[("create",1)])
            self.assertIn("5日平均净收益",fake.issues[0]["body"])
            self.assertIn("不是策略原文完整回测",fake.issues[0]["body"])
            self.assertFalse(a["alpha_verified"])

    def test_invalid_research_execution_claim_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td)
            directory=root/"output"/"incremental"
            directory.mkdir(parents=True)
            (directory/"phase5_research_archive_audit.json").write_text(
                json.dumps({"archive_path":"path"}))
            unsafe=packet()
            unsafe["recent_week_event_study"]["alpha_verified"]=True
            with patch.object(publish.source_lock,"read_research",return_value=(unsafe,"xyz")):
                with self.assertRaisesRegex(ValueError,"invalid historic"):
                    publish.publish(root=root,now=NOW)

    def test_old_report_is_not_sent(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td)
            directory=root/"output"/"incremental"
            directory.mkdir(parents=True)
            (directory/"phase5_research_archive_audit.json").write_text(
                json.dumps({"archive_path":"path"}))
            with patch.object(publish.source_lock,"read_research",return_value=(packet(),"abc")), \
                 patch.object(publish.incremental,"latest_completed_session",return_value="2026-10-13"):
                result=publish.publish(root=root,now=NOW)
            self.assertEqual(result["status"],"STALE_WEEKLY_STUDY_NOT_PUBLISHED")


if __name__=="__main__":
    unittest.main()
